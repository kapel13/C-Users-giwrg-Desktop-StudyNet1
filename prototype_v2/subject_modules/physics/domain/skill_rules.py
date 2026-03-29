"""Registry/composition helpers for scoped physics rules."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.checkpoint_constraints import (
    collinear_applied_force_sum_constraints,
    free_fall_constraints,
    horizontal_launch_constraints,
    horizontal_rough_surface_constraints,
    kinematics_1d_no_friction_constraints,
    kinematics_1d_uniform_constraints,
    oblique_at_time_constraints,
    oblique_lower_landing_constraints,
    oblique_launch_constraints,
    projectile_free_flight_constraints,
    projectile_same_level_constraints,
    vertical_throw_to_top_constraints,
)
from prototype_v2.subject_modules.physics.domain.core_laws import (
    kinematics_1d_const_accel_core_laws,
    kinematics_1d_uniform_core_laws,
    mean_velocity_x_laws,
    projectile_gravity_energy_laws,
    projectile_inverse_magnitude_vx_rules,
    projectile_inverse_magnitude_vy_rules,
    projectile_launch_core_laws,
    projectile_launch_decomposition_rules,
    projectile_launch_pair_laws,
    projectile_horizontal_motion_laws,
    projectile_magnitude_composition_rules,
    projectile_same_level_core_laws,
    projectile_vertical_motion_laws,
    vertical_throw_to_top_core_laws,
)
from prototype_v2.subject_modules.physics.domain.dynamics_laws import (
    friction_scalar_laws,
    newton_axis_laws,
    weight_magnitude_laws,
    weight_y_laws,
)
from prototype_v2.subject_modules.physics.domain.linking_laws import (
    constant_segment_quantity_linking_rules,
    state_segment_linking_rules,
)
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant
from prototype_v2.subject_modules.physics.domain.scenario import (
    FREE_FALL,
    HORIZONTAL_LAUNCH,
    HORIZONTAL_ROUGH_SURFACE,
    KINEMATICS_1D_CONST_ACCEL,
    KINEMATICS_1D_CONST_ACCEL_MULTI,
    KINEMATICS_1D_UNIFORM,
    OBLIQUE_AT_TIME,
    OBLIQUE_LOWER_LANDING,
    OBLIQUE_LAUNCH,
    PROJECTILE_SAME_LEVEL,
    VERTICAL_THROW_TO_TOP,
)
from prototype_v2.subject_modules.physics.domain.structural_laws import (
    structural_segment_composition_rules,
)


def _filtered_rules(
    rules: tuple[RuleVariant, ...],
    allowed_families: frozenset[str],
) -> tuple[RuleVariant, ...]:
    """Keep only the concrete variants that are locally valid."""

    return tuple(rule for rule in rules if rule.family in allowed_families)


def _legacy_dynamic_rules(
    phase_ids: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Backward-compatible dynamic assembly without segment-local activation."""

    rules: list[RuleVariant] = []

    rules.extend(structural_segment_composition_rules(phase_ids, body))
    rules.extend(state_segment_linking_rules(phase_ids, body))
    rules.extend(mean_velocity_x_laws(phase_ids, body))

    for i in range(len(phase_ids) - 1):
        rules.extend(kinematics_1d_const_accel_core_laws(phase_ids[i], phase_ids[i + 1], body))
        rules.extend(kinematics_1d_uniform_core_laws(phase_ids[i], phase_ids[i + 1], body))

    rules.extend(newton_axis_laws(phase_ids, body))
    rules.extend(weight_y_laws(phase_ids, body))
    rules.extend(weight_magnitude_laws(phase_ids, body))
    rules.extend(friction_scalar_laws(phase_ids, body))
    rules.extend(projectile_gravity_energy_laws(phase_ids, body))
    rules.extend(projectile_launch_core_laws(body))

    for i in range(len(phase_ids) - 1):
        rules.extend(projectile_vertical_motion_laws(phase_ids[i], phase_ids[i + 1], body))
        rules.extend(projectile_launch_pair_laws(phase_ids[i + 1], body))

    return tuple(rules)


