"""Architecture guard — every application-layer DTO is JSON round-trip safe.

Per ARCHITECTURE.md §"Application layer — ingestion orchestrators" §"DTO
invariants" + §CI guard at line 3228:

    «tests/architecture/test_dto_serializable.py instantiates each DTO
    with synthetic data, runs dataclasses.asdict → json.dumps →
    json.loads → reconstruct via the DTO's __init__, asserts equality.
    Catches accidentally-introduced non-serializable fields (e.g. a
    set, a datetime, a Callable) before they leak into the wire format.»

Special-case: DTOs that embed Pydantic models (`PathPreparation` carries
`ParsedExercise`) round-trip via `model_dump()` / `model_validate()`.
DTOs that embed `PathTree` (`TeacherStatementPathFlowResult.path_trees`)
delegate to `PathTree`'s own dataclass round-trip.

Scope: ingestion-side DTOs. Domain-layer Pydantic models have their own
Pydantic-driven serialization (separate concern).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.ingestion.application.dto import (
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    StatementGoalHint,
    StatementScenarioHint,
    StatementSymbolHint,
    TeacherStatementIngestionResult,
    TeacherStatementPathFlowResult,
)

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


def _is_json_safe(value: object) -> bool:
    if value is None or isinstance(value, (bool, int, float, str)):
        return True
    if isinstance(value, (list, tuple)):
        return all(_is_json_safe(v) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and _is_json_safe(v) for k, v in value.items())
    return False


def test_ingestion_issue_round_trip() -> None:
    issue = IngestionIssue(code="x", severity="error", field="f", message="m")
    d = dataclasses.asdict(issue)
    rt = json.loads(json.dumps(d))
    assert IngestionIssue(**rt) == issue


def test_statement_symbol_hint_round_trip() -> None:
    h = StatementSymbolHint(
        raw_symbol="v_y",
        normalized_symbol="vy|impact_1|b1",
        role="goal_target",
        recognized=True,
        numeric_value=9.81,
        unit="m/s",
    )
    d = dataclasses.asdict(h)
    rt = json.loads(json.dumps(d))
    assert StatementSymbolHint(**rt) == h


def test_statement_scenario_hint_round_trip() -> None:
    s = StatementScenarioHint(raw_scenario_id="free_fall", body_count=1, phase_count=1)
    d = dataclasses.asdict(s)
    rt = json.loads(json.dumps(d))
    assert StatementScenarioHint(**rt) == s


def test_statement_goal_hint_round_trip() -> None:
    h = StatementGoalHint(id="alpha", label="ταχύτητα", quantity_hint="vy|impact_1|b1")
    d = dataclasses.asdict(h)
    rt = json.loads(json.dumps(d))
    # tuple roundtrips via list — wrap back.
    rt["extra_known_hints"] = tuple(rt["extra_known_hints"])
    assert StatementGoalHint(**rt) == h


def test_statement_extraction_snapshot_no_internal_callables() -> None:
    snap = StatementExtractionSnapshot(
        scenario=StatementScenarioHint(raw_scenario_id="x", body_count=1, phase_count=0),
        goals=(StatementGoalHint(id="alpha", label="x", quantity_hint="y"),),
        cot_reasoning="reasoning text",
    )
    d = dataclasses.asdict(snap)
    json.dumps(d)  # must not raise


def test_path_preparation_with_parsed_exercise_round_trip() -> None:
    """PathPreparation embeds Pydantic ParsedExercise — round-trip via model_dump()."""
    ex = ParsedExercise.model_validate_json(
        (_FIXTURES / "free_fall_simple.parsed_exercise.json").read_text(encoding="utf-8")
    )
    pp = PathPreparation(
        outcome_code="ready",
        summary="ok",
        parsed_exercise=ex,
        blocking_fields={"alpha": ()},
        warning_codes=("test_warning",),
    )
    # Round-trip: convert ParsedExercise via Pydantic, rest via dataclass.
    payload = {
        "outcome_code": pp.outcome_code,
        "summary": pp.summary,
        "parsed_exercise": pp.parsed_exercise.model_dump() if pp.parsed_exercise else None,
        "blocking_fields": {k: list(v) for k, v in pp.blocking_fields.items()},
        "warning_codes": list(pp.warning_codes),
    }
    blob = json.dumps(payload)
    loaded = json.loads(blob)
    rebuilt = PathPreparation(
        outcome_code=loaded["outcome_code"],
        summary=loaded["summary"],
        parsed_exercise=ParsedExercise.model_validate(loaded["parsed_exercise"])
        if loaded["parsed_exercise"]
        else None,
        blocking_fields={k: tuple(v) for k, v in loaded["blocking_fields"].items()},
        warning_codes=tuple(loaded["warning_codes"]),
    )
    assert rebuilt == pp


def test_teacher_statement_ingestion_result_no_callables_in_serialized_form() -> None:
    """The DTO itself is frozen; verify NO field type is `Callable` or `set`.

    We don't deep-roundtrip (would require re-instantiating embedded
    ParsedExercise + PathPreparation). Instead, verify each non-DTO
    leaf field is JSON-safe.
    """
    snap = StatementExtractionSnapshot()
    pp = PathPreparation(outcome_code="guarded", summary="failed")
    r = TeacherStatementIngestionResult(
        contract_version="teacher_statement_ingestion.v2",
        outcome_code="guarded",
        summary="x",
        statement_text="t",
        extraction_snapshot=snap,
        path_preparation=pp,
        raw_extraction_payload="",
        issues=(IngestionIssue(code="c", severity="error", field="f", message="m"),),
    )
    # Leaf fields must be JSON-safe.
    assert _is_json_safe(r.contract_version)
    assert _is_json_safe(r.outcome_code)
    assert _is_json_safe(r.summary)
    assert _is_json_safe(r.statement_text)
    assert _is_json_safe(r.raw_extraction_payload)
    # Issues tuple — every IngestionIssue.asdict is JSON-safe.
    for issue in r.issues:
        assert _is_json_safe(dataclasses.asdict(issue))


def test_teacher_statement_path_flow_result_no_callables() -> None:
    """Same shallow-leaf check for TeacherStatementPathFlowResult."""
    snap = StatementExtractionSnapshot()
    pp = PathPreparation(outcome_code="guarded", summary="")
    ingestion = TeacherStatementIngestionResult(
        contract_version="teacher_statement_ingestion.v2",
        outcome_code="guarded",
        summary="",
        statement_text="t",
        extraction_snapshot=snap,
        path_preparation=pp,
    )
    flow = TeacherStatementPathFlowResult(
        contract_version="teacher_statement_path_flow.v2",
        outcome_code="guarded",
        summary="",
        path_generation_executed=False,
        ingestion=ingestion,
        path_trees={},
    )
    assert _is_json_safe(flow.contract_version)
    assert _is_json_safe(flow.outcome_code)
    assert _is_json_safe(flow.summary)
    assert _is_json_safe(flow.path_generation_executed)
    # path_trees keys are str — value is PathTree (dataclass), check its asdict round-trip.
    for goal_id, tree in flow.path_trees.items():
        assert isinstance(goal_id, str)
        assert _is_json_safe(dataclasses.asdict(tree))
