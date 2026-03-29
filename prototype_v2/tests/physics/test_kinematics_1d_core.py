"""Focused coverage for the first 1D constant-acceleration slice."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_acceleration_from_velocity_change,
    find_dx_via_average_velocity,
    find_dx_via_v_squared,
    simple_velocity_find_vx,
    stopping_time_find_dt,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.quantities import (
    body_constant,
    segment,
    state,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    kinematics_1d_const_accel_rules,
)


def test_kinematics_1d_simple_velocity_has_direct_velocity_path():
    tree = discover_paths(simple_velocity_find_vx, kinematics_1d_const_accel_rules())

    assert "kin_vel_x_solve_vx_p1_p0_p1" in {path.signature for path in tree.paths}


def test_kinematics_1d_stopping_time_has_direct_velocity_time_path():
    tree = discover_paths(stopping_time_find_dt, kinematics_1d_const_accel_rules())

    assert "kin_vel_x_solve_dt_p0_p1" in {path.signature for path in tree.paths}


def test_kinematics_1d_find_acceleration_has_direct_velocity_path():
    tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )

    assert "kin_vel_x_solve_ax_p0_p1" in {path.signature for path in tree.paths}


def test_kinematics_1d_dx_can_flow_through_average_velocity():
    tree = discover_paths(find_dx_via_average_velocity, kinematics_1d_const_accel_rules())

    assert "kin_avg_x_solve_dx_p0_p1" in {path.signature for path in tree.paths}


def test_kinematics_1d_dx_can_flow_through_v_squared_without_sign_shortcut():
    tree = discover_paths(find_dx_via_v_squared, kinematics_1d_const_accel_rules())

    assert "kin_vsq_x_solve_dx_p0_p1" in {path.signature for path in tree.paths}
    assert all("solve_vx" not in path.signature for path in tree.paths)


def test_kinematics_1d_invalid_rule_branch_is_skipped_without_crashing_discovery():
    exercise = ExerciseDefinition(
        id="kin_review_skip_invalid_branch",
        title="skip invalid branch",
        scenario_id="kinematics_1d_const_accel",
        givens={
            state("vx", "p0", 1): 0.0,
            state("vx", "p1", 1): 0.0,
            segment("dx", "p0", "p1", 1): 10.0,
        },
        goal=segment("dt", "p0", "p1", 1),
    )

    tree = discover_paths(exercise, kinematics_1d_const_accel_rules())

    assert tree.paths == ()


def test_kinematics_1d_no_friction_bridge_can_derive_ax_from_fx_and_mass():
    exercise = ExerciseDefinition(
        id="kin_no_friction_find_ax",
        title="find acceleration from applied force",
        scenario_id="kinematics_1d_const_accel",
        givens={
            body_constant("m", 1): 2.0,
            segment("fx", "p0", "p1", 1): 10.0,
        },
        goal=segment("ax", "p0", "p1", 1),
    )

    tree = discover_paths(exercise, kinematics_1d_const_accel_rules())

    signatures = {path.signature for path in tree.paths}
    assert "kin1d_constraint_fnx_eq_fx_p0_p1 -> newton_x_solve_a_p0_p1" in signatures

    for path in tree.paths:
        goal_steps = [step for step in path.steps if step.produced == segment("ax", "p0", "p1", 1)]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 5.0) < 1e-9


def test_kinematics_1d_collinear_force_sum_can_derive_ax_from_signed_terms():
    exercise = ExerciseDefinition(
        id="kin_collinear_force_sum_find_ax",
        title="find acceleration from signed collinear forces",
        scenario_id="kinematics_1d_const_accel",
        givens={
            body_constant("m", 1): 5.0,
            segment("f1", "p0", "p1", 1): 18.0,
            segment("f2", "p0", "p1", 1): -8.0,
        },
        goal=segment("ax", "p0", "p1", 1),
    )

    tree = discover_paths(exercise, kinematics_1d_const_accel_rules())

    assert tree.paths
    assert any("collinear_force_sum_fx_from_f1_f2" in path.signature for path in tree.paths)
    assert any("newton_x_solve_a_p0_p1" in path.signature for path in tree.paths)

    for path in tree.paths:
        goal_steps = [step for step in path.steps if step.produced == segment("ax", "p0", "p1", 1)]
        if goal_steps:
            assert abs(goal_steps[0].produced_value - 2.0) < 1e-9