def projectile_same_level_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the current composed same-level projectile rule slice."""

    return (
        structural_segment_composition_rules(PROJECTILE_SAME_LEVEL.phase_ids, body)
        + state_segment_linking_rules(PROJECTILE_SAME_LEVEL.phase_ids, body)
        + mean_velocity_x_laws(PROJECTILE_SAME_LEVEL.phase_ids, body)
        + newton_axis_laws(PROJECTILE_SAME_LEVEL.phase_ids, body)
        + weight_y_laws(PROJECTILE_SAME_LEVEL.phase_ids, body)
        + projectile_gravity_energy_laws(PROJECTILE_SAME_LEVEL.phase_ids, body)
        + projectile_same_level_core_laws(body)
        + projectile_same_level_constraints(body)
    )


def vertical_throw_to_top_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the vertical-throw-to-top rule slice on the scoped core."""

    return (
        state_segment_linking_rules(VERTICAL_THROW_TO_TOP.phase_ids, body)
        + newton_axis_laws(VERTICAL_THROW_TO_TOP.phase_ids, body)
        + weight_y_laws(VERTICAL_THROW_TO_TOP.phase_ids, body)
        + projectile_gravity_energy_laws(VERTICAL_THROW_TO_TOP.phase_ids, body)
        + vertical_throw_to_top_core_laws(body)
        + vertical_throw_to_top_constraints(body)
    )


def kinematics_1d_uniform_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the 1D uniform-motion rule slice (v=const, a=0)."""

    return (
        state_segment_linking_rules(KINEMATICS_1D_UNIFORM.phase_ids, body)
        + mean_velocity_x_laws(KINEMATICS_1D_UNIFORM.phase_ids, body)
        + kinematics_1d_uniform_core_laws(body=body)
        + kinematics_1d_uniform_constraints(body)
    )


def kinematics_1d_const_accel_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the 1D constant-acceleration rule slice (kinematics + dynamics)."""

    return (
        state_segment_linking_rules(KINEMATICS_1D_CONST_ACCEL.phase_ids, body)
        + mean_velocity_x_laws(KINEMATICS_1D_CONST_ACCEL.phase_ids, body)
        + kinematics_1d_const_accel_core_laws(body=body)
        + collinear_applied_force_sum_constraints(body=body)
        + newton_axis_laws(KINEMATICS_1D_CONST_ACCEL.phase_ids, body)
        + weight_magnitude_laws(KINEMATICS_1D_CONST_ACCEL.phase_ids, body)
        + kinematics_1d_no_friction_constraints(body=body)
    )


def horizontal_rough_surface_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the first rough-surface dynamics slice."""

    return (
        mean_velocity_x_laws(HORIZONTAL_ROUGH_SURFACE.phase_ids, body)
        + collinear_applied_force_sum_constraints(body=body)
        + newton_axis_laws(HORIZONTAL_ROUGH_SURFACE.phase_ids, body)
        + weight_magnitude_laws(HORIZONTAL_ROUGH_SURFACE.phase_ids, body)
        + friction_scalar_laws(HORIZONTAL_ROUGH_SURFACE.phase_ids, body)
        + horizontal_rough_surface_constraints(body=body)
    )


def horizontal_launch_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the first horizontal-launch slice on the scoped core."""

    return (
        state_segment_linking_rules(HORIZONTAL_LAUNCH.phase_ids, body)
        + mean_velocity_x_laws(HORIZONTAL_LAUNCH.phase_ids, body)
        + kinematics_1d_const_accel_core_laws(body=body)
        + projectile_launch_pair_laws("p1", body)
        + vertical_throw_to_top_core_laws(body)
        + horizontal_launch_constraints(body)
    )


def free_fall_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the free-fall rule slice (drop from height to ground impact)."""

    return (
        state_segment_linking_rules(FREE_FALL.phase_ids, body)
        + vertical_throw_to_top_core_laws(body)
        + newton_axis_laws(FREE_FALL.phase_ids, body)
        + weight_y_laws(FREE_FALL.phase_ids, body)
        + projectile_gravity_energy_laws(FREE_FALL.phase_ids, body)
        + free_fall_constraints(body)
    )


def oblique_launch_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the first oblique-launch slice on the scoped core."""

    return (
        state_segment_linking_rules(OBLIQUE_LAUNCH.phase_ids, body)
        + mean_velocity_x_laws(OBLIQUE_LAUNCH.phase_ids, body)
        + kinematics_1d_const_accel_core_laws(body=body)
        + projectile_gravity_energy_laws(OBLIQUE_LAUNCH.phase_ids, body)
        + projectile_launch_core_laws(body)
        + projectile_vertical_motion_laws("p0", "p1", body)
        + projectile_vertical_motion_laws("p0", "p2", body)
        + oblique_launch_constraints(body)
    )


