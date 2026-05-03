"""physics/ingestion/application/use_cases/ingest_statement.py — two-step
LLM orchestration with RQ-16 tiered retry escalation + auto-harvest (PR-19).

Per ARCHITECTURE.md §"ingest_statement use case — orchestration"
+ §RQ-15 (corrections at Step 1)
+ §RQ-16 (three-tier retry: attempt 1, attempt 2 Step-2-only retry,
  attempt 3 Step-1 re-run with structural_feedback)
+ pr-details PR-19.

Public API
----------
ingest_statement(statement_text, extraction_payload=None, *, container,
                 skip_cot=False, max_validation_retries=3)
    Run the full ingestion pipeline:
      1. Step 1 — CoT call (skipped if `skip_cot=True` or `extraction_payload` set)
      2. Step 2 — structured extraction → ParsedExercise
      3. Mapper — InteractionSpec → RelationSpec via `to_parsed_exercise`
      4. Stage 2 — `validate_parsed_exercise(parsed)` cross-reference checks.
         On error, escalate per RQ-16 up to `max_validation_retries`.
      5. Auto-harvest — on retry success, persist (wrong, correct) pair.
      6. Stage 3 — `check_solve_preconditions(parsed)` + `_classify_outcome`.
      7. Compose `TeacherStatementIngestionResult` (contract v2).

CotReasoningModel
    Pydantic model holding the Step 1 CoT free-text output. Single
    field `reasoning: str`. `LLMAdapter.parse_structured(messages,
    CotReasoningModel)` returns one of these.

Modes
-----
Live mode (default): full two-step LLM flow with retry loop. Calls
`container["llm_adapter"]` and `container["correction_store"]`.

Cached/fixture mode (`extraction_payload` set): the Step 2 JSON is
provided as a string; the LLM is not called. No retry loop — failures
land directly as `outcome=guarded`. This is the test-suite hot path.
`skip_cot=True` further forces no Step 1 call (default behavior when
`extraction_payload` is set).

RQ-16 retry loop (live mode only)
---------------------------------
attempt 0 (initial): Step 1 (CoT) [pre-loop] + Step 2.
attempt 1 (1st retry): Step 2 only, with `validation_feedback`. CoT
    cached from attempt 0.
attempt 2 (2nd retry, last): Step 1 RE-RUNS with `structural_feedback`
    (accumulated errors from attempts 0 + 1), then Step 2 with
    `validation_feedback`.

LLM call counts:
  - Happy path: 2 (Step 1 ×1 + Step 2 ×1)
  - Recovers at attempt 1: 3 (Step 1 ×1 + Step 2 ×2)
  - Recovers at attempt 2: 5 (Step 1 ×2 + Step 2 ×3)
  - All fail: 5

Spec sources:
  ARCHITECTURE.md §"ingest_statement use case — orchestration" (lines 3038-3168)
  ARCHITECTURE.md §RQ-15 (corrections injected at Step 1)
  ARCHITECTURE.md §RQ-16 (tiered retry escalation)
  pr-details.md PR-19 (lines 1457-1531)
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from prototype_v3.llm_core.llm_adapter import LLMProviderError

# Per ARCHITECTURE.md §"Application layer — ingestion orchestrators":
# only provider-level exceptions are caught and downgraded to "guarded".
# Programmer errors (ValueError, AttributeError, KeyError) bubble.
PROVIDER_EXCEPTIONS = (LLMProviderError, httpx.HTTPError, asyncio.TimeoutError)

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    ParsedExercise,
    _classify_outcome,
    check_solve_preconditions,
    validate_parsed_exercise,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    ValidationError as Stage2ValidationError,
)
from prototype_v3.subject_modules.physics.ingestion.application.dto import (
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    StatementGoalHint,
    StatementScenarioHint,
    StatementSymbolHint,
    TeacherStatementIngestionResult,
)
from prototype_v3.subject_modules.physics.ingestion.engine.mappers import (
    to_parsed_exercise,
)
from prototype_v3.subject_modules.physics.ingestion.engine.prompt_builder import (
    build_cot_prompt,
    build_extraction_prompt,
)
from prototype_v3.subject_modules.physics.ingestion.engine.response_parser import (
    parse_extraction,
)

_CONTRACT_VERSION = "teacher_statement_ingestion.v2"


class CotReasoningModel(BaseModel):
    """Step-1 (Chain-of-Thought) LLM response shape.

    Single field — the free-text Greek+English reasoning string the
    Anthropic adapter returns. Step 2 prompts replay this as an
    `assistant` role message so the model produces structured JSON
    conditioned on its own analysis.
    """

    reasoning: str


# ----------------------------------------------------------------------
# ingest_statement — main entry point
# ----------------------------------------------------------------------
def ingest_statement(
    statement_text: str,
    extraction_payload: str | None = None,
    *,
    container: dict[str, Any],
    skip_cot: bool = False,
    max_validation_retries: int = 3,
) -> TeacherStatementIngestionResult:
    """Two-step LLM orchestration + RQ-16 retry escalation + auto-harvest.

    See module docstring for the full semantics.
    """
    llm_adapter = container["llm_adapter"]
    correction_store = container["correction_store"]

    cached_mode = extraction_payload is not None
    use_cot = not skip_cot and not cached_mode

    # ------------------------------------------------------------------
    # Step 1 — initial CoT call (live mode only, pre-loop)
    # ------------------------------------------------------------------
    cot_reasoning = ""
    corrections: tuple[tuple[str, str, str], ...] = ()
    if use_cot:
        correction_examples = correction_store.query_by_text(statement_text)
        corrections = tuple(
            (ce.statement, _excerpt(ce.wrong_output), _excerpt(ce.correct_output))
            for ce in correction_examples
        )
        cot_messages = build_cot_prompt(statement_text, corrections=corrections)
        try:
            cot_response = llm_adapter.parse_structured(cot_messages, CotReasoningModel)
        except PROVIDER_EXCEPTIONS as exc:
            return _guarded_result(
                statement_text=statement_text,
                errors=(),
                cot_reasoning="",
                provider_error=exc,
            )
        cot_reasoning = cot_response.reasoning

    # ------------------------------------------------------------------
    # Step 2 — extraction loop (Stage 2 retry escalation per RQ-16)
    # ------------------------------------------------------------------
    attempts = 1 if cached_mode else max_validation_retries
    accumulated_errors: list[Stage2ValidationError] = []
    original_wrong_payload: dict[str, Any] | None = None
    parsed_exercise: ParsedExercise | None = None
    last_errors: tuple[Stage2ValidationError, ...] = ()
    last_raw_json = ""

    for attempt_index in range(attempts):
        # RQ-16 tier-2 escalation: on the LAST attempt (when we have
        # accumulated errors from earlier attempts), re-run Step 1 with
        # structural_feedback so a structurally-wrong CoT can be
        # re-reasoned rather than band-aid patched at Step 2.
        if attempt_index > 0 and attempt_index == attempts - 1 and use_cot and accumulated_errors:
            cot_messages = build_cot_prompt(
                statement_text,
                corrections=corrections,
                structural_feedback=tuple(accumulated_errors),
            )
            try:
                cot_response = llm_adapter.parse_structured(cot_messages, CotReasoningModel)
            except PROVIDER_EXCEPTIONS as exc:
                return _guarded_result(
                    statement_text=statement_text,
                    errors=tuple(accumulated_errors),
                    cot_reasoning=cot_reasoning,
                    provider_error=exc,
                )
            cot_reasoning = cot_response.reasoning

        # ----- Step 2 call (or cached parse) -----
        if cached_mode:
            try:
                raw_exercise = parse_extraction(extraction_payload or "")
                last_raw_json = extraction_payload or ""
            except ValidationError as exc:
                return _guarded_result(
                    statement_text=statement_text,
                    errors=(),
                    cot_reasoning=cot_reasoning,
                    pydantic_error=exc,
                )
        else:
            ext_messages = build_extraction_prompt(
                statement_text,
                cot_reasoning,
                validation_feedback=tuple(accumulated_errors) if accumulated_errors else None,
            )
            try:
                raw_exercise = llm_adapter.parse_structured(ext_messages, ParsedExercise)
                last_raw_json = raw_exercise.model_dump_json()
            except (ValidationError, *PROVIDER_EXCEPTIONS) as exc:
                # Stage 1 Pydantic structural failure OR provider exception —
                # both terminate the loop with guarded outcome. Programmer
                # errors (ValueError, AttributeError) bubble per ARCH:3201.
                return _guarded_result(
                    statement_text=statement_text,
                    errors=tuple(accumulated_errors),
                    cot_reasoning=cot_reasoning,
                    provider_error=exc,
                )

        # ----- Mapper (InteractionSpec → RelationSpec) -----
        parsed_exercise = to_parsed_exercise(raw_exercise)

        # ----- Stage 2 — cross-reference validation -----
        errors = validate_parsed_exercise(parsed_exercise)
        # «error» severity errors trigger retry; warnings stay.
        blocking_errors = tuple(e for e in errors if e.severity == "error")
        if not blocking_errors:
            break  # clean extraction (warnings tolerated by Stage 3)

        # Track first attempt's wrong payload for auto-harvest.
        if attempt_index == 0:
            original_wrong_payload = raw_exercise.model_dump()
        accumulated_errors.extend(blocking_errors)
        last_errors = blocking_errors

        # On the final attempt, fall through to guarded.
        if attempt_index + 1 >= attempts:
            return _guarded_result(
                statement_text=statement_text,
                errors=last_errors,
                cot_reasoning=cot_reasoning,
            )

    # ------------------------------------------------------------------
    # Stage 2 retry succeeded after ≥ 1 round → auto-harvest
    # ------------------------------------------------------------------
    if not cached_mode and original_wrong_payload is not None and parsed_exercise is not None:
        correction_store.harvest(
            statement_text=statement_text,
            wrong_extraction=original_wrong_payload,
            correct_extraction=parsed_exercise.model_dump(),
            reason=_format_errors_brief(accumulated_errors),
            stage="stage_2_cross_reference",
        )

    assert parsed_exercise is not None  # type-narrowing for the rest of the flow

    # ------------------------------------------------------------------
    # Stage 3 — solve-time precondition check
    # ------------------------------------------------------------------
    precondition_report = check_solve_preconditions(parsed_exercise)
    outcome_code = _classify_outcome(precondition_report)

    # ------------------------------------------------------------------
    # DTO composition
    # ------------------------------------------------------------------
    snapshot = _build_snapshot(parsed_exercise, cot_reasoning)
    path_preparation = PathPreparation(
        outcome_code=outcome_code,
        summary=precondition_report.summary,
        parsed_exercise=parsed_exercise,
        blocking_fields=precondition_report.blocking_fields,
        warning_codes=precondition_report.warning_codes,
    )
    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code=outcome_code,
        summary=precondition_report.summary,
        statement_text=statement_text,
        extraction_snapshot=snapshot,
        path_preparation=path_preparation,
        raw_extraction_payload=last_raw_json,
        issues=precondition_report.issues,
    )


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _build_snapshot(
    exercise: ParsedExercise,
    cot_reasoning: str,
) -> StatementExtractionSnapshot:
    """Compose the diagnostic snapshot. Body 0 projection per spec —
    multi-body consumers iterate `path_preparation.parsed_exercise`
    directly for full data."""
    body_0 = exercise.body_timelines[0]
    goals_hints = tuple(
        StatementGoalHint(
            id=g.id,
            label=g.label,
            quantity_hint=g.quantity,
            extra_known_hints=tuple(
                StatementSymbolHint(raw_symbol=k, normalized_symbol=k, role="extra_known", numeric_value=v)
                for k, v in g.extra_known.items()
            ),
        )
        for g in exercise.goals
    )
    givens_hints = tuple(
        StatementSymbolHint(raw_symbol=k, normalized_symbol=k, role="given", numeric_value=v)
        for k, v in exercise.known.items()
    )
    return StatementExtractionSnapshot(
        scenario=StatementScenarioHint(
            body_count=exercise.body_count,
            phase_count=len(body_0.phases),
        ),
        givens=givens_hints,
        goals=goals_hints,
        phase_events=tuple(body_0.phase_events.items()),
        regime_segments=tuple(body_0.segment_regimes),
        cot_reasoning=cot_reasoning,
    )


def _excerpt(payload: dict[str, Any], max_chars: int = 200) -> str:
    """Render a dict as a short JSON-string excerpt for prompt injection."""
    import json

    text = json.dumps(payload, ensure_ascii=False)
    return text if len(text) <= max_chars else text[: max_chars - 1] + "…"


def _format_errors_brief(errors: list[Stage2ValidationError]) -> str:
    """One-line reason for `correction_store.harvest`."""
    return "; ".join(f"{e.code}@{e.field}" for e in errors)


def _guarded_result(
    *,
    statement_text: str,
    errors: tuple[Stage2ValidationError, ...] = (),
    cot_reasoning: str = "",
    provider_error: Exception | None = None,
    pydantic_error: ValidationError | None = None,
) -> TeacherStatementIngestionResult:
    """Build a `TeacherStatementIngestionResult(outcome="guarded")` for
    terminal failures: Stage 1 unrecoverable, all retries exhausted,
    cached-mode invalid payload, or LLM provider exception.
    """
    issues: list[IngestionIssue] = []
    for err in errors:
        issues.append(
            IngestionIssue(
                code=err.code,
                severity=err.severity,
                field=err.field,
                message=err.message,
            )
        )
    if pydantic_error is not None:
        issues.append(
            IngestionIssue(
                code="stage_1_pydantic_validation",
                severity="error",
                field="root",
                message=str(pydantic_error)[:500],
            )
        )
    if provider_error is not None:
        issues.append(
            IngestionIssue(
                code="llm_provider_failure",
                severity="error",
                field="root",
                message=f"{type(provider_error).__name__}: {provider_error}"[:500],
            )
        )
    snapshot = StatementExtractionSnapshot(cot_reasoning=cot_reasoning)
    summary = (
        "guarded: " + "; ".join(f"[{e.code}]" for e in issues)
        if issues
        else "guarded: no recoverable extraction"
    )
    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code="guarded",
        summary=summary[:200],
        statement_text=statement_text,
        extraction_snapshot=snapshot,
        path_preparation=PathPreparation(
            outcome_code="guarded",
            summary=summary[:200],
            parsed_exercise=None,
            blocking_fields={},
            warning_codes=(),
        ),
        raw_extraction_payload="",
        issues=tuple(issues),
    )


__all__ = [
    "CotReasoningModel",
    "_guarded_result",
    "ingest_statement",
]
