"""Smoke tests for the slim LLM ingestion scaffold."""

from __future__ import annotations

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
