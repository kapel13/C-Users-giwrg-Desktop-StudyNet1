"""Optional educational shortcuts derived from more general laws."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def projectile_same_level_shortcuts(body: int = 1) -> tuple[RuleVariant, ...]:
    """Temporary same-level shortcut layer kept outside the core backbone."""

    g = gravity()
    vy_p0 = state("vy", "p0", body)
    dt_p0_p2 = segment("dt", "p0", "p2", body)

    return (
        RuleVariant(
            id="proj_same_level_time_p0_p2",
            family="projectile.same_level_shortcut_time",
            needs=(vy_p0, g),
            produces=dt_p0_p2,
            formula_text="dt_p0_p2 = 2*vy_p0/g",
            compute_fn=lambda *, vy, g: 2.0 * vy / g,
        ),
    )
