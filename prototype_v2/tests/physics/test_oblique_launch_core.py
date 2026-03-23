"""Focused coverage for the first oblique-launch slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_oblique_launch import (
    oblique_launch_find_dx_at_time,
    oblique_launch_find_dx_at_top,
    oblique_launch_find_dy_at_time,
    oblique_launch_find_peak_y,
    oblique_launch_find_time_to_top,
    oblique_launch_find_vy_at_time,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import oblique_launch_rules


def test_oblique_launch_find_dx_at_time_uses_decomposition_and_x_motion():
    tree = discover_paths(oblique_launch_find_dx_at_time, oblique_launch_rules())

    signatures = {path.signature for path in tree.paths}
    assert "proj_decomp_x_p0 -> oblique_constraint_ax_zero_p0_p2 -> proj_disp_update_x_p0_p2" in signatures


def test_oblique_launch_find_peak_y_uses_top_constraint_and_vertical_motion():
    tree = discover_paths(oblique_launch_find_peak_y, oblique_launch_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "oblique_constraint_ay_free_flight_p0_p1" in signature
        and "oblique_constraint_top_vy_zero_p1" in signature
        and "proj_vel_update_y_solve_dt_p0_p1" in signature
        and "proj_disp_update_y_p0_p1" in signature
        and "y_link_solve_end_p0_p1" in signature
        for signature in signatures
    )
    assert all("oblique_constraint_top_vm_zero_p1" not in signature for signature in signatures)


def test_oblique_launch_find_time_to_top_uses_top_constraint_and_vertical_update():
    tree = discover_paths(oblique_launch_find_time_to_top, oblique_launch_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "oblique_constraint_ay_free_flight_p0_p1" in signature
        and "oblique_constraint_top_vy_zero_p1" in signature
        and "proj_vel_update_y_solve_dt_p0_p1" in signature
        for signature in signatures
    )


def test_oblique_launch_find_dx_at_top_composes_top_time_with_x_motion():
    tree = discover_paths(oblique_launch_find_dx_at_top, oblique_launch_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_x_p0" in signature
        and "proj_decomp_y_p0" in signature
        and "proj_vel_update_y_solve_dt_p0_p1" in signature
        and "kin_disp_x_solve_dx_p0_p1" in signature
        for signature in signatures
    )


def test_oblique_launch_find_dy_at_time_uses_vertical_displacement_core():
    tree = discover_paths(oblique_launch_find_dy_at_time, oblique_launch_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "oblique_constraint_ay_free_flight_p0_p2" in signature
        and "proj_disp_update_y_p0_p2" in signature
        for signature in signatures
    )


def test_oblique_launch_find_vy_at_time_uses_vertical_velocity_core():
    tree = discover_paths(oblique_launch_find_vy_at_time, oblique_launch_rules())

    signatures = {path.signature for path in tree.paths}
    assert any(
        "proj_decomp_y_p0" in signature
        and "oblique_constraint_ay_free_flight_p0_p2" in signature
        and "proj_vel_update_y_p0_p2" in signature
        for signature in signatures
    )


def test_oblique_launch_does_not_treat_top_speed_as_zero():
    tree = discover_paths(oblique_launch_find_time_to_top, oblique_launch_rules())

    assert all("oblique_constraint_top_vm_zero_p1" not in path.signature for path in tree.paths)
