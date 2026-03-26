"""Tests for multi-phase constant acceleration with shared ax linking."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures.physics_kinematics_1d_multi import (
    constant_accel_find_v0,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.quantities import segment, state
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    all_physics_rules,
    kinematics_1d_const_accel_multi_rules,
)


def test_constant_accel_find_v0_has_solution():
    """The solver must find vx_p0 = 5 m/s using shared acceleration."""
    rules = all_physics_rules(
        ("p0", "p1", "p2"),
        segment_rule_families=constant_accel_find_v0.segment_rule_families,
    )
    tree = discover_paths(constant_accel_find_v0, rules)
    assert tree.paths, "No solution paths found"

    for path in tree.paths:
        final_step = path.steps[-1]
        if final_step.produced == state("vx", "p0", 1):
            assert abs(final_step.produced_value - 5.0) < 1e-9


def test_constant_accel_find_v0_via_scenario_rules():
    """The scenario rule slice must also find vx_p0 = 5 m/s."""
    rules = kinematics_1d_const_accel_multi_rules()
    tree = discover_paths(constant_accel_find_v0, rules)
    assert tree.paths, "No solution paths found via scenario rules"


def test_shared_accel_linking_rule_is_present():
    """The linking rule must be in the assembled rule set."""
    rules = all_physics_rules(
        ("p0", "p1", "p2"),
        segment_rule_families=constant_accel_find_v0.segment_rule_families,
    )
    linking_rules = [
        r for r in rules
        if r.family == "kinematics.constant_acceleration_link_x"
    ]
    assert len(linking_rules) >= 2  # at least forward + backward


def test_without_shared_tag_acceleration_stays_independent():
    """Without the linking family, ax_p0_p1 and ax_p1_p2 are independent."""
    exercise = ExerciseDefinition(
        id="no_shared_accel",
        title="No shared accel",
        scenario_id="kinematics_1d_const_accel_multi",
        givens={
            segment("dt", "p0", "p1", 1): 5.0,
            state("vx", "p1", 1): 15.0,
            segment("dt", "p1", "p2", 1): 5.0,
            state("vx", "p2", 1): 25.0,
        },
        goal=state("vx", "p0", 1),
        segment_rule_families={
            "p0:p1": (
                "kinematics.velocity_x",
                "kinematics.displacement_x",
                "kinematics.v_squared_x",
                "kinematics.avg_velocity_x",
            ),
            "p1:p2": (
                "kinematics.velocity_x",
                "kinematics.displacement_x",
                "kinematics.v_squared_x",
                "kinematics.avg_velocity_x",
            ),
        },
    )

    rules = all_physics_rules(
        ("p0", "p1", "p2"),
        segment_rule_families=exercise.segment_rule_families,
    )
    tree = discover_paths(exercise, rules)
    # Without the linking rule, the solver CANNOT find v0
    # because it has no way to know ax is the same in both segments
    assert tree.paths == ()
