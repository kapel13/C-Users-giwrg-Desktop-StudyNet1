"""Controlled fixtures for prototype_v2."""

from __future__ import annotations

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.exercise.fixtures.physics_horizontal_launch import (
    horizontal_launch_find_dt,
    horizontal_launch_find_dt_from_vm,
    horizontal_launch_find_dx,
    horizontal_launch_find_theta,
    horizontal_launch_find_x,
    horizontal_launch_find_vx,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_acceleration_from_velocity_change,
    find_dx_via_average_velocity,
    find_dx_via_direct_displacement,
    find_dx_via_v_squared,
    simple_velocity_find_vx,
    stopping_time_find_dt,
)
from prototype_v2.exercise.fixtures.physics_kinematics_1d_multi import (
    constant_accel_find_v0,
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
    oblique_lower_landing_find_vmag,
    oblique_lower_landing_find_vy,
)
from prototype_v2.exercise.fixtures.physics_projectile import (
    same_level_projectile_find_impact_vmag,
    same_level_projectile_find_impact_vy,
    same_level_projectile_find_time,
)
from prototype_v2.exercise.fixtures.physics_rough_surface import (
    rough_surface_find_ax,
    rough_surface_find_fx,
    rough_surface_find_mu,
)
from prototype_v2.exercise.fixtures.physics_vertical_throw import (
    vertical_throw_energy_find_y_peak,
    vertical_throw_to_top_find_dt,
    vertical_throw_to_top_find_dy,
    vertical_throw_to_top_find_y_peak,
)


_FIXTURE_EXERCISES: tuple[ExerciseDefinition, ...] = (
    same_level_projectile_find_time,
    same_level_projectile_find_impact_vy,
    same_level_projectile_find_impact_vmag,
    vertical_throw_to_top_find_dt,
    vertical_throw_to_top_find_dy,
    vertical_throw_to_top_find_y_peak,
    vertical_throw_energy_find_y_peak,
    simple_velocity_find_vx,
    stopping_time_find_dt,
    find_acceleration_from_velocity_change,
    find_dx_via_average_velocity,
    find_dx_via_v_squared,
    find_dx_via_direct_displacement,
    rough_surface_find_ax,
    rough_surface_find_fx,
    rough_surface_find_mu,
    horizontal_launch_find_dt,
    horizontal_launch_find_dt_from_vm,
    horizontal_launch_find_dx,
    horizontal_launch_find_vx,
    horizontal_launch_find_theta,
    horizontal_launch_find_x,
    oblique_launch_find_time_to_top,
    oblique_launch_find_peak_y,
    oblique_launch_find_dx_at_top,
    oblique_launch_find_dy_at_time,
    oblique_launch_find_vy_at_time,
    oblique_launch_find_dx_at_time,
    oblique_at_time_find_dx,
    oblique_at_time_find_dy,
    oblique_at_time_find_vy,
    oblique_at_time_find_vmag,
    oblique_lower_landing_find_dt,
    oblique_lower_landing_find_vy,
    oblique_lower_landing_find_vmag,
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
