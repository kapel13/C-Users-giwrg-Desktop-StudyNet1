"""Registry mapping regime segment tags to allowed rule families.

Design decision: RegimeRuleEffect carries both includes and excludes
from the first version, even though excludes will initially be empty.
This avoids a refactor when exclusion logic is needed later.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.subject_modules.physics.domain.scenario import PhaseIndex, ScenarioDef


@dataclass(frozen=True)
class RegimeRuleEffect:
    """Rule families activated or deactivated by a single regime tag."""
    includes: tuple[str, ...] = field(default_factory=tuple)
    excludes: tuple[str, ...] = field(default_factory=tuple)


# ── Tag → effect registry ────────────────────────────────────────

TAG_RULE_EFFECTS: dict[str, RegimeRuleEffect] = {
    "free_flight": RegimeRuleEffect(
        includes=(
            "projectile.constraint_horizontal_free_flight",
            "projectile.constraint_vertical_free_flight",
            "projectile.constraint_horizontal_force_balance",
            "projectile.constraint_vertical_force_balance",
            "projectile.displacement_update_x",
            "projectile.displacement_update_y",
            "projectile.velocity_update_x",
            "projectile.velocity_update_y",
            "projectile.decomposition_horizontal",
            "projectile.decomposition_vertical_launch",
            "projectile.magnitude_composition",
            "projectile.angle_from_components",
            "projectile.inverse_magnitude_vy",
            "projectile.inverse_magnitude_vx",
            "dynamics.weight_y",
            "energy.gravity_conservation",
        ),
        excludes=(
            "dynamics.friction",
            "rough_surface.constraint_normal_horizontal",
            "rough_surface.constraint_horizontal_net_force",
        ),
    ),

    "uniform_velocity": RegimeRuleEffect(
        includes=(
            "kinematics.uniform_dx",
            "kinematics.constraint_uniform_zero_accel",
            "kinematics.constraint_uniform_velocity",
            "structural.state_segment_link_x",
        ),
    ),

    "constant_acceleration": RegimeRuleEffect(
        includes=(
            "kinematics.velocity_x",
            "kinematics.displacement_x",
            "kinematics.v_squared_x",
            "kinematics.avg_velocity_x",
            "structural.state_segment_link_x",
            "structural.state_segment_link_y",
            "structural.segment_time_composition",
            "structural.segment_dx_composition",
            "structural.segment_dy_composition",
            "dynamics.collinear_force_sum_x",
            "dynamics.newton_x",
            "dynamics.weight_magnitude",
            "kinematics.constraint_net_equals_applied",
        ),
    ),

    "contact": RegimeRuleEffect(
        includes=(
            "dynamics.newton_x",
            "dynamics.newton_y",
            "dynamics.weight_magnitude",
        ),
    ),

    "rough_surface": RegimeRuleEffect(
        includes=(
            "dynamics.collinear_force_sum_x",
            "dynamics.friction",
            "dynamics.newton_x",
            "dynamics.weight_magnitude",
            "rough_surface.constraint_normal_horizontal",
            "rough_surface.constraint_horizontal_net_force",
        ),
        excludes=(
            "projectile.constraint_horizontal_free_flight",
            "projectile.constraint_vertical_free_flight",
        ),
    ),

    "no_friction": RegimeRuleEffect(
        includes=(
            "dynamics.collinear_force_sum_x",
            "kinematics.constraint_net_equals_applied",
        ),
        excludes=(
            "dynamics.friction",
            "rough_surface.constraint_horizontal_net_force",
        ),
    ),

    "constant_acceleration_shared": RegimeRuleEffect(
        includes=(
            "kinematics.constant_acceleration_link_x",
        ),
    ),
}

# ── Known tags (for validation) ──────────────────────────────────

KNOWN_REGIME_TAGS: frozenset[str] = frozenset(TAG_RULE_EFFECTS.keys())

_GLOBAL_DYNAMIC_RULE_FAMILIES: tuple[str, ...] = (
    "structural.state_segment_link_x",
    "structural.state_segment_link_y",
    "structural.segment_time_composition",
    "structural.segment_dx_composition",
    "structural.segment_dy_composition",
    "kinematics.mean_velocity_x",
)


def resolve_rule_families_from_tags(
    tags: tuple[str, ...],
) -> tuple[str, ...]:
    """Resolve one local tag set into the physically valid rule-family slice."""

    includes: set[str] = set()
    excludes: set[str] = set()

    for tag in tags:
        effect = TAG_RULE_EFFECTS.get(tag)
        if effect is None:
            continue
        includes.update(effect.includes)
        excludes.update(effect.excludes)

    return tuple(sorted(includes - excludes))


def resolve_rule_families_from_segments(
    regime_segments: tuple,
) -> tuple[str, ...]:
    """Merge all segment tags into a final set of allowed rule families.

    Includes are unioned across all segments.
    Excludes are applied globally after all includes are collected.

    IMPORTANT — TRANSITIONAL APPROXIMATION (Cycle 2):
    This function operates at exercise level, not segment level.
    In multi-regime exercises (e.g. free_flight followed by rough_surface),
    a no_friction tag in one segment will exclude friction families from
    ALL segments, even those that legitimately need them.

    For single-regime and simple multi-regime exercises this is correct.
    Full segment-local rule gating is deferred to a future cycle where
    the solver can accept per-segment allowed_rule_families.
    """
    includes: set[str] = set(_GLOBAL_DYNAMIC_RULE_FAMILIES)

    for segment in regime_segments:
        includes.update(resolve_rule_families_from_tags(segment.tags))

    return tuple(sorted(includes))


def resolve_segment_rule_families(
    regime_segments: tuple,
) -> dict[str, tuple[str, ...]]:
    """Resolve exact per-segment rule families from regime tags."""

    segment_rule_families: dict[str, tuple[str, ...]] = {}
    for segment in regime_segments:
        segment_key = f"{segment.from_phase}:{segment.to_phase}"
        local_tags = segment.tags if isinstance(segment.tags, tuple) else tuple(segment.tags)
        segment_rule_families[segment_key] = resolve_rule_families_from_tags(local_tags)
    return segment_rule_families


def build_dynamic_scenario_def(
    phase_events: tuple,
    regime_segments: tuple,
    body_count: int = 1,
) -> ScenarioDef:
    """Build a ScenarioDef on the fly from extraction data.

    Used when the LLM extracts phase_events and regime_segments but the
    scenario_id does not match any registered scenario.
    """
    phase_ids: list[str] = []
    seen: set[str] = set()

    for event in phase_events:
        pid = event.phase_id
        if pid and pid not in seen:
            phase_ids.append(pid)
            seen.add(pid)

    for seg in regime_segments:
        for pid in (seg.from_phase, seg.to_phase):
            if pid and pid not in seen:
                phase_ids.append(pid)
                seen.add(pid)

    if not phase_ids:
        phase_ids = ["p0", "p1"]

    phases = tuple(PhaseIndex(pid) for pid in sorted(phase_ids))
    allowed = resolve_rule_families_from_segments(regime_segments)

    merged = tuple(sorted(set(allowed) | set(_GLOBAL_DYNAMIC_RULE_FAMILIES)))

    return ScenarioDef(
        id="_dynamic",
        phases=phases,
        body_count=body_count,
        allowed_rule_families=merged,
    )
