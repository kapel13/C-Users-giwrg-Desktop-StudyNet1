"""Controlled fixtures for prototype_v2."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures.physics_free_fall import (
    free_fall_find_dt,
    free_fall_find_vm_impact_via_energy,
    free_fall_find_vy_impact,
    free_fall_find_y0_from_dt,
)
from prototype_v2.exercise.fixtures.physics_horizontal_launch import (
    horizontal_launch_find_dt,
    horizontal_launch_find_dt_from_vm,
    horizontal_launch_find_dx,
    horizontal_launch_find_theta,
    horizontal_launch_find_vm_impact,
    horizontal_launch_find_vy_impact,
    horizontal_launch_find_x,
    horizontal_launch_find_vx,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_acceleration_from_velocity_change,
    find_dx_via_average_velocity,
    find_dx_via_direct_displacement,
    find_dx_via_v_squared,
    find_vf_from_dx_and_dt,
    find_x1_from_initial_conditions,
    simple_velocity_find_vx,
    stopping_time_find_dt,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d_multi import (
    constant_accel_find_v0,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d_uniform import (
    uniform_find_dt,
    uniform_find_dx,
    uniform_find_x1_via_link,
)
from prototype_v2.exercise.fixtures.physics_oblique_at_time import (
    oblique_at_time_find_dx,
    oblique_at_time_find_dy,
    oblique_at_time_find_vmag,
    oblique_at_time_find_vy,
)
from prototype_v2.exercise.fixtures.physics_oblique_launch import (
    oblique_launch_find_dx_at_top,
    oblique_launch_find_dx_at_time,
    oblique_launch_find_dy_at_time,
    oblique_launch_find_peak_y,
    oblique_launch_find_time_to_top,
    oblique_launch_find_vy_at_time,
)
from prototype_v2.exercise.fixtures.physics_oblique_lower_landing import (
    oblique_lower_landing_find_dt,
    oblique_lower_landing_find_dx,
    oblique_lower_landing_find_vmag,
    oblique_lower_landing_find_vy,
)
from prototype_v2.exercise.fixtures.physics_projectile import (
    projectile_find_peak_speed_via_energy,
    projectile_find_range,
    same_level_projectile_find_impact_vmag,
    same_level_projectile_find_impact_vy,
    same_level_projectile_find_time,
)
from prototype_v2.exercise.fixtures.physics_rough_surface import (
    rough_surface_find_ax,
    rough_surface_find_friction_force,
    rough_surface_find_fx,
    rough_surface_find_mu,
)
from prototype_v2.exercise.fixtures.physics_vertical_throw import (
    vertical_throw_energy_find_y_peak,
    vertical_throw_find_vy0_from_dt,
    vertical_throw_to_top_find_dt,
    vertical_throw_to_top_find_dy,
    vertical_throw_to_top_find_y_peak,
)


_FIXTURE_EXERCISES: tuple[ExerciseDefinition, ...] = (
    # ── Projectile same level ──
    same_level_projectile_find_time,
    same_level_projectile_find_impact_vy,
    same_level_projectile_find_impact_vmag,
    projectile_find_range,
    projectile_find_peak_speed_via_energy,
    # ── Vertical throw ──
    vertical_throw_to_top_find_dt,
    vertical_throw_to_top_find_dy,
    vertical_throw_to_top_find_y_peak,
    vertical_throw_energy_find_y_peak,
    vertical_throw_find_vy0_from_dt,
    # ── 1D const accel ──
    simple_velocity_find_vx,
    stopping_time_find_dt,
    find_acceleration_from_velocity_change,
    find_dx_via_average_velocity,
    find_dx_via_v_squared,
    find_dx_via_direct_displacement,
    find_x1_from_initial_conditions,
    find_vf_from_dx_and_dt,
    # ── 1D uniform ──
    uniform_find_dx,
    uniform_find_dt,
    uniform_find_x1_via_link,
    # ── Rough surface ──
    rough_surface_find_ax,
    rough_surface_find_fx,
    rough_surface_find_mu,
    rough_surface_find_friction_force,
    # ── Horizontal launch ──
    horizontal_launch_find_dt,
    horizontal_launch_find_dt_from_vm,
    horizontal_launch_find_dx,
    horizontal_launch_find_vx,
    horizontal_launch_find_theta,
    horizontal_launch_find_x,
    horizontal_launch_find_vy_impact,
    horizontal_launch_find_vm_impact,
    # ── Oblique launch ──
    oblique_launch_find_time_to_top,
    oblique_launch_find_peak_y,
    oblique_launch_find_dx_at_top,
    oblique_launch_find_dy_at_time,
    oblique_launch_find_vy_at_time,
    oblique_launch_find_dx_at_time,
    # ── Oblique at time ──
    oblique_at_time_find_dx,
    oblique_at_time_find_dy,
    oblique_at_time_find_vy,
    oblique_at_time_find_vmag,
    # ── Oblique lower landing ──
    oblique_lower_landing_find_dt,
    oblique_lower_landing_find_vy,
    oblique_lower_landing_find_vmag,
    oblique_lower_landing_find_dx,
    # ── Free fall ──
    free_fall_find_dt,
    free_fall_find_vy_impact,
    free_fall_find_y0_from_dt,
    free_fall_find_vm_impact_via_energy,
    # ── Multi-phase 1D ──
    constant_accel_find_v0,
)

FIXTURE_EXERCISES: dict[str, ExerciseDefinition] = {
    exercise.id: exercise for exercise in _FIXTURE_EXERCISES
}


def get_fixture_exercise(exercise_id: str) -> ExerciseDefinition:
    """Return one registered fixture exercise by id."""

    try:
        return FIXTURE_EXERCISES[exercise_id]
    except KeyError as exc:
        available = ", ".join(sorted(FIXTURE_EXERCISES))
        raise ValueError(f"Unknown fixture exercise: {exercise_id}. Available: {available}") from exc


def list_fixture_exercises() -> tuple[ExerciseDefinition, ...]:
    """Return all registered fixture exercises in stable order."""

    return tuple(FIXTURE_EXERCISES[exercise.id] for exercise in _FIXTURE_EXERCISES)
