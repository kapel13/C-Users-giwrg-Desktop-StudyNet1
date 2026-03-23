"""Focused coverage for the first oblique lower-landing slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_oblique_lower_landing import (
    oblique_lower_landing_find_dt,
    oblique_lower_landing_find_vmag,
    oblique_lower_landing_find_vy,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    oblique_lower_landing_rules,
)


def test_oblique_lower_landing_find_dt_uses_ground_height_and_vertical_displacement():
    tree = discover_paths(oblique_lower_landing_find_dt, oblique_lower_landing_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "lower_constraint_ay_free_flight_p0_p1" in signature
        and "lower_constraint_y_ground_p1" in signature
        and "y_link_solve_d_p0_p1" in signature
        and "proj_disp_update_y_solve_dt_p0_p1" in signature
        for signature in signatures
    )
    # In the current teacher model, lower-landing impact time is also completed
    # through the ground-height -> dy link -> displacement-time chain. A
    # velocity-only dt completion path is not part of the rule model today.
    assert all("lower_constraint_y_ground_p1" in signature for signature in signatures)
    assert all("y_link_solve_d_p0_p1" in signature for signature in signatures)
    assert all("proj_disp_update_y_solve_dt_p0_p1" in signature for signature in signatures)
    assert all("proj_vel_update_y_solve_dt_p0_p1" not in signature for signature in signatures)
    assert all("proj_constraint_same_level_dy_p0_p2" not in signature for signature in signatures)


def test_oblique_lower_landing_find_vy_composes_time_then_vertical_velocity():
    tree = discover_paths(oblique_lower_landing_find_vy, oblique_lower_landing_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "lower_constraint_ay_free_flight_p0_p1" in signature
        and "lower_constraint_y_ground_p1" in signature
        and "y_link_solve_d_p0_p1" in signature
        and "proj_disp_update_y_solve_dt_p0_p1" in signature
        and "proj_vel_update_y_p0_p1" in signature
        for signature in signatures
    )


def test_oblique_lower_landing_find_vmag_composes_x_and_y_impact_components():
    tree = discover_paths(oblique_lower_landing_find_vmag, oblique_lower_landing_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_x_p0" in signature
        and "proj_decomp_y_p0" in signature
        and "lower_constraint_ax_zero_p0_p1" in signature
        and "lower_constraint_ay_free_flight_p0_p1" in signature
        and "proj_disp_update_y_solve_dt_p0_p1" in signature
        and "proj_vel_update_x_p0_p1" in signature
        and "proj_vel_update_y_p0_p1" in signature
        and "proj_vmag_comp_p1" in signature
        for signature in signatures
    )
