"""Scenario definitions for the scoped physics core."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation


@dataclass(frozen=True)
class PhaseIndex:
    """Neutral phase/checkpoint index such as p0, p1, p2."""

    id: str

    def __post_init__(self) -> None:
        if not self.id.startswith("p"):
            raise InvariantViolation("PhaseIndex ids must look like p0, p1, ...")


@dataclass(frozen=True)
class ScenarioDef:
    """Scenario-local phase map and rule-family scope."""

    id: str
    phases: tuple[PhaseIndex, ...]
    body_count: int
    allowed_rule_families: tuple[str, ...]
    phase_labels: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id:
            raise InvariantViolation("ScenarioDef.id must not be empty")
        if not self.phases:
            raise InvariantViolation("ScenarioDef needs at least one phase")
        if self.body_count <= 0:
            raise InvariantViolation("ScenarioDef.body_count must be positive")

    @property
    def phase_ids(self) -> tuple[str, ...]:
        return tuple(phase.id for phase in self.phases)

    @property
    def phase_count(self) -> int:
        return len(self.phases)


PROJECTILE_SAME_LEVEL = ScenarioDef(
    id="projectile_same_level",
    phases=(PhaseIndex("p0"), PhaseIndex("p1"), PhaseIndex("p2")),
    body_count=1,
    allowed_rule_families=(
        "structural.segment_time_composition",
        "structural.segment_dx_composition",
        "structural.segment_dy_composition",
        "structural.state_segment_link_x",
        "structural.state_segment_link_y",
        "dynamics.newton_x",
        "dynamics.newton_y",
        "dynamics.weight_y",
        "energy.gravity_conservation",
        "projectile.decomposition_horizontal",
        "projectile.decomposition_vertical_launch",
        "projectile.displacement_update_x",
        "projectile.displacement_update_y",
        "projectile.velocity_update_x",
        "projectile.velocity_update_y",
        "projectile.constraint_horizontal_force_balance",
        "projectile.constraint_horizontal_free_flight",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_vertical_force_balance",
        "projectile.constraint_same_level",
        "projectile.magnitude_composition",
        "projectile.inverse_magnitude_vy",
        "projectile.inverse_magnitude_vx",
        "kinematics.mean_velocity_x",
    ),
)


VERTICAL_THROW_TO_TOP = ScenarioDef(
    id="vertical_throw_to_top",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_y",
        "dynamics.newton_y",
        "dynamics.weight_y",
        "energy.gravity_conservation",
        "projectile.displacement_update_y",
        "projectile.velocity_update_y",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_vertical_force_balance",
        "projectile.constraint_top_vertical_velocity",
        "projectile.constraint_top_speed_zero",
    ),
)


KINEMATICS_1D_UNIFORM = ScenarioDef(
    id="kinematics_1d_uniform",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_x",
        "kinematics.uniform_dx",
        "kinematics.mean_velocity_x",
        "kinematics.constraint_uniform_zero_accel",
        "kinematics.constraint_uniform_velocity",
    ),
)


KINEMATICS_1D_CONST_ACCEL = ScenarioDef(
    id="kinematics_1d_const_accel",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_x",
        "kinematics.velocity_x",
        "kinematics.displacement_x",
        "kinematics.v_squared_x",
        "kinematics.avg_velocity_x",
        "kinematics.mean_velocity_x",
        "dynamics.collinear_force_sum_x",
        "dynamics.newton_x",
        "dynamics.weight_magnitude",
        "kinematics.constraint_net_equals_applied",
    ),
)


HORIZONTAL_ROUGH_SURFACE = ScenarioDef(
    id="horizontal_rough_surface",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "dynamics.collinear_force_sum_x",
        "dynamics.newton_x",
        "dynamics.weight_magnitude",
        "dynamics.friction",
        "rough_surface.constraint_normal_horizontal",
        "rough_surface.constraint_horizontal_net_force",
        "kinematics.mean_velocity_x",
    ),
)


HORIZONTAL_LAUNCH = ScenarioDef(
    id="horizontal_launch",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_x",
        "structural.state_segment_link_y",
        "kinematics.velocity_x",
        "kinematics.displacement_x",
        "kinematics.avg_velocity_x",
        "kinematics.mean_velocity_x",
        "projectile.displacement_update_y",
        "projectile.velocity_update_y",
        "projectile.constraint_horizontal_free_flight",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_horizontal_launch",
        "projectile.constraint_ground_impact_height",
        "projectile.magnitude_composition",
        "projectile.angle_from_components",
        "projectile.inverse_magnitude_vy",
        "projectile.inverse_magnitude_vy_downward",
        "projectile.inverse_magnitude_vx",
    ),
)


OBLIQUE_AT_TIME = ScenarioDef(
    id="oblique_at_time",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_x",
        "structural.state_segment_link_y",
        "kinematics.velocity_x",
        "kinematics.displacement_x",
        "kinematics.avg_velocity_x",
        "kinematics.mean_velocity_x",
        "dynamics.newton_x",
        "dynamics.newton_y",
        "dynamics.weight_y",
        "energy.gravity_conservation",
        "projectile.decomposition_horizontal",
        "projectile.decomposition_vertical_launch",
        "projectile.displacement_update_x",
        "projectile.displacement_update_y",
        "projectile.velocity_update_x",
        "projectile.velocity_update_y",
        "projectile.constraint_horizontal_force_balance",
        "projectile.constraint_horizontal_free_flight",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_vertical_force_balance",
        "projectile.magnitude_composition",
        "projectile.inverse_magnitude_vy",
        "projectile.inverse_magnitude_vx",
    ),
)


OBLIQUE_LOWER_LANDING = ScenarioDef(
    id="oblique_lower_landing",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_y",
        "kinematics.velocity_x",
        "kinematics.displacement_x",
        "kinematics.avg_velocity_x",
        "kinematics.mean_velocity_x",
        "dynamics.newton_x",
        "dynamics.newton_y",
        "dynamics.weight_y",
        "energy.gravity_conservation",
        "projectile.decomposition_horizontal",
        "projectile.decomposition_vertical_launch",
        "projectile.displacement_update_x",
        "projectile.displacement_update_y",
        "projectile.velocity_update_x",
        "projectile.velocity_update_y",
        "projectile.constraint_horizontal_force_balance",
        "projectile.constraint_horizontal_free_flight",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_vertical_force_balance",
        "projectile.constraint_ground_impact_height",
        "projectile.magnitude_composition",
        "projectile.inverse_magnitude_vy",
        "projectile.inverse_magnitude_vx",
    ),
)


OBLIQUE_LAUNCH = ScenarioDef(
    id="oblique_launch",
    phases=(PhaseIndex("p0"), PhaseIndex("p1"), PhaseIndex("p2")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_x",
        "structural.state_segment_link_y",
        "kinematics.velocity_x",
        "kinematics.displacement_x",
        "kinematics.avg_velocity_x",
        "kinematics.mean_velocity_x",
        "energy.gravity_conservation",
        "projectile.decomposition_horizontal",
        "projectile.decomposition_vertical_launch",
        "projectile.displacement_update_x",
        "projectile.displacement_update_y",
        "projectile.velocity_update_x",
        "projectile.velocity_update_y",
        "projectile.constraint_horizontal_free_flight",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_top_vertical_velocity",
        "projectile.magnitude_composition",
        "projectile.inverse_magnitude_vy",
        "projectile.inverse_magnitude_vx",
    ),
)


KINEMATICS_1D_CONST_ACCEL_MULTI = ScenarioDef(
    id="kinematics_1d_const_accel_multi",
    phases=(PhaseIndex("p0"), PhaseIndex("p1"), PhaseIndex("p2")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_x",
        "structural.segment_time_composition",
        "structural.segment_dx_composition",
        "kinematics.velocity_x",
        "kinematics.displacement_x",
        "kinematics.v_squared_x",
        "kinematics.avg_velocity_x",
        "kinematics.mean_velocity_x",
        "kinematics.constant_acceleration_link_x",
        "dynamics.collinear_force_sum_x",
        "dynamics.newton_x",
        "dynamics.weight_magnitude",
        "kinematics.constraint_net_equals_applied",
    ),
)


FREE_FALL = ScenarioDef(
    id="free_fall",
    phases=(PhaseIndex("p0"), PhaseIndex("p1")),
    body_count=1,
    allowed_rule_families=(
        "structural.state_segment_link_y",
        "dynamics.newton_y",
        "dynamics.weight_y",
        "energy.gravity_conservation",
        "projectile.displacement_update_y",
        "projectile.velocity_update_y",
        "projectile.constraint_vertical_free_flight",
        "projectile.constraint_vertical_force_balance",
        "projectile.constraint_free_fall_drop",
        "projectile.constraint_ground_impact_height",
    ),
)


SCENARIOS: dict[str, ScenarioDef] = {
    KINEMATICS_1D_UNIFORM.id: KINEMATICS_1D_UNIFORM,
    KINEMATICS_1D_CONST_ACCEL.id: KINEMATICS_1D_CONST_ACCEL,
    HORIZONTAL_ROUGH_SURFACE.id: HORIZONTAL_ROUGH_SURFACE,
    HORIZONTAL_LAUNCH.id: HORIZONTAL_LAUNCH,
    OBLIQUE_AT_TIME.id: OBLIQUE_AT_TIME,
    OBLIQUE_LOWER_LANDING.id: OBLIQUE_LOWER_LANDING,
    OBLIQUE_LAUNCH.id: OBLIQUE_LAUNCH,
    PROJECTILE_SAME_LEVEL.id: PROJECTILE_SAME_LEVEL,
    VERTICAL_THROW_TO_TOP.id: VERTICAL_THROW_TO_TOP,
    FREE_FALL.id: FREE_FALL,
    KINEMATICS_1D_CONST_ACCEL_MULTI.id: KINEMATICS_1D_CONST_ACCEL_MULTI,
}


def resolve_scenario(scenario_id: str) -> ScenarioDef:
    """Return the registered scenario definition for one scenario id."""

    try:
        return SCENARIOS[scenario_id]
    except KeyError as exc:
        raise InvariantViolation(f"Unknown scenario id: {scenario_id}") from exc
