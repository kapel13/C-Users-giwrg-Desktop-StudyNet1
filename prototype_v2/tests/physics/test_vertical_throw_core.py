"""Focused coverage for the vertical-throw-to-top migration slice."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_vertical_throw import (
    vertical_throw_energy_find_y_peak,
    vertical_throw_to_top_find_dt,
    vertical_throw_to_top_find_dy,
    vertical_throw_to_top_find_y_peak,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    vertical_throw_to_top_rules,
)


def test_vertical_throw_to_top_find_dt_uses_top_constraint_and_velocity_update():
    tree = discover_paths(
        vertical_throw_to_top_find_dt,
        vertical_throw_to_top_rules(),
    )

    assert (
        "vert_constraint_ay_free_flight_p0_p1"
        " -> vert_constraint_top_vy_zero_p1"
        " -> proj_vel_update_y_solve_dt_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_vertical_throw_to_top_find_dy_uses_generic_vertical_core_laws():
    tree = discover_paths(
        vertical_throw_to_top_find_dy,
        vertical_throw_to_top_rules(),
    )

    assert (
        "vert_constraint_ay_free_flight_p0_p1"
        " -> vert_constraint_top_vy_zero_p1"
        " -> proj_vel_update_y_solve_dt_p0_p1"
        " -> proj_disp_update_y_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_vertical_throw_to_top_find_y_peak_links_state_and_segment_layers():
    tree = discover_paths(
        vertical_throw_to_top_find_y_peak,
        vertical_throw_to_top_rules(),
    )

    assert (
        "vert_constraint_ay_free_flight_p0_p1"
        " -> vert_constraint_top_vy_zero_p1"
        " -> proj_vel_update_y_solve_dt_p0_p1"
        " -> proj_disp_update_y_p0_p1"
        " -> y_link_solve_end_p0_p1"
    ) in {path.signature for path in tree.paths}


def test_vertical_throw_to_top_energy_path_uses_full_energy_and_top_speed_constraint():
    tree = discover_paths(
        vertical_throw_energy_find_y_peak,
        vertical_throw_to_top_rules(),
    )

    assert "vert_constraint_top_vm_zero_p1 -> energy_gravity_solve_y_p0_p1" in {
        path.signature for path in tree.paths
    }
