"""Tests for `physics/ingestion/application/use_cases/ingest_statement.py` (PR-19).

Per ARCHITECTURE.md §"ingest_statement use case — orchestration"
+ §RQ-15 (corrections at Step 1) + §RQ-16 (tiered retry escalation)
+ pr-details PR-19 acceptance criteria.

Coverage (mapped 1:1 to pr-details PR-19 §"Acceptance criteria"):
  - Happy path: Step 1 + Step 2 → outcome=ready, 2 LLM calls.
  - Stage 2 error → attempt-2 retry with validation_feedback → success
    on attempt 2; 3 LLM calls total (Step 1 ×1 + Step 2 ×2); auto-harvest
    captures (original_wrong, final_correct).
  - Attempt-3 escalation: errors on 1+2, success on 3 — 5 LLM calls
    (Step 1 ×2 + Step 2 ×3); Step 1 re-run prompt carries
    structural_feedback derived from accumulated errors; auto-harvest fires.
  - All retries fail → outcome=guarded, 5 calls, no auto-harvest.
  - Cached mode (extraction_payload set): no LLM calls; valid → success;
    invalid (Stage 2 errors) → guarded.
  - Auto-harvest dedup: same (statement, wrong, correct) twice → 1 entry.

Plus reviewer-grade:
  - DTOs frozen + correct fields.
  - CotReasoningModel Pydantic shape.
  - Stage 3 outcome wiring (collision warning → needs_review).
  - Container key access (only `llm_adapter` + `correction_store` consumed).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.ingestion.application.dto import (
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    StatementGoalHint,
    TeacherStatementIngestionResult,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.ingest_statement import (
    CotReasoningModel,
    _guarded_result,
    ingest_statement,
)
from prototype_v3.subject_modules.physics.ingestion.correction_store import (
    PhysicsCorrectionStore,
)
from prototype_v3.tests.test_helpers import RetryingStubLLMAdapter

_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


# ----------------------------------------------------------------------
# Helpers — fixtures, container builder
# ----------------------------------------------------------------------
def _load_fixture(name: str) -> ParsedExercise:
    path = _FIXTURES_DIR / f"{name}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(path.read_text(encoding="utf-8"))


def _empty_corrections_store(tmp_path: Path) -> PhysicsCorrectionStore:
    p = tmp_path / "corrections.json"
    p.write_text(json.dumps({"schema_version": 1, "corrections": []}), encoding="utf-8")
    return PhysicsCorrectionStore(p)


def _container(stub: RetryingStubLLMAdapter, tmp_path: Path) -> dict:
    return {
        "llm_adapter": stub,
        "correction_store": _empty_corrections_store(tmp_path),
    }


def _bad_extraction_with_stage2_error(base: ParsedExercise) -> ParsedExercise:
    """Build a Pydantic-valid ParsedExercise that fails Stage 2 cross-
    reference validation. We add `rough_surface` AND `no_friction` to the
    same segment — Stage 2 catches `tag_coherence_friction_no_friction`
    (severity=error) but Stage 1 (Pydantic structural) accepts the tags
    individually.
    """
    bad = base.model_dump()
    # Mutate first segment to have BOTH conflicting tags.
    bad["body_timelines"][0]["segment_regimes"][0]["tags"] = [
        "rough_surface",
        "no_friction",
        "constant_acceleration",
    ]
    return ParsedExercise.model_validate(bad)


def _cot(reasoning: str = "stub reasoning") -> CotReasoningModel:
    return CotReasoningModel(reasoning=reasoning)


# ----------------------------------------------------------------------
# CotReasoningModel
# ----------------------------------------------------------------------
class TestCotReasoningModel:
    def test_carries_reasoning_string(self) -> None:
        m = CotReasoningModel(reasoning="abc")
        assert m.reasoning == "abc"

    def test_pydantic_validates_str(self) -> None:
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            CotReasoningModel(reasoning=123)  # not a string


# ----------------------------------------------------------------------
# DTO shape (PR-19 ships the ingestion-side DTOs PR-19 itself returns)
# ----------------------------------------------------------------------
class TestDTOs:
    def test_ingestion_issue_frozen(self) -> None:
        issue = IngestionIssue(code="x", severity="error", field="f", message="m")
        with pytest.raises((AttributeError, Exception)):
            issue.code = "y"

    def test_statement_goal_hint_carries_id_label_quantity(self) -> None:
        h = StatementGoalHint(
            id="alpha",
            label="ταχύτητα",
            quantity_hint="vy|impact_1|b1",
            extra_known_hints=(),
        )
        assert h.id == "alpha"
        assert h.label == "ταχύτητα"
        assert h.quantity_hint == "vy|impact_1|b1"

    def test_path_preparation_has_parsed_exercise_property(self) -> None:
        ex = _load_fixture("free_fall_simple")
        pp = PathPreparation(
            outcome_code="ready",
            summary="ok",
            parsed_exercise=ex,
            blocking_fields={},
            warning_codes=(),
        )
        assert pp.has_parsed_exercise is True

        pp2 = PathPreparation(
            outcome_code="guarded",
            summary="failed",
            parsed_exercise=None,
            blocking_fields={},
            warning_codes=(),
        )
        assert pp2.has_parsed_exercise is False

    def test_teacher_statement_ingestion_result_contract_v2(self) -> None:
        ex = _load_fixture("free_fall_simple")
        snap = StatementExtractionSnapshot(
            goals=(
                StatementGoalHint(id="alpha", label="x", quantity_hint="y|drop_0|b1", extra_known_hints=()),
            ),
            phase_events=(),
            regime_segments=(),
            cot_reasoning="",
        )
        pp = PathPreparation(
            outcome_code="ready",
            summary="",
            parsed_exercise=ex,
            blocking_fields={},
            warning_codes=(),
        )
        r = TeacherStatementIngestionResult(
            contract_version="teacher_statement_ingestion.v2",
            outcome_code="ready",
            summary="",
            statement_text="test",
            extraction_snapshot=snap,
            path_preparation=pp,
            raw_extraction_payload="",
            issues=(),
        )
        assert r.contract_version == "teacher_statement_ingestion.v2"
        assert r.outcome_code == "ready"


# ----------------------------------------------------------------------
# Live mode — happy path
# ----------------------------------------------------------------------
class TestLiveModeHappyPath:
    def test_two_llm_calls_outcome_ready(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        stub = RetryingStubLLMAdapter([_cot(), ex])
        result = ingest_statement(
            statement_text="Σώμα μάζας 2 kg πέφτει.",
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 2
        # 1st call returns CoT, 2nd call returns extraction.
        assert stub.calls[0][1] is CotReasoningModel
        assert stub.calls[1][1] is ParsedExercise
        assert result.outcome_code == "ready"
        assert result.path_preparation.parsed_exercise is not None

    def test_corrections_query_at_step_1_only(self, tmp_path: Path) -> None:
        # RQ-15: corrections injected at Step 1 (CoT) only. Even if the
        # store has a matching correction, Step 2's prompt does not
        # include it. Verified via call inspection.
        ex = _load_fixture("free_fall_simple")
        stub = RetryingStubLLMAdapter([_cot(), ex])
        container = _container(stub, tmp_path)
        # Pre-populate the store with one correction so query_by_text
        # has something to find.
        container["correction_store"].harvest(
            statement_text="Σώμα μάζας 2 kg πέφτει.",
            wrong_extraction={"sentinel": "wrong"},
            correct_extraction=ex.model_dump(),
            reason="r",
            stage="s",
        )
        ingest_statement(
            statement_text="Σώμα μάζας 2 kg πέφτει.",
            container=container,
        )
        # Step 1's prompt (calls[0][0]) is allowed to contain corrections.
        # Step 2's prompt (calls[1][0]) MUST NOT contain the correction
        # template header.
        step2_messages_text = " ".join(m["content"] for m in stub.calls[1][0])
        assert "Διορθώσεις για παρόμοια προβλήματα:" not in step2_messages_text


# ----------------------------------------------------------------------
# Live mode — Stage 2 retry (attempt 2 succeeds)
# ----------------------------------------------------------------------
class TestStage2RetryAttempt2:
    def test_attempt2_retry_succeeds_3_calls_total(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot(), bad, ex])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
        )
        # 1 CoT + 2 extraction calls. Step 1 is NOT re-run (only on the
        # last attempt per RQ-16; success on attempt 2 means attempt 3
        # never fires).
        assert stub.call_count == 3
        assert stub.calls[0][1] is CotReasoningModel
        assert stub.calls[1][1] is ParsedExercise
        assert stub.calls[2][1] is ParsedExercise
        assert result.outcome_code == "ready"

    def test_attempt2_retry_passes_validation_feedback(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot(), bad, ex])
        ingest_statement(statement_text="stmt", container=_container(stub, tmp_path))
        # Step 2 retry prompt (call index 2) MUST contain the validation
        # feedback header per RQ-16 attempt-2 template.
        retry_msgs = " ".join(m["content"] for m in stub.calls[2][0])
        assert "Στην προηγούμενη εξαγωγή σου εντοπίστηκαν" in retry_msgs

    def test_attempt2_success_triggers_auto_harvest(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot(), bad, ex])
        container = _container(stub, tmp_path)
        ingest_statement(statement_text="stmt", container=container)
        entries = container["correction_store"]._all_entries_for_test()
        assert len(entries) == 1
        # The harvested entry pairs the attempt-1 wrong extraction with
        # the attempt-2 correct extraction.
        e = entries[0]
        assert e.source == "auto_harvest"
        assert e.harvest_stage == "stage_2_cross_reference"


# ----------------------------------------------------------------------
# Live mode — Attempt-3 escalation (the most novel piece)
# ----------------------------------------------------------------------
class TestAttempt3Escalation:
    def test_5_calls_total_with_step1_rerun(self, tmp_path: Path) -> None:
        # Stub: bad on attempts 1+2, good on attempt 3 after Step 1 re-run.
        # Order: Step 1 (initial), Step 2 (a1 bad), Step 2 (a2 bad),
        # Step 1 (re-run with structural_feedback), Step 2 (a3 good).
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot("v1"), bad, bad, _cot("v2"), ex])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 5
        # Order of formats:
        formats = [c[1].__name__ for c in stub.calls]
        assert formats == [
            "CotReasoningModel",  # Step 1 initial
            "ParsedExercise",  # Step 2 attempt 1 (bad)
            "ParsedExercise",  # Step 2 attempt 2 (bad — validation_feedback)
            "CotReasoningModel",  # Step 1 RE-RUN (with structural_feedback)
            "ParsedExercise",  # Step 2 attempt 3 (good — validation_feedback)
        ]
        assert result.outcome_code == "ready"

    def test_step1_rerun_carries_structural_feedback(self, tmp_path: Path) -> None:
        # The 4th LLM call is Step 1 re-run. Its prompt must contain the
        # RQ-16 structural_feedback header (indicating the Stage 2 errors
        # accumulated from attempts 1 and 2 are propagated as structural
        # CoT feedback rather than just surface-level Step 2 fix-ups).
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot("v1"), bad, bad, _cot("v2"), ex])
        ingest_statement(statement_text="stmt", container=_container(stub, tmp_path))
        # 4th call (index 3) is the Step 1 re-run.
        rerun_msgs = " ".join(m["content"] for m in stub.calls[3][0])
        assert "Σε προηγούμενες προσπάθειες, η εξαγωγή απέτυχε δομικά" in rerun_msgs

    def test_attempt3_success_triggers_auto_harvest(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot("v1"), bad, bad, _cot("v2"), ex])
        container = _container(stub, tmp_path)
        ingest_statement(statement_text="stmt", container=container)
        entries = container["correction_store"]._all_entries_for_test()
        assert len(entries) == 1


# ----------------------------------------------------------------------
# Live mode — All retries fail
# ----------------------------------------------------------------------
class TestAllRetriesFail:
    def test_outcome_guarded_after_3_attempts(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        # All 3 Step-2 attempts return bad; Step 1 re-run still doesn't help.
        stub = RetryingStubLLMAdapter([_cot("v1"), bad, bad, _cot("v2"), bad])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 5
        assert result.outcome_code == "guarded"
        # Issues list contains the Stage 2 error codes from the final attempt.
        codes = {issue.code for issue in result.issues if issue.severity == "error"}
        assert "tag_coherence_friction_no_friction" in codes

    def test_no_auto_harvest_on_total_failure(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot("v1"), bad, bad, _cot("v2"), bad])
        container = _container(stub, tmp_path)
        ingest_statement(statement_text="stmt", container=container)
        entries = container["correction_store"]._all_entries_for_test()
        assert entries == []  # no harvest on terminal failure


# ----------------------------------------------------------------------
# Provider exceptions (LLM transport-level failures)
# ----------------------------------------------------------------------
class TestProviderExceptions:
    """When the LLM adapter raises (transient 5xx, network timeout, etc.),
    `ingest_statement` does NOT retry the LLM call — it falls through to
    `_guarded_result` with `llm_provider_failure` code. This is the
    explicit narrow-catch contract per ARCHITECTURE.md §"Application
    layer — ingestion orchestrators" (`PROVIDER_EXCEPTIONS` set).
    """

    def test_step1_provider_exception_yields_guarded(self, tmp_path: Path) -> None:
        from prototype_v3.llm_core.llm_adapter import LLMProviderError

        stub = RetryingStubLLMAdapter([LLMProviderError("simulated 503")])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
        )
        assert result.outcome_code == "guarded"
        assert any(i.code == "llm_provider_failure" for i in result.issues)
        # No further calls after the failure.
        assert stub.call_count == 1

    def test_step2_provider_exception_yields_guarded(self, tmp_path: Path) -> None:
        from prototype_v3.llm_core.llm_adapter import LLMProviderError

        # Step 1 succeeds, Step 2 raises.
        stub = RetryingStubLLMAdapter([_cot(), LLMProviderError("simulated rate limit")])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
        )
        assert result.outcome_code == "guarded"
        assert any(i.code == "llm_provider_failure" for i in result.issues)

    def test_programmer_error_bubbles(self, tmp_path: Path) -> None:
        """ARCH:3201 — non-provider exceptions (programmer errors) are NOT caught."""
        # ValueError simulates a bug in adapter logic. Should bubble, NOT be
        # downgraded to guarded.
        stub = RetryingStubLLMAdapter([ValueError("programmer error in adapter")])
        with pytest.raises(ValueError, match="programmer error"):
            ingest_statement(
                statement_text="stmt",
                container=_container(stub, tmp_path),
            )


# ----------------------------------------------------------------------
# Retry-budget edge cases (max_validation_retries variations)
# ----------------------------------------------------------------------
class TestRetryBudgetEdges:
    """The default `max_validation_retries=3` produces the 1+1+1 tier
    schedule (initial + Step 2 retry + Step 1 re-run + Step 2). With
    smaller budgets, the schedule compresses — and per the
    ARCHITECTURE pseudocode condition `attempt_index == attempts - 1`,
    the Step 1 re-run fires on whichever attempt is LAST. These tests
    pin that behavior explicitly so callers passing custom budgets
    understand what they get.
    """

    def test_max_retries_1_no_retry_after_failure(self, tmp_path: Path) -> None:
        # Single attempt: Step 1 + Step 2. Failure → guarded immediately.
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([_cot(), bad])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
            max_validation_retries=1,
        )
        assert result.outcome_code == "guarded"
        assert stub.call_count == 2  # Step 1 + Step 2 only

    def test_max_retries_2_compresses_escalation_into_attempt_1(self, tmp_path: Path) -> None:
        # With budget=2, attempt_index=1 IS the last attempt → Step 1
        # re-run fires there. Total: Step1 ×2 + Step2 ×2 = 4 calls.
        # This compresses the 3-attempt escalation schedule into 2
        # attempts. Callers using budget=2 get «escalation but tighter».
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter(
            [
                _cot("v1"),  # Step 1 initial
                bad,  # Step 2 attempt 0 (bad)
                _cot("v2"),  # Step 1 RE-RUN on attempt 1 (last)
                ex,  # Step 2 attempt 1 (good)
            ]
        )
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
            max_validation_retries=2,
        )
        assert result.outcome_code == "ready"
        assert stub.call_count == 4
        # Verify call sequence: Cot, ParsedExercise, Cot, ParsedExercise.
        formats = [c[1].__name__ for c in stub.calls]
        assert formats == [
            "CotReasoningModel",
            "ParsedExercise",
            "CotReasoningModel",  # the escalation
            "ParsedExercise",
        ]


# ----------------------------------------------------------------------
# Cached mode (extraction_payload set)
# ----------------------------------------------------------------------
class TestCachedMode:
    def test_cached_valid_payload_no_llm_calls(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        stub = RetryingStubLLMAdapter([])  # no responses needed
        result = ingest_statement(
            statement_text="stmt",
            extraction_payload=ex.model_dump_json(),
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 0
        assert result.outcome_code == "ready"

    def test_cached_invalid_payload_yields_guarded(self, tmp_path: Path) -> None:
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        stub = RetryingStubLLMAdapter([])
        result = ingest_statement(
            statement_text="stmt",
            extraction_payload=bad.model_dump_json(),
            container=_container(stub, tmp_path),
        )
        assert stub.call_count == 0
        # Cached mode does NOT retry — Stage 2 errors land directly on
        # the result as guarded.
        assert result.outcome_code == "guarded"

    def test_cached_skip_cot_default_for_payload_path(self, tmp_path: Path) -> None:
        # When extraction_payload is set, Step 1 is bypassed automatically.
        # No CotReasoningModel call ever happens.
        ex = _load_fixture("free_fall_simple")
        stub = RetryingStubLLMAdapter([])
        ingest_statement(
            statement_text="stmt",
            extraction_payload=ex.model_dump_json(),
            container=_container(stub, tmp_path),
        )
        assert all(c[1] is not CotReasoningModel for c in stub.calls)


# ----------------------------------------------------------------------
# Auto-harvest dedup
# ----------------------------------------------------------------------
class TestAutoHarvestDedup:
    def test_two_successful_retries_same_triple_dedup(self, tmp_path: Path) -> None:
        # Run ingest_statement twice with the same (statement, wrong, correct)
        # triple. PR-17's harvest dedup should skip the second one.
        ex = _load_fixture("free_fall_simple")
        bad = _bad_extraction_with_stage2_error(ex)
        container = {
            "llm_adapter": None,  # set per call
            "correction_store": _empty_corrections_store(tmp_path),
        }
        for _ in range(2):
            stub = RetryingStubLLMAdapter([_cot(), bad, ex])
            container["llm_adapter"] = stub
            ingest_statement(statement_text="stmt", container=container)
        entries = container["correction_store"]._all_entries_for_test()
        # Same triple harvested twice → dedup → 1 entry (or reinforce path
        # if dedup is bypassed by something else; spec is dedup, not reinforce).
        assert len(entries) == 1


# ----------------------------------------------------------------------
# Stage 3 outcome wiring (collision warning)
# ----------------------------------------------------------------------
class TestStage3OutcomeWiring:
    def test_collision_extraction_yields_needs_review(self, tmp_path: Path) -> None:
        # Build an extraction with a collision interaction. Stage 3 emits
        # `collision_out_of_scope_v3` warning → outcome=needs_review.
        #
        # PR-B1 (closes finding 1.3) wired Stage 3 reachability — for
        # `encounter_simple` the goal `dt|drop_0|meet_1|b1` is unreachable
        # via the current rule library. Without intervention the outcome
        # would become `fallback` (unreachability dominates warnings per
        # `_classify_outcome` order), masking the «collision warning»
        # contract this test checks.
        #
        # Fix: change the fixture to (collision interaction) by mutating
        # in place AND inject the goal target as `extra_known` so Stage 3
        # reachability says «goal already in known set, ready». This
        # keeps the test's invariant (collision → warning → needs_review)
        # without depending on rule-library completeness for encounter
        # solving (which is v3.x scope per `_DRAFT_FIXTURES`).
        ex = _load_fixture("encounter_simple")
        with_collision = ex.model_dump()
        with_collision["interactions"] = [
            {
                "type": "collision",
                "body_phases": {"1": "meet_1", "2": "meet_1"},
                "axes": ["y"],
                "shared_time_from": {},
            }
        ]
        # Add goal target to the goal's extra_known so Stage 3 reachability
        # treats it as already known (avoid the encounter_simple draft
        # fallback masking the collision warning we want to test).
        for goal_dict in with_collision["goals"]:
            goal_dict["extra_known"] = {**goal_dict.get("extra_known", {}), goal_dict["quantity"]: 0.0}
        ex_collision = ParsedExercise.model_validate(with_collision)
        stub = RetryingStubLLMAdapter([_cot(), ex_collision])
        result = ingest_statement(
            statement_text="stmt",
            container=_container(stub, tmp_path),
        )
        assert result.outcome_code == "needs_review"


# ----------------------------------------------------------------------
# _guarded_result helper (terminal-failure DTO factory)
# ----------------------------------------------------------------------
class TestGuardedResultHelper:
    def test_guarded_result_outcome_is_guarded(self) -> None:
        result = _guarded_result(
            statement_text="stmt",
            errors=(),
            cot_reasoning="",
        )
        assert result.outcome_code == "guarded"
        assert result.path_preparation.parsed_exercise is None


# ----------------------------------------------------------------------
# Module surface
# ----------------------------------------------------------------------
def test_module_exports_ingest_statement_and_cot_model() -> None:
    from prototype_v3.subject_modules.physics.ingestion.application.use_cases import (
        ingest_statement as module,
    )

    assert hasattr(module, "ingest_statement")
    assert hasattr(module, "CotReasoningModel")
    assert "ingest_statement" in module.__all__
    assert "CotReasoningModel" in module.__all__