def oblique_at_time_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the first oblique-at-time slice on the scoped core."""

    return (
        state_segment_linking_rules(OBLIQUE_AT_TIME.phase_ids, body)
        + mean_velocity_x_laws(OBLIQUE_AT_TIME.phase_ids, body)
        + kinematics_1d_const_accel_core_laws(body=body)
        + newton_axis_laws(OBLIQUE_AT_TIME.phase_ids, body)
        + weight_y_laws(OBLIQUE_AT_TIME.phase_ids, body)
        + projectile_gravity_energy_laws(OBLIQUE_AT_TIME.phase_ids, body)
        + projectile_launch_pair_laws("p1", body)
        + projectile_vertical_motion_laws("p0", "p1", body)
        + oblique_at_time_constraints(body)
    )


def oblique_lower_landing_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the first lower-landing oblique slice on the scoped core."""

    return (
        state_segment_linking_rules(OBLIQUE_LOWER_LANDING.phase_ids, body)
        + mean_velocity_x_laws(OBLIQUE_LOWER_LANDING.phase_ids, body)
        + kinematics_1d_const_accel_core_laws(body=body)
        + newton_axis_laws(OBLIQUE_LOWER_LANDING.phase_ids, body)
        + weight_y_laws(OBLIQUE_LOWER_LANDING.phase_ids, body)
        + projectile_gravity_energy_laws(OBLIQUE_LOWER_LANDING.phase_ids, body)
        + projectile_launch_pair_laws("p1", body)
        + projectile_vertical_motion_laws("p0", "p1", body)
        + oblique_lower_landing_constraints(body)
    )


