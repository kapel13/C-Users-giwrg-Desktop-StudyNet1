"""End-to-end application contract tests for the teacher-side statement flow."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.dto import TeacherStatementPathFlowResult
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.path_discovery.application.dto import TeacherPathGenerationOutcomeCode


def test_teacher_statement_flow_returns_ready_result_when_paths_are_generated():
    """Old-format payload — no exercise produced, path generation skipped."""
    result = generate_teacher_paths_from_statement(
        "A horizontal launch starts from height 20 m with g = 10 m/s^2; find the impact time.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":['
            '{"symbol":"y0","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    assert isinstance(result, TeacherStatementPathFlowResult)
    assert result.contract_version == "teacher_statement_path_flow.v1"
    assert result.outcome_code == "guarded"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED


def test_teacher_statement_flow_accepts_height_alias_for_horizontal_launch():
    """Old-format payload with 'height' alias — no longer aliased, no exercise."""
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally from a height of 20 m with g = 10 m/s^2; find the impact time.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
            '"givens":['
            '{"symbol":"height","value":20,"unit":"m"},'
            '{"symbol":"g","value":10,"unit":"m/s^2"}],'
            '"goal":"t"}'
        ),
    )

    assert result.outcome_code == "guarded"
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.exercise_candidate.givens[0].normalized_symbol == "height"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED


def test_teacher_statement_flow_returns_ready_result_with_phase_and_regime_payload():
    result = generate_teacher_paths_from_statement(
        "A body is launched horizontally from a height of 20 m with g = 10 m/s^2; find the impact time.",
        (
            '{"scenario_id":"horizontal_launch","body_count":1,'
            '"phase_events":['
            '{"phase_id":"p0","event":"launch"},'
            '{"phase_id":"p1","event":"impact"}],'
            '"regime_segments":['
            '{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
            '"givens":['
            '{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
            '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
            '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""}}'
        ),
    )

    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.has_prepared_exercise is True
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.READY
    assert result.teacher_paths.has_paths is True


def test_teacher_statement_flow_is_guarded_when_candidate_is_not_fully_prepared():
    result = generate_teacher_paths_from_statement(
        "A projectile is launched and later lands at the same level.",
        (
            '{"scenario_id":"projectile_same_level","body_count":1,"phase_count":3,'
            '"givens":["v","theta","g"],"goal":"x"}'
        ),
    )

    assert result.outcome_code == "guarded"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.outcome_code == "usable"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED
    assert any(issue.code == "missing_exercise" for issue in result.teacher_paths.issues)


def test_teacher_statement_flow_preserves_fallback_when_scenario_is_unknown():
    result = generate_teacher_paths_from_statement(
        "A statement with an unsupported scenario hint.",
        (
            '{"scenario_id":"mystery_launch","body_count":2,"phase_count":4,'
            '"givens":["v","g"],"goal":"y"}'
        ),
    )

    assert result.outcome_code == "fallback"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_executed is False
    assert result.has_prepared_exercise is False
    assert result.ingestion.outcome_code == "fallback"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED
