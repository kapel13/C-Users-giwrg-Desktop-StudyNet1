"""Focused coverage for the first horizontal-launch slice."""

from __future__ import annotations

import math

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures.physics_horizontal_launch import (
    horizontal_launch_find_dt,
    horizontal_launch_find_dt_from_vm,
    horizontal_launch_find_dx,
    horizontal_launch_find_theta,
    horizontal_launch_find_x,
    horizontal_launch_find_vx,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    horizontal_launch_rules,
)


def test_horizontal_launch_find_dt_uses_vertical_displacement_and_ground_constraint():
    tree = discover_paths(horizontal_launch_find_dt, horizontal_launch_rules())
    signatures = {path.signature for path in tree.paths}

    assert (
        "hlaunch_constraint_ax_zero_p0_p1 -> hlaunch_constraint_ay_free_flight_p0_p1"
        " -> hlaunch_constraint_vy0_zero_p0 -> hlaunch_constraint_y_ground_p1"
        " -> y_link_solve_d_p0_p1"
        " -> proj_disp_update_y_solve_dt_p0_p1"
    ) in signatures
    # In the current teacher model, flight time from a horizontal launch is
    # completed only through the ground-height -> dy link -> displacement-time
    # chain. There is intentionally no complete velocity-only dt path here.
    assert all("hlaunch_constraint_y_ground_p1" in signature for signature in signatures)
    assert all("y_link_solve_d_p0_p1" in signature for signature in signatures)
    assert all("proj_disp_update_y_solve_dt_p0_p1" in signature for signature in signatures)
    assert all("proj_vel_update_y_solve_dt_p0_p1" not in signature for signature in signatures)


def test_horizontal_launch_find_dx_composes_vertical_time_and_horizontal_x_motion():
    tree = discover_paths(horizontal_launch_find_dx, horizontal_launch_rules())

    assert (
        "hlaunch_constraint_ax_zero_p0_p1 -> hlaunch_constraint_ay_free_flight_p0_p1"
        " -> hlaunch_constraint_vy0_zero_p0 -> hlaunch_constraint_y_ground_p1"
        " -> y_link_solve_d_p0_p1 -> proj_disp_update_y_solve_dt_p0_p1"
        " -> kin_disp_x_solve_dx_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_horizontal_launch_find_vx_can_reverse_x_motion_after_solving_vertical_time():
    tree = discover_paths(horizontal_launch_find_vx, horizontal_launch_rules())

    assert (
        "hlaunch_constraint_ax_zero_p0_p1 -> hlaunch_constraint_ay_free_flight_p0_p1"
        " -> hlaunch_constraint_vy0_zero_p0 -> hlaunch_constraint_y_ground_p1"
        " -> y_link_solve_d_p0_p1 -> proj_disp_update_y_solve_dt_p0_p1"
        " -> kin_disp_x_solve_vx_p0_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_horizontal_launch_preserves_alternative_valid_orderings_in_teacher_paths():
    tree = discover_paths(horizontal_launch_find_dt, horizontal_launch_rules())

    assert any(
        path.signature.startswith("hlaunch_constraint_vy0_zero_p0")
        for path in tree.paths
    )


def test_horizontal_launch_can_solve_vertical_velocity_when_time_is_given():
    exercise = ExerciseDefinition(
        id="horizontal_launch_find_vy_review",
        title="Horizontal launch: find vy when time is given",
        scenario_id="horizontal_launch",
        givens={
            gravity(): 10.0,
            segment("dt", "p0", "p1", 1): 2.0,
        },
        goal=state("vy", "p1", 1),
        expected_value=-20.0,
    )

    tree = discover_paths(exercise, horizontal_launch_rules())

    assert (
        "hlaunch_constraint_ay_free_flight_p0_p1"
        " -> hlaunch_constraint_vy0_zero_p0"
        " -> proj_vel_update_y_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_horizontal_launch_can_solve_final_speed_magnitude_when_time_is_given():
    exercise = ExerciseDefinition(
        id="horizontal_launch_find_vm_review",
        title="Horizontal launch: find impact speed magnitude when time is given",
        scenario_id="horizontal_launch",
        givens={
            state("vx", "p0", 1): 12.0,
            state("vy", "p0", 1): 0.0,
            segment("dt", "p0", "p1", 1): 7.0,
            gravity(): 10.0,
        },
        goal=state("vm", "p1", 1),
    )

    tree = discover_paths(exercise, horizontal_launch_rules())

    assert (
        "hlaunch_constraint_ax_zero_p0_p1"
        " -> hlaunch_constraint_ay_free_flight_p0_p1"
        " -> kin_vel_x_solve_vx_p1_p0_p1"
        " -> proj_vel_update_y_p0_p1"
        " -> proj_vmag_comp_p1"
    ) in {path.signature for path in tree.paths}


def test_horizontal_launch_can_reconstruct_impact_angle_from_velocity_components():
    tree = discover_paths(horizontal_launch_find_theta, horizontal_launch_rules())

    matching_paths = [
        path for path in tree.paths if path.steps and path.steps[-1].variant_id == "proj_angle_from_components_p1"
    ]

    assert matching_paths
    assert any(
        "proj_angle_from_components_p1" in path.signature
        and "proj_vel_update_y_p0_p1" in path.signature
        and (
            "hlaunch_constraint_vx_constant_fwd_p0_p1" in path.signature
            or "kin_vel_x_solve_vx_p1_p0_p1" in path.signature
        )
        for path in matching_paths
    )
    assert any(
        math.isclose(path.steps[-1].produced_value, horizontal_launch_find_theta.expected_value, rel_tol=1e-9)
        for path in matching_paths
    )


def test_horizontal_launch_can_link_dx_into_absolute_x_when_x0_is_given():
    tree = discover_paths(horizontal_launch_find_x, horizontal_launch_rules())

    matching_paths = [
        path for path in tree.paths if path.steps and path.steps[-1].variant_id == "x_link_solve_end_p0_p1"
    ]

    assert matching_paths
    assert any(
        "kin_disp_x_solve_dx_p0_p1" in path.signature
        and "x_link_solve_end_p0_p1" in path.signature
        for path in matching_paths
    )
    assert any(
        math.isclose(path.steps[-1].produced_value, horizontal_launch_find_x.expected_value, rel_tol=1e-9)
        for path in matching_paths
    )


def test_horizontal_launch_can_solve_theta_from_vm_via_inverse_magnitude():
    """Theta at impact is reachable when vm@impact is given instead of y0."""

    exercise = ExerciseDefinition(
        id="horizontal_launch_theta_from_vm",
        title="Horizontal launch: find theta from vm at impact",
        scenario_id="horizontal_launch",
        givens={
            state("vx", "p0", 1): 15.0,
            state("vm", "p1", 1): 25.0,
            gravity(): 10.0,
        },
        goal=state("th", "p1", 1),
        expected_value=math.degrees(math.atan2(20.0, 15.0)),
    )

    tree = discover_paths(exercise, horizontal_launch_rules())

    matching_paths = [
        path for path in tree.paths
        if path.steps and path.steps[-1].variant_id == "proj_angle_from_components_p1"
    ]

    assert matching_paths
    assert any(
        "proj_inv_mag_vy_p1" in path.signature
        and "proj_angle_from_components_p1" in path.signature
        for path in matching_paths
    )
    assert any(
        math.isclose(path.steps[-1].produced_value, exercise.expected_value, rel_tol=1e-9)
        for path in matching_paths
    )


def test_horizontal_launch_can_solve_dt_when_vm_at_impact_is_given():
    """dt is still reachable via the displacement path when vm@impact is also given."""

    tree = discover_paths(horizontal_launch_find_dt_from_vm, horizontal_launch_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 2.0, rel_tol=1e-9)
        for path in tree.paths
    )


def test_horizontal_launch_after_given_time_can_solve_dt_from_vm_with_descending_vy():
    exercise = ExerciseDefinition(
        id="horizontal_launch_after_time_dt_from_vm",
        title="Horizontal launch: find dt at an after-given-time checkpoint from vm",
        scenario_id="horizontal_launch",
        givens={
            state("vx", "p0", 1): 30.0,
            state("y", "p0", 1): 125.0,
            gravity(): 10.0,
            state("vm", "p1", 1): 45.0,
        },
        goal=segment("dt", "p0", "p1", 1),
        allowed_rule_families=(
            "kinematics.avg_velocity_x",
            "kinematics.displacement_x",
            "kinematics.mean_velocity_x",
            "kinematics.velocity_x",
            "projectile.angle_from_components",
            "projectile.constraint_horizontal_free_flight",
            "projectile.constraint_horizontal_launch",
            "projectile.constraint_vertical_free_flight",
            "projectile.displacement_update_y",
            "projectile.inverse_magnitude_vx",
            "projectile.inverse_magnitude_vy",
            "projectile.inverse_magnitude_vy_downward",
            "projectile.magnitude_composition",
            "projectile.velocity_update_y",
            "structural.state_segment_link_x",
            "structural.state_segment_link_y",
        ),
    )

    tree = discover_paths(exercise, horizontal_launch_rules())

    assert any(
        "proj_inv_mag_vy_down_p1" in path.signature
        and "proj_vel_update_y_solve_dt_p0_p1" in path.signature
        and math.isclose(path.steps[-1].produced_value, 3.3541019662496843, rel_tol=1e-9)
        for path in tree.paths
    )
