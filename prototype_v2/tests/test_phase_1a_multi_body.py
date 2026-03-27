"""Phase 1A targeted tests: multi-body awareness through teacher-side pipeline."""

from __future__ import annotations

import json
from dataclasses import replace

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.llm_ingestion.application.use_cases.ingest_exercise_statement import (
    ingest_exercise_statement,
)
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.llm_ingestion.engine.mappers import to_exercise_context
from prototype_v2.llm_ingestion.engine.response_parser import (
    StatementExtraction,
    StatementPhaseEvent,
    StatementRegimeSegment,
    parse_statement_extraction_json,
)
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)
from prototype_v2.subject_modules.physics.domain.quantities import (
    segment,
    state,
)
from prototype_v2.subject_modules.physics.domain.scenario import resolve_scenario


# ── Shared test data ──────────────────────────────────────────────

_STATEMENT = "Two bodies move with constant acceleration on the same line."

_TWO_BODY_PAYLOAD = json.dumps({
    "scenario_id": "kinematics_1d_const_accel",
    "body_count": 2,
    "phase_events": [
        {"phase_id": "p0", "event": "launch"},
        {"phase_id": "p1", "event": "after_given_time"},
    ],
    "regime_segments": [
        {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
    ],
    "givens": [
        {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
         "value": 0, "unit": "m/s"},
        {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
        {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
        {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 2,
         "value": 10, "unit": "m/s"},
        {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 2, "value": 3, "unit": "m/s^2"},
        {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 2, "value": 10, "unit": "s"},
    ],
    "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 1},
})

_ONE_BODY_PAYLOAD = json.dumps({
    "scenario_id": "kinematics_1d_const_accel",
    "body_count": 1,
    "phase_events": [
        {"phase_id": "p0", "event": "launch"},
        {"phase_id": "p1", "event": "after_given_time"},
    ],
    "regime_segments": [
        {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
    ],
    "givens": [
        {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
         "value": 0, "unit": "m/s"},
        {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
        {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
         "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
    ],
    "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 1},
})


# ── Test 1: ingestion preserves body_count for registered scenario ─

def test_ingestion_preserves_body_count_for_registered_scenario():
    result = ingest_exercise_statement(_STATEMENT, _TWO_BODY_PAYLOAD)
    scenario = result.extraction_snapshot.scenario

    assert scenario.resolved_scenario_id == "kinematics_1d_const_accel"
    assert scenario.body_count == 2


# ── Test 2: ExerciseDefinition is built for multi-body ────────────

def test_exercise_built_for_multi_body():
    result = ingest_exercise_statement(_STATEMENT, _TWO_BODY_PAYLOAD)
    exercise = result.path_preparation.prepared_exercise

    assert exercise is not None
    assert exercise.scenario.body_count == 2
    # Scenario keeps its registered phase structure and rule families
    registered = resolve_scenario("kinematics_1d_const_accel")
    assert exercise.scenario.phase_ids == registered.phase_ids
    assert exercise.scenario.allowed_rule_families == registered.allowed_rule_families


# ── Test 3: generate_teacher_paths fans out rules across bodies ───

def test_teacher_paths_fan_out_rules():
    registered = resolve_scenario("kinematics_1d_const_accel")
    scenario_2body = replace(registered, body_count=2)

    exercise = ExerciseDefinition(
        id="test_2body_fanout",
        title="two-body fanout test",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 0.0,
            segment("ax", "p0", "p1", 1): 5.0,
            segment("dt", "p0", "p1", 1): 10.0,
            state("vx", "p0", 2): 10.0,
            segment("ax", "p0", "p1", 2): 3.0,
            segment("dt", "p0", "p1", 2): 10.0,
        },
        goal=state("vx", "p1", 1),
        scenario_override=scenario_2body,
    )

    result = generate_teacher_paths(exercise)
    assert result.has_paths
    assert result.path_count > 0

    # Verify the produced goal value: vx = 0 + 5*10 = 50
    for path in result.path_tree.paths:
        goal_step = [s for s in path.steps if s.produced == state("vx", "p1", 1)]
        if goal_step:
            assert abs(goal_step[0].produced_value - 50.0) < 1e-9


# ── Test 4a: end-to-end 2-body flow, goal on body 1 ──────────────

def test_multi_body_end_to_end_body1_goal():
    result = generate_teacher_paths_from_statement(_STATEMENT, _TWO_BODY_PAYLOAD)

    assert result.is_usable
    assert result.path_generation_executed
    assert result.teacher_paths.has_paths

    # vx_p1_b1 = 0 + 5*10 = 50
    for path in result.teacher_paths.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced.name == "vx"
                      and s.produced.phase == "p1" and s.produced.body == 1]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 50.0) < 1e-9


# ── Test 4b: end-to-end 2-body flow, goal on body 2 ──────────────

def test_multi_body_end_to_end_body2_goal():
    payload = json.dumps({
        "scenario_id": "kinematics_1d_const_accel",
        "body_count": 2,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
        ],
        "givens": [
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1,
             "value": 0, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 5, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 1, "value": 10, "unit": "s"},
            {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 2,
             "value": 10, "unit": "m/s"},
            {"symbol": "a", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 2, "value": 3, "unit": "m/s^2"},
            {"symbol": "dt", "scope_kind": "segment", "from_phase": "p0",
             "to_phase": "p1", "body": 2, "value": 10, "unit": "s"},
        ],
        "goal": {"symbol": "v", "scope_kind": "state", "phase": "p1", "body": 2},
    })

    result = generate_teacher_paths_from_statement(_STATEMENT, payload)

    assert result.is_usable
    assert result.teacher_paths.has_paths

    # vx_p1_b2 = 10 + 3*10 = 40
    for path in result.teacher_paths.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced.name == "vx"
                      and s.produced.phase == "p1" and s.produced.body == 2]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 40.0) < 1e-9


# ── Test 5: single-body behavior preserved ────────────────────────

def test_single_body_behavior_preserved():
    result = generate_teacher_paths_from_statement(
        "A body starts from rest with acceleration 5 m/s^2 for 10 s.",
        _ONE_BODY_PAYLOAD,
    )

    assert result.is_usable
    assert result.teacher_paths.has_paths

    # vx = 0 + 5*10 = 50 (same physics, one body)
    for path in result.teacher_paths.path_tree.paths:
        goal_steps = [s for s in path.steps if s.produced.name == "vx"
                      and s.produced.phase == "p1" and s.produced.body == 1]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 50.0) < 1e-9


# ── Test 6: to_exercise_context preserves body_count ──────────────

def test_exercise_context_preserves_body_count():
    extraction = parse_statement_extraction_json(_TWO_BODY_PAYLOAD)
    ctx = to_exercise_context(extraction)

    assert ctx.scenario_id == "kinematics_1d_const_accel"
    assert ctx.body_count == 2


def test_exercise_context_single_body_unchanged():
    extraction = parse_statement_extraction_json(_ONE_BODY_PAYLOAD)
    ctx = to_exercise_context(extraction)

    assert ctx.scenario_id == "kinematics_1d_const_accel"
    assert ctx.body_count == 1
