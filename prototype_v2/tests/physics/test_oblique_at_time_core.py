"""Focused coverage for the first oblique-at-time slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_oblique_at_time import (
    oblique_at_time_find_dx,
    oblique_at_time_find_dy,
    oblique_at_time_find_vmag,
    oblique_at_time_find_vy,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import oblique_at_time_rules


def test_oblique_at_time_find_dx_uses_decomposition_and_x_motion():
    tree = discover_paths(oblique_at_time_find_dx, oblique_at_time_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_x_p0" in signature
        and "oblique_time_constraint_ax_zero_p0_p1" in signature
        and (
            "kin_disp_x_solve_dx_p0_p1" in signature
            or "proj_disp_update_x_p0_p1" in signature
        )
        for signature in signatures
    )


def test_oblique_at_time_find_dy_uses_vertical_displacement_core():
    tree = discover_paths(oblique_at_time_find_dy, oblique_at_time_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "oblique_time_constraint_ay_free_flight_p0_p1" in signature
        and "proj_disp_update_y_p0_p1" in signature
        for signature in signatures
    )


def test_oblique_at_time_find_vy_uses_vertical_velocity_core():
    tree = discover_paths(oblique_at_time_find_vy, oblique_at_time_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "oblique_time_constraint_ay_free_flight_p0_p1" in signature
        and "proj_vel_update_y_p0_p1" in signature
        for signature in signatures
    )


def test_oblique_at_time_find_vmag_composes_x_and_y_components_at_same_phase():
    tree = discover_paths(oblique_at_time_find_vmag, oblique_at_time_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_x_p0" in signature
        and "proj_decomp_y_p0" in signature
        and (
            "proj_vel_update_x_p0_p1" in signature
            or "kin_vel_x_solve_vx_p1_p0_p1" in signature
        )
        and "proj_vel_update_y_p0_p1" in signature
        and "proj_vmag_comp_p1" in signature
        for signature in signatures
    )
