"""Regression tests for segment-local rule activation in dynamic exercises."""

from __future__ import annotations

import json

from prototype_v2.llm_ingestion.application.use_cases.ingest_exercise_statement import (
    ingest_exercise_statement,
)
from prototype_v2.llm_ingestion.engine.regime_rule_registry import (
    resolve_segment_rule_families,
)
from prototype_v2.llm_ingestion.engine.response_parser import StatementRegimeSegment
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)
from prototype_v2.subject_modules.physics.domain.quantities import state
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant
from prototype_v2.subject_modules.physics.domain.skill_rules import all_physics_rules


def _segment_rule_plan() -> dict[str, tuple[str, ...]]:
    segments = (
        StatementRegimeSegment("p0", "p1", ("constant_acceleration",)),
        StatementRegimeSegment("p1", "p2", ("uniform_velocity",)),
    )
    return resolve_segment_rule_families(segments)


def _rule_refs(rule: RuleVariant) -> tuple:
    return rule.needs + (rule.produces,)


def _rule_touches_segment(
    rule: RuleVariant,
    start_phase: str,
    end_phase: str,
) -> bool:
    return any(
        ref.phase == start_phase and ref.end_phase == end_phase
        for ref in _rule_refs(rule)
    )


def _rule_renders(rule: RuleVariant) -> tuple[str, ...]:
    return tuple(ref.render() for ref in _rule_refs(rule))


def test_per_segment_rule_assembly_rejects_wrong_segment_variants():
    rules = all_physics_rules(
        ("p0", "p1", "p2"),
        segment_rule_families=_segment_rule_plan(),
    )

    wrong_uniform = [
        (rule.id, _rule_renders(rule))
        for rule in rules
        if rule.family == "kinematics.uniform_dx"
        and _rule_touches_segment(rule, "p0", "p1")
    ]
    assert wrong_uniform == []

    wrong_const_accel = [
        (rule.id, _rule_renders(rule))
        for rule in rules
        if rule.family in {
            "kinematics.velocity_x",
            "kinematics.displacement_x",
            "kinematics.v_squared_x",
            "kinematics.avg_velocity_x",
        }
        and _rule_touches_segment(rule, "p1", "p2")
    ]
    assert wrong_const_accel == []

    assert any(
        rule.family == "structural.segment_dx_composition"
        and rule.produces.render() == "dx_p0_p2_b1"
        for rule in rules
    )
    assert any(
        rule.family == "structural.state_segment_link_x"
        and rule.produces.render() == "dx_p0_p2_b1"
        for rule in rules
    )


def test_per_segment_rule_assembly_keeps_correct_scoped_variants():
    rules = all_physics_rules(
        ("p0", "p1", "p2"),
        segment_rule_families=_segment_rule_plan(),
    )

    uniform_rules = [
        rule
        for rule in rules
        if rule.family == "kinematics.uniform_dx"
    ]
    assert uniform_rules
    assert all(_rule_touches_segment(rule, "p1", "p2") for rule in uniform_rules)
    assert all(not _rule_touches_segment(rule, "p0", "p1") for rule in uniform_rules)
    assert any("dx_p1_p2_b1" in _rule_renders(rule) for rule in uniform_rules)
    assert any("vx_p1_b1" in _rule_renders(rule) for rule in uniform_rules)

    const_accel_rules = [
        rule
        for rule in rules
        if rule.family in {
            "kinematics.velocity_x",
            "kinematics.displacement_x",
            "kinematics.v_squared_x",
            "kinematics.avg_velocity_x",
        }
    ]
    assert any(_rule_touches_segment(rule, "p0", "p1") for rule in const_accel_rules)
    assert all(not _rule_touches_segment(rule, "p1", "p2") for rule in const_accel_rules)
    assert any("ax_p0_p1_b1" in _rule_renders(rule) for rule in const_accel_rules)
    assert any("vx_p1_b1" in _rule_renders(rule) for rule in const_accel_rules)


def test_dynamic_rule_assembly_keeps_mean_velocity_over_composite_span():
    rules = all_physics_rules(
        ("p0", "p1", "p2"),
        segment_rule_families=_segment_rule_plan(),
    )

    mean_velocity_rules = [
        rule
        for rule in rules
        if rule.family == "kinematics.mean_velocity_x"
        and rule.produces.render() == "vavgx_p0_p2_b1"
    ]
    assert mean_velocity_rules
    assert any(
        tuple(ref.render() for ref in rule.needs) == ("dx_p0_p2_b1", "dt_p0_p2_b1")
        for rule in mean_velocity_rules
    )


