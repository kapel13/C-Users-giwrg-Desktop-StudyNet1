"""Path discovery tests for the free-fall scenario."""

from __future__ import annotations

import math

from prototype_v2.exercise.fixtures.physics_free_fall import (
    free_fall_find_dt,
    free_fall_find_vm_impact_via_energy,
    free_fall_find_vy_impact,
    free_fall_find_y0_from_dt,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import free_fall_rules


def test_free_fall_find_dt_from_height():
    tree = discover_paths(free_fall_find_dt, free_fall_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 3.0, rel_tol=1e-9)
        for path in tree.paths
    )
    # Must go through ground constraint and displacement
    assert any(
        "ffall_constraint_y_ground_p1" in path.signature
        and "proj_disp_update_y_solve_dt_p0_p1" in path.signature
        for path in tree.paths
    )


def test_free_fall_find_vy_impact_is_longer_chain_than_dt():
    tree = discover_paths(free_fall_find_vy_impact, free_fall_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, -30.0, rel_tol=1e-9)
        for path in tree.paths
    )
    # Must solve dt first, then apply velocity update
    assert any(
        "proj_disp_update_y_solve_dt_p0_p1" in path.signature
        and "proj_vel_update_y_p0_p1" in path.signature
        for path in tree.paths
    )


def test_free_fall_find_y0_reverses_displacement_chain():
    tree = discover_paths(free_fall_find_y0_from_dt, free_fall_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 80.0, rel_tol=1e-9)
        for path in tree.paths
    )
    # Ground constraint + displacement + y-link back to start
    assert any(
        "ffall_constraint_y_ground_p1" in path.signature
        and "y_link_solve_start_p0_p1" in path.signature
        for path in tree.paths
    )


def test_free_fall_find_vm_via_energy_conservation():
    tree = discover_paths(free_fall_find_vm_impact_via_energy, free_fall_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 20.0, rel_tol=1e-9)
        for path in tree.paths
    )
    assert any(
        "energy_gravity_solve_vm_p0_p1" in path.signature
        for path in tree.paths
    )
