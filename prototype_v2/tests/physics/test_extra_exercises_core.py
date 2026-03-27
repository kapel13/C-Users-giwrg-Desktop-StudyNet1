"""Path discovery tests for harder exercises across all scenarios."""

from __future__ import annotations

import math

from prototype_v2.exercise.fixtures.physics_horizontal_launch import (
    horizontal_launch_find_vm_impact,
    horizontal_launch_find_vy_impact,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_vf_from_dx_and_dt,
    find_x1_from_initial_conditions,
)
from prototype_v2.exercise.fixtures.physics_oblique_lower_landing import (
    oblique_lower_landing_find_dx,
)
from prototype_v2.exercise.fixtures.physics_projectile import (
    projectile_find_peak_speed_via_energy,
    projectile_find_range,
)
from prototype_v2.exercise.fixtures.physics_rough_surface import (
    rough_surface_find_friction_force,
)
from prototype_v2.exercise.fixtures.physics_vertical_throw import (
    vertical_throw_find_vy0_from_dt,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    horizontal_launch_rules,
    horizontal_rough_surface_rules,
    kinematics_1d_const_accel_rules,
    oblique_lower_landing_rules,
    projectile_same_level_rules,
    vertical_throw_to_top_rules,
)


# ══════════════════════════════════════════════════════════════════
# 1D Constant Acceleration — harder exercises
# ══════════════════════════════════════════════════════════════════


def test_kin_1d_find_x1_needs_displacement_then_link():
    """x1 = x0 + dx requires solving dx first via displacement law."""
    tree = discover_paths(find_x1_from_initial_conditions, kinematics_1d_const_accel_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 61.0, rel_tol=1e-9)
        for path in tree.paths
    )
    assert any(
        "x_link_solve_end_p0_p1" in path.signature
        for path in tree.paths
    )


def test_kin_1d_find_vf_from_dx_and_dt_via_average_velocity():
    """vf requires deriving it from dx = (v0+vf)/2 * dt."""
    tree = discover_paths(find_vf_from_dx_and_dt, kinematics_1d_const_accel_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 10.0, rel_tol=1e-9)
        for path in tree.paths
    )


# ══════════════════════════════════════════════════════════════════
# Vertical Throw — harder exercises
# ══════════════════════════════════════════════════════════════════


def test_vertical_throw_find_vy0_from_time_to_peak():
    """Initial vy must be recovered from vy_peak=0 constraint + dt."""
    tree = discover_paths(vertical_throw_find_vy0_from_dt, vertical_throw_to_top_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 20.0, rel_tol=1e-9)
        for path in tree.paths
    )
    assert any(
        "proj_vel_update_y_solve_vy_start_p0_p1" in path.signature
        for path in tree.paths
    )


# ══════════════════════════════════════════════════════════════════
# Projectile Same Level — harder exercises
# ══════════════════════════════════════════════════════════════════


def test_projectile_find_range_is_multi_step_chain():
    """Range = vx·dt: needs decompose → constraint → dy=0 → solve dt → dx."""
    tree = discover_paths(projectile_find_range, projectile_same_level_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 20.0 * math.sqrt(3.0), rel_tol=1e-9)
        for path in tree.paths
    )
    # Must include decomposition, same-level constraint, and horizontal motion
    assert any(
        "proj_decomp_x_p0" in path.signature
        and "proj_constraint_same_level_dy_p0_p2" in path.signature
        for path in tree.paths
    )


def test_projectile_find_peak_speed_via_energy():
    """Speed at peak via energy conservation (2-step)."""
    tree = discover_paths(projectile_find_peak_speed_via_energy, projectile_same_level_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 10.0 * math.sqrt(3.0), rel_tol=1e-9)
        for path in tree.paths
    )


# ══════════════════════════════════════════════════════════════════
# Horizontal Launch — harder exercises
# ══════════════════════════════════════════════════════════════════


def test_horizontal_launch_find_vy_impact_is_long_chain():
    """vy@impact from height only: ground→dy→dt→vy, 5+ step chain."""
    tree = discover_paths(horizontal_launch_find_vy_impact, horizontal_launch_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, -40.0, rel_tol=1e-9)
        for path in tree.paths
    )
    assert any(
        "proj_vel_update_y_p0_p1" in path.signature
        for path in tree.paths
    )


def test_horizontal_launch_find_vm_impact_is_long_chain():
    """vm@impact from height and vx: need dt → vy → magnitude composition."""
    tree = discover_paths(horizontal_launch_find_vm_impact, horizontal_launch_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, math.sqrt(3400.0), rel_tol=1e-9)
        for path in tree.paths
    )
    assert any(
        "proj_vmag_comp_p1" in path.signature
        for path in tree.paths
    )


# ══════════════════════════════════════════════════════════════════
# Oblique Lower Landing — harder exercises
# ══════════════════════════════════════════════════════════════════


def test_oblique_lower_landing_find_dx_is_multi_step():
    """Range requires decompose → dy → dt → horizontal displacement."""
    tree = discover_paths(oblique_lower_landing_find_dx, oblique_lower_landing_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 30.0 * math.sqrt(3.0), rel_tol=1e-9)
        for path in tree.paths
    )


# ══════════════════════════════════════════════════════════════════
# Rough Surface — harder exercises
# ══════════════════════════════════════════════════════════════════


def test_rough_surface_friction_force_needs_weight_and_normal_chain():
    """f = μN: needs W=mg → N=W → f=μN, a 3-step chain."""
    tree = discover_paths(rough_surface_find_friction_force, horizontal_rough_surface_rules())

    assert tree.paths
    assert any(
        math.isclose(path.steps[-1].produced_value, 32.0, rel_tol=1e-9)
        for path in tree.paths
    )
