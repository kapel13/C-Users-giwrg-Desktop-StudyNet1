"""Smoke tests for the slim LLM ingestion scaffold."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.dto import (
    ExerciseCandidate,
    StatementExtractionSnapshot,
    TeacherStatementIngestionResult,
)
from prototype_v2.llm_ingestion.application.use_cases.ingest_exercise_statement import (
    ingest_exercise_statement,
)
from prototype_v2.llm_ingestion.engine.mappers import to_exercise_context
from prototype_v2.llm_ingestion.engine.prompt_builder import (
    build_statement_ingestion_prompt,
)
from prototype_v2.llm_ingestion.engine.response_parser import (
    parse_statement_extraction_json,
)


def test_prompt_builder_includes_statement_and_target_fields():
    prompt = build_statement_ingestion_prompt("A body is launched and lands later.")

    assert "scenario_id suggestion" in prompt
    assert "body_count" in prompt
    assert "phase_count suggestion" in prompt
    assert "A body is launched and lands later." in prompt


def test_response_parser_and_mapper_build_exercise_context():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"projectile_same_level","body_count":1,"phase_count":3,'
        '"givens":["v","theta","g"],"goal":"x"}'
    )

    context = to_exercise_context(extraction)

    assert extraction.givens == ("v", "theta", "g")
    assert extraction.goal == "x"
    assert context.scenario_id == "projectile_same_level"
    assert context.body_count == 1
    assert context.phase_count == 3


def test_mapper_prefers_registered_scenario_shape_over_llm_suggestions():
    extraction = parse_statement_extraction_json(
        '{"scenario_id":"projectile_same_level","body_count":7,"phase_count":99,'
        '"givens":["v","theta","g"],"goal":"x"}'
    )

    context = to_exercise_context(extraction)

    assert context.scenario_id == "projectile_same_level"
    assert context.body_count == 1
    assert context.phase_count == 3


def test_ingest_exercise_statement_returns_usable_candidate_for_strong_registered_scenario():
    result = ingest_exercise_statement(
        "A projectile is launched and later lands at the same level.",
        (
            '{"scenario_id":"projectile_same_level","body_count":1,"phase_count":3,'
            '"givens":["v","theta","g"],"goal":"x"}'
        ),
    )

    assert isinstance(result, TeacherStatementIngestionResult)
    assert result.contract_version == "teacher_statement_ingestion.v1"
    assert result.outcome_code == "usable"
    assert result.is_usable is True
    assert result.requires_review is False
    assert result.path_generation_ready is True
    assert result.exercise_candidate.scenario.resolved_scenario_id == "projectile_same_level"
    assert result.exercise_candidate.goal is not None
    assert result.exercise_candidate.goal.normalized_symbol == "x"
    assert tuple(item.normalized_symbol for item in result.exercise_candidate.givens) == ("v", "theta", "g")
    assert result.path_preparation.outcome_code == "ready"
    assert result.path_preparation.prepared_context is not None
    assert result.path_preparation.prepared_context.scenario_id == "projectile_same_level"
    assert result.issues == tuple()


def test_ingest_exercise_statement_returns_weak_candidate_with_warnings_for_unresolved_symbols():
    result = ingest_exercise_statement(
        "A body moves with one unknown teacher-side symbol.",
        (
            '{"scenario_id":"kinematics_1d_const_accel","body_count":1,"phase_count":2,'
            '"givens":["v0","mystery","t"],"goal":"v"}'
        ),
    )

    assert result.outcome_code == "weak"
    assert result.is_usable is True
    assert result.requires_review is True
    assert result.path_generation_ready is True
    assert result.path_preparation.outcome_code == "weak"
    assert "given:mystery" in result.exercise_candidate.unresolved_fields
    assert tuple(issue.code for issue in result.issues) == ("unresolved_given_symbol",)
    assert result.path_preparation.prepared_context is not None
    assert result.path_preparation.prepared_context.scenario_id == "kinematics_1d_const_accel"


def test_ingest_exercise_statement_returns_fallback_candidate_for_unknown_scenario():
    result = ingest_exercise_statement(
        "A statement with an unsupported scenario hint.",
        (
            '{"scenario_id":"mystery_launch","body_count":2,"phase_count":4,'
            '"givens":["v","g"],"goal":"y"}'
        ),
    )

    assert result.outcome_code == "fallback"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_ready is False
    assert result.exercise_candidate.scenario.raw_scenario_id == "mystery_launch"
    assert result.exercise_candidate.scenario.resolved_scenario_id == ""
    assert result.path_preparation.outcome_code == "fallback"
    assert result.path_preparation.prepared_context is None
    assert tuple(issue.code for issue in result.issues) == ("unknown_scenario_id",)


def test_ingest_exercise_statement_returns_guarded_result_for_invalid_payload():
    result = ingest_exercise_statement(
        "Broken extraction payload.",
        "not-json",
    )

    assert result.outcome_code == "guarded"
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.path_generation_ready is False
    assert result.path_preparation.outcome_code == "guarded"
    assert result.path_preparation.prepared_context is None
    assert result.exercise_candidate.missing_fields == ("scenario_id", "givens", "goal")
    assert tuple(issue.code for issue in result.issues) == ("invalid_extraction_payload",)


def test_ingest_exercise_statement_exposes_stable_application_output_shape():
    result = ingest_exercise_statement(
        "A vertical throw statement.",
        (
            '{"scenario_id":"vertical_throw_to_top","body_count":9,"phase_count":9,'
            '"givens":["u","g"],"goal":"dy"}'
        ),
    )

    assert isinstance(result, TeacherStatementIngestionResult)
    assert isinstance(result.extraction_snapshot, StatementExtractionSnapshot)
    assert isinstance(result.exercise_candidate, ExerciseCandidate)
    assert result.extraction_snapshot.scenario.used_registered_shape is True
    assert result.exercise_candidate.scenario.body_count == 1
    assert result.exercise_candidate.scenario.phase_count == 2
    assert tuple(issue.code for issue in result.issues) == ("registered_scenario_shape_applied",)