def kinematics_1d_const_accel_multi_rules(body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the multi-phase constant-acceleration rule slice."""

    phases = KINEMATICS_1D_CONST_ACCEL_MULTI.phase_ids
    rules: list[RuleVariant] = []

    rules.extend(structural_segment_composition_rules(phases, body))
    rules.extend(state_segment_linking_rules(phases, body))
    rules.extend(mean_velocity_x_laws(phases, body))

    for i in range(len(phases) - 1):
        rules.extend(kinematics_1d_const_accel_core_laws(phases[i], phases[i + 1], body))

    rules.extend(newton_axis_laws(phases, body))
    rules.extend(weight_magnitude_laws(phases, body))

    for i in range(len(phases) - 1):
        rules.extend(
            collinear_applied_force_sum_constraints(phases[i], phases[i + 1], body)
        )
    for i in range(len(phases) - 1):
        rules.extend(
            kinematics_1d_no_friction_constraints(phases[i], phases[i + 1], body)
        )

    rules.extend(
        constant_segment_quantity_linking_rules(
            "ax",
            "kinematics.constant_acceleration_link_x",
            phases,
            body,
        )
    )

    return tuple(rules)


def all_physics_rules(
    phase_ids: tuple[str, ...],
    body: int = 1,
    segment_rule_families: dict[str, tuple[str, ...]] | None = None,
) -> tuple[RuleVariant, ...]:
    """Return physics rule variants for arbitrary phase structures.

    Used for dynamic scenarios where no registered scenario exists.
    Generates rules from every available rule generator using the given
    phase_ids. The discovery engine's active_rule_families filter will
    select only the rules whose families are allowed by the regime tags.

    This is intentionally over-generous — it includes rules that may not
    apply. That's fine because:
    1. The discovery engine skips rules whose family is not in active_rule_families
    2. Rules that don't match the state simply won't fire
    """
    if segment_rule_families is None:
        return _legacy_dynamic_rules(phase_ids, body)

    local_rules: list[RuleVariant] = []
    magnitude_phases: set[str] = set()
    inverse_mag_vy_phases: set[str] = set()
    inverse_mag_vx_phases: set[str] = set()
    launch_decomposition_enabled = False

    local_rules.extend(structural_segment_composition_rules(phase_ids, body))
    local_rules.extend(state_segment_linking_rules(phase_ids, body))
    local_rules.extend(mean_velocity_x_laws(phase_ids, body))

    for i in range(len(phase_ids) - 1):
        start_phase = phase_ids[i]
        end_phase = phase_ids[i + 1]
        segment_key = f"{start_phase}:{end_phase}"
        allowed_families = frozenset(segment_rule_families.get(segment_key, tuple()))
        if not allowed_families:
            continue

        local_phases = (start_phase, end_phase)

        local_rules.extend(_filtered_rules(newton_axis_laws(local_phases, body), allowed_families))
        local_rules.extend(_filtered_rules(weight_y_laws(local_phases, body), allowed_families))
        local_rules.extend(_filtered_rules(weight_magnitude_laws(local_phases, body), allowed_families))
        local_rules.extend(_filtered_rules(friction_scalar_laws(local_phases, body), allowed_families))
        local_rules.extend(_filtered_rules(projectile_gravity_energy_laws(local_phases, body), allowed_families))
        local_rules.extend(
            _filtered_rules(
                collinear_applied_force_sum_constraints(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                kinematics_1d_const_accel_core_laws(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                kinematics_1d_uniform_core_laws(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                kinematics_1d_no_friction_constraints(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                kinematics_1d_uniform_constraints(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                projectile_horizontal_motion_laws(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                projectile_vertical_motion_laws(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                projectile_free_flight_constraints(start_phase, end_phase, body),
                allowed_families,
            )
        )
        local_rules.extend(
            _filtered_rules(
                horizontal_rough_surface_constraints(start_phase, end_phase, body),
                allowed_families,
            )
        )

        if start_phase == "p0" and (
            "projectile.decomposition_horizontal" in allowed_families
            or "projectile.decomposition_vertical_launch" in allowed_families
        ):
            launch_decomposition_enabled = True

        if "projectile.magnitude_composition" in allowed_families:
            magnitude_phases.add(start_phase)
            magnitude_phases.add(end_phase)

        if "projectile.inverse_magnitude_vy" in allowed_families:
            inverse_mag_vy_phases.add(start_phase)
            inverse_mag_vy_phases.add(end_phase)

        if "projectile.inverse_magnitude_vx" in allowed_families:
            inverse_mag_vx_phases.add(start_phase)
            inverse_mag_vx_phases.add(end_phase)

    if launch_decomposition_enabled:
        local_rules.extend(projectile_launch_decomposition_rules("p0", body))

    for phase in sorted(magnitude_phases):
        local_rules.extend(projectile_magnitude_composition_rules(phase, body))

    for phase in sorted(inverse_mag_vy_phases):
        local_rules.extend(projectile_inverse_magnitude_vy_rules(phase, body))

    for phase in sorted(inverse_mag_vx_phases):
        local_rules.extend(projectile_inverse_magnitude_vx_rules(phase, body))

    # Cross-segment linking rules (e.g. shared acceleration across segments)
    all_segment_families: set[str] = set()
    for families in segment_rule_families.values():
        all_segment_families.update(families)

    local_rules.extend(
        _filtered_rules(
            constant_segment_quantity_linking_rules(
                "ax",
                "kinematics.constant_acceleration_link_x",
                phase_ids,
                body,
            ),
            frozenset(all_segment_families),
        )
    )

    return tuple(local_rules)

    rules: list[RuleVariant] = []

    # Structural rules (work for any phase structure)
    rules.extend(structural_segment_composition_rules(phase_ids, body))
    rules.extend(state_segment_linking_rules(phase_ids, body))

    # Kinematics rules — generated per consecutive phase pair
    for i in range(len(phase_ids) - 1):
        rules.extend(kinematics_1d_const_accel_core_laws(phase_ids[i], phase_ids[i + 1], body))
        rules.extend(kinematics_1d_uniform_core_laws(phase_ids[i], phase_ids[i + 1], body))

    # Dynamics rules
    rules.extend(newton_axis_laws(phase_ids, body))
    rules.extend(weight_y_laws(phase_ids, body))
    rules.extend(weight_magnitude_laws(phase_ids, body))
    rules.extend(friction_scalar_laws(phase_ids, body))

    # Projectile rules
    rules.extend(projectile_gravity_energy_laws(phase_ids, body))
    rules.extend(projectile_launch_core_laws(body))

    # Projectile vertical motion + pair laws for each consecutive phase pair
    for i in range(len(phase_ids) - 1):
        rules.extend(projectile_vertical_motion_laws(phase_ids[i], phase_ids[i + 1], body))
        rules.extend(projectile_launch_pair_laws(phase_ids[i + 1], body))

    return tuple(rules)


def rules_for_scenario(scenario_id: str, body: int = 1) -> tuple[RuleVariant, ...]:
    """Return the composed rule slice for one supported physics scenario."""

    if scenario_id == PROJECTILE_SAME_LEVEL.id:
        return projectile_same_level_rules(body)
    if scenario_id == VERTICAL_THROW_TO_TOP.id:
        return vertical_throw_to_top_rules(body)
    if scenario_id == KINEMATICS_1D_UNIFORM.id:
        return kinematics_1d_uniform_rules(body)
    if scenario_id == KINEMATICS_1D_CONST_ACCEL.id:
        return kinematics_1d_const_accel_rules(body)
    if scenario_id == HORIZONTAL_ROUGH_SURFACE.id:
        return horizontal_rough_surface_rules(body)
    if scenario_id == HORIZONTAL_LAUNCH.id:
        return horizontal_launch_rules(body)
    if scenario_id == OBLIQUE_LAUNCH.id:
        return oblique_launch_rules(body)
    if scenario_id == OBLIQUE_AT_TIME.id:
        return oblique_at_time_rules(body)
    if scenario_id == OBLIQUE_LOWER_LANDING.id:
        return oblique_lower_landing_rules(body)
    if scenario_id == FREE_FALL.id:
        return free_fall_rules(body)
    if scenario_id == KINEMATICS_1D_CONST_ACCEL_MULTI.id:
        return kinematics_1d_const_accel_multi_rules(body)
    raise ValueError(f"Unsupported scenario for physics rules: {scenario_id}")