def test_dynamic_teacher_paths_do_not_use_uniform_on_acceleration_segment():
    payload = json.dumps(
        {
            "scenario_id": "",
            "body_count": 1,
            "phase_events": [
                {"phase_id": "p0", "event": "launch"},
                {"phase_id": "p1", "event": "after_given_time"},
                {"phase_id": "p2", "event": "after_given_time"},
            ],
            "regime_segments": [
                {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
                {"from_phase": "p1", "to_phase": "p2", "tags": ["uniform_velocity"]},
            ],
            "givens": [
                {
                    "symbol": "v0",
                    "scope_kind": "state",
                    "phase": "p0",
                    "body": 1,
                    "value": 0,
                    "unit": "m/s",
                },
                {
                    "symbol": "a",
                    "scope_kind": "segment",
                    "from_phase": "p0",
                    "to_phase": "p1",
                    "body": 1,
                    "value": 2,
                    "unit": "m/s^2",
                },
                {
                    "symbol": "dt",
                    "scope_kind": "segment",
                    "from_phase": "p0",
                    "to_phase": "p1",
                    "body": 1,
                    "value": 10,
                    "unit": "s",
                },
                {
                    "symbol": "dt",
                    "scope_kind": "segment",
                    "from_phase": "p1",
                    "to_phase": "p2",
                    "body": 1,
                    "value": 5,
                    "unit": "s",
                },
            ],
            "goal": {
                "symbol": "dx",
                "scope_kind": "segment",
                "from_phase": "p0",
                "to_phase": "p2",
                "body": 1,
            },
        }
    )

    result = ingest_exercise_statement(
        "Accelerate at 2 m/s^2 for 10 s, then move uniformly for 5 s. Find total dx.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.segment_rule_families == _segment_rule_plan()

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True

    for path in teacher_paths.path_tree.paths:
        for step in path.steps:
            if step.family == "kinematics.uniform_dx":
                assert step.produced.render() != "dx_p0_p1_b1"
                assert not (
                    step.produced.phase == "p0"
                    and step.produced.end_phase == "p1"
                )


def test_dynamic_teacher_paths_preserve_backward_cross_segment_reasoning():
    payload = json.dumps(
        {
            "scenario_id": "",
            "body_count": 1,
            "phase_events": [
                {"phase_id": "p0", "event": "launch"},
                {"phase_id": "p1", "event": "after_given_time"},
                {"phase_id": "p2", "event": "after_given_time"},
            ],
            "regime_segments": [
                {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
                {"from_phase": "p1", "to_phase": "p2", "tags": ["uniform_velocity"]},
            ],
            "givens": [
                {
                    "symbol": "v0",
                    "scope_kind": "state",
                    "phase": "p0",
                    "body": 1,
                    "value": 0,
                    "unit": "m/s",
                },
                {
                    "symbol": "dt",
                    "scope_kind": "segment",
                    "from_phase": "p0",
                    "to_phase": "p1",
                    "body": 1,
                    "value": 10,
                    "unit": "s",
                },
                {
                    "symbol": "dx",
                    "scope_kind": "segment",
                    "from_phase": "p1",
                    "to_phase": "p2",
                    "body": 1,
                    "value": 25,
                    "unit": "m",
                },
                {
                    "symbol": "dt",
                    "scope_kind": "segment",
                    "from_phase": "p1",
                    "to_phase": "p2",
                    "body": 1,
                    "value": 5,
                    "unit": "s",
                },
            ],
            "goal": {
                "symbol": "ax",
                "scope_kind": "segment",
                "from_phase": "p0",
                "to_phase": "p1",
                "body": 1,
            },
        }
    )

    result = ingest_exercise_statement(
        "Use the later uniform segment to recover the earlier acceleration.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True

    matching_paths = [
        path
        for path in teacher_paths.path_tree.paths
        if any(
            step.family == "kinematics.uniform_dx"
            and step.produced.render() == "vx_p1_b1"
            for step in path.steps
        )
        and any(
            step.family == "kinematics.velocity_x"
            and step.produced.render() == "ax_p0_p1_b1"
            for step in path.steps
        )
    ]
    assert matching_paths


def test_dynamic_teacher_paths_find_mean_velocity_over_whole_motion():
    payload = json.dumps(
        {
            "scenario_id": "",
            "body_count": 1,
            "phase_events": [
                {"phase_id": "p0", "event": "launch"},
                {"phase_id": "p1", "event": "after_given_time"},
                {"phase_id": "p2", "event": "after_given_time"},
            ],
            "regime_segments": [
                {"from_phase": "p0", "to_phase": "p1", "tags": ["constant_acceleration"]},
                {"from_phase": "p1", "to_phase": "p2", "tags": ["uniform_velocity"]},
            ],
            "givens": [
                {
                    "symbol": "v0",
                    "scope_kind": "state",
                    "phase": "p0",
                    "body": 1,
                    "value": 0,
                    "unit": "m/s",
                },
                {
                    "symbol": "a",
                    "scope_kind": "segment",
                    "from_phase": "p0",
                    "to_phase": "p1",
                    "body": 1,
                    "value": 2,
                    "unit": "m/s^2",
                },
                {
                    "symbol": "dt",
                    "scope_kind": "segment",
                    "from_phase": "p0",
                    "to_phase": "p1",
                    "body": 1,
                    "value": 10,
                    "unit": "s",
                },
                {
                    "symbol": "dt",
                    "scope_kind": "segment",
                    "from_phase": "p1",
                    "to_phase": "p2",
                    "body": 1,
                    "value": 10,
                    "unit": "s",
                },
            ],
            "goal": {
                "symbol": "v_avg",
                "scope_kind": "segment",
                "from_phase": "p0",
                "to_phase": "p2",
                "body": 1,
            },
        }
    )

    result = ingest_exercise_statement(
        "A body starts from rest, accelerates at 2 m/s^2 for 10 s, then moves uniformly for another 10 s. Find the mean velocity over the whole motion.",
        payload,
    )

    assert not any(issue.code == "unresolved_goal_symbol" for issue in result.issues)
    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None
    assert exercise.goal.render() == "vavgx_p0_p2_b1"

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True

    matching_paths = [
        path
        for path in teacher_paths.path_tree.paths
        if any(
            step.family == "kinematics.mean_velocity_x"
            and step.produced.render() == "vavgx_p0_p2_b1"
            for step in path.steps
        )
    ]
    assert matching_paths


def test_dynamic_teacher_paths_constant_accel_shared_finds_v0():
    """End-to-end: LLM payload with constant_acceleration_shared → solver finds v0."""
    payload = json.dumps({
        "scenario_id": "",
        "body_count": 1,
        "phase_events": [
            {"phase_id": "p0", "event": "launch"},
            {"phase_id": "p1", "event": "after_given_time"},
            {"phase_id": "p2", "event": "after_given_time"},
        ],
        "regime_segments": [
            {"from_phase": "p0", "to_phase": "p1",
             "tags": ["constant_acceleration", "constant_acceleration_shared"]},
            {"from_phase": "p1", "to_phase": "p2",
             "tags": ["constant_acceleration", "constant_acceleration_shared"]},
        ],
        "givens": [
            {"symbol": "dt", "scope_kind": "segment",
             "from_phase": "p0", "to_phase": "p1", "body": 1, "value": 5, "unit": "s"},
            {"symbol": "v", "scope_kind": "state",
             "phase": "p1", "body": 1, "value": 15, "unit": "m/s"},
            {"symbol": "dt", "scope_kind": "segment",
             "from_phase": "p1", "to_phase": "p2", "body": 1, "value": 5, "unit": "s"},
            {"symbol": "v", "scope_kind": "state",
             "phase": "p2", "body": 1, "value": 25, "unit": "m/s"},
        ],
        "goal": {"symbol": "v0", "scope_kind": "state", "phase": "p0", "body": 1},
    })

    result = ingest_exercise_statement(
        "A body moves with constant acceleration. At t=5s v=15m/s, after another 5s v=25m/s. Find v0.",
        payload,
    )

    assert result.path_preparation.has_prepared_exercise is True
    exercise = result.path_preparation.prepared_exercise
    assert exercise is not None

    teacher_paths = generate_teacher_paths(exercise)
    assert teacher_paths.has_paths is True

    for path in teacher_paths.path_tree.paths:
        for step in path.steps:
            if step.produced == state("vx", "p0", 1):
                assert abs(step.produced_value - 5.0) < 1e-9
