"""Regime tag → rule-family registry (v3).

Per ARCHITECTURE.md §"regime_rule_registry.py" + §DF-2 (bootstrap keyword
map) + §"Smart-givens preloading (post-PR-13e)".

The translation layer that turns regime tags (extracted from problem
statements by the LLM) into the rule families `skill_rules.all_physics_rules`
dispatches on. Per-segment excludes — the v2 bug where `no_friction` on
one segment globally suppressed `dynamics.friction` everywhere is fixed.

13 known tags:
  free_flight, constant_acceleration, uniform_velocity,
  constant_acceleration_shared,
  contact, no_friction, rough_surface,
  moving_right, moving_left,
  inclined_plane, sliding_down, sliding_up,
  projectile_launch

Structural cross-body families (`cross_body.*`) are NOT in this registry
— they activate from exercise structure (RelationSpec, NewtonThirdLawPair),
not from segment regime tags. The unconditional energy families
(`energy.kinetic_definition`, etc.) are also not gated here — they fire
unconditionally per phase / segment regardless of tags. See
`skill_rules.all_physics_rules` for the full dispatch.

PR-13e: regime tags can also declare `preloaded_constants` — quantities
that the smart-givens preloader injects into the segment's initial state
(e.g. `free_flight` declares `ax = 0`, `ay = -g`). Rules that previously
emitted these facts as zero-arg BFS steps are dropped. See
`givens_preloader.py` for the consuming logic.

PR-13e.1: extended the `preloaded_constants` evaluator from level-Α
(literal / symbol / -symbol) to level-Β (multiplication + sin/cos in
degrees). This unlocks the inclined-plane regime: `gs = g*sin(phi)`,
`gn = g*cos(phi)` per segment. `phi` is segment-scoped in
`exercise.known` and resolved via the evaluator's global → segment-scoped
fallback.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.subject_modules.physics.domain.parsed_exercise import SegmentRegime


# ----------------------------------------------------------------------
# ConstantSpec — declarative regime/event constant
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class ConstantSpec:
    """Declarative description of a preloaded constant value.

    `expression` is parsed by `_resolve_constant_value` per the minimal
    DSL documented in ARCHITECTURE.md §"Smart-givens preloading":
      - Literal float: `"0"`, `"-9.81"`, `"3.14"`
      - Symbol lookup: `"g"`, `"theta"` — looked up in `exercise.known`
      - Symbol negation: `"-g"`, `"-theta"`
    Anything else raises InvariantViolation.
    """

    expression: str


# ----------------------------------------------------------------------
# TagRuleEffect dataclass
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class TagRuleEffect:
    """Rule families activated (`includes`) or suppressed (`excludes`) by
    a single regime tag, plus `preloaded_constants` (PR-13e) — segment-scoped
    quantities the preloader injects into initial state.

    `preloaded_constants` is a tuple of (quantity_name, ConstantSpec) pairs
    rather than a dict, so the dataclass remains hashable. The preloader
    converts to dict at the call site when it needs lookup semantics.
    """

    includes: frozenset[str] = field(default_factory=frozenset)
    excludes: frozenset[str] = field(default_factory=frozenset)
    preloaded_constants: tuple[tuple[str, ConstantSpec], ...] = ()
    """Tuple of (quantity_name, ConstantSpec) pairs.

    Quantity name is e.g. "ax", "ay", "mu". The preloader builds the
    QuantityRef per segment as
    QuantityRef(name=key, phase=segment.from_phase, end_phase=segment.to_phase, body=...)
    and assigns the resolved value.
    """


# ----------------------------------------------------------------------
# TAG_RULE_EFFECTS — v3 table
# ----------------------------------------------------------------------
TAG_RULE_EFFECTS: dict[str, TagRuleEffect] = {
    # ── Motion regimes ───────────────────────────────────────────────
    "free_flight": TagRuleEffect(
        includes=frozenset(
            {
                "free_flight",  # self-marker (dispatcher gates on this)
                "projectile.velocity_update_x",
                "projectile.velocity_update_y",
                "projectile.displacement_update_x",
                "projectile.displacement_update_y",
                # PR-13e: projectile.free_flight_ax/ay families DROPPED.
                # ax=0 and ay=-g are now preloaded as implied givens via
                # `preloaded_constants` below — see givens_preloader.
                "energy.mechanical_conservation",
            }
        ),
        excludes=frozenset(
            {
                "dynamics.friction",
            }
        ),
        preloaded_constants=(
            ("ax", ConstantSpec(expression="0")),
            ("ay", ConstantSpec(expression="-g")),
        ),
    ),
    "constant_acceleration": TagRuleEffect(
        includes=frozenset(
            {
                "kinematics.const_accel",
                "inclined_plane.kinematics_const_accel",
            }
        ),
    ),
    "uniform_velocity": TagRuleEffect(
        includes=frozenset(
            {
                "kinematics.uniform",
                "inclined_plane.kinematics_uniform",
            }
        ),
        preloaded_constants=(
            # Uniform velocity → no acceleration along the motion axis.
            # Per v3 convention, uniform_velocity in flat segments means ax = 0.
            # (Inclined-plane uniform_velocity uses as = 0 and is out-of-scope
            # for the first iteration — handled by inclined_plane.kinematics_uniform
            # rule family until the inclined-plane preloading PR ships.)
            ("ax", ConstantSpec(expression="0")),
        ),
    ),
    "constant_acceleration_shared": TagRuleEffect(
        # Self-marker: dispatcher reads "constant_acceleration_shared" in resolved
        # families to enable shared-acceleration linking emission per IBD-2 Case 3.
        includes=frozenset({"constant_acceleration_shared"}),
    ),
    # ── Surface contact ─────────────────────────────────────────────
    "contact": TagRuleEffect(
        includes=frozenset(
            {
                "dynamics.weight_y",
                "dynamics.weight_magnitude",
                "dynamics.newton_x",
                "dynamics.newton_y",
                "flat.fy_force_sum",
                "flat.fy_equilibrium",
            }
        ),
    ),
    "no_friction": TagRuleEffect(
        includes=frozenset(
            {
                "no_friction",  # self-marker (dispatcher reads to flag conservative segments)
                "energy.mechanical_conservation",
            }
        ),
        excludes=frozenset(
            {
                "dynamics.friction",
            }
        ),
        preloaded_constants=(
            # μ = 0 in this segment. Mostly redundant given the `dynamics.friction`
            # exclude (no friction rule fires anyway), but preserved for
            # completeness and to support future rules that may consult a
            # segment-scoped μ.
            ("mu", ConstantSpec(expression="0")),
        ),
    ),
    "rough_surface": TagRuleEffect(
        # v3 slim: only `dynamics.friction`. v2's hardcoded shortcut families
        # `rough_surface.constraint_normal_horizontal` and
        # `rough_surface.constraint_horizontal_net_force` are REMOVED.
        includes=frozenset(
            {
                "dynamics.friction",
            }
        ),
    ),
    # ── Flat-frame motion direction (mutually exclusive per segment) ─
    "moving_right": TagRuleEffect(
        includes=frozenset(
            {
                "flat.fx_friction_moving_right",
                "energy.work_friction_flat",
            }
        ),
    ),
    "moving_left": TagRuleEffect(
        includes=frozenset(
            {
                "flat.fx_friction_moving_left",
                "energy.work_friction_flat",
            }
        ),
    ),
    # ── Inclined plane (slope frame) ────────────────────────────────
    "inclined_plane": TagRuleEffect(
        includes=frozenset(
            {
                "inclined_plane",  # self-marker (dispatcher reads to enter slope-frame branch)
                "inclined_plane.gravity_decomposition",
                "inclined_plane.path_geometry",
                "inclined_plane.perp_force_sum",
                "inclined_plane.perp_equilibrium",
                "inclined_plane.newton_perp",
                "inclined_plane.newton_slope",
                "inclined_plane.velocity_magnitude_definition",
            }
        ),
        preloaded_constants=(
            # PR-13e.1: gs = g·sin(φ), gn = g·cos(φ) per inclined segment.
            # `phi` is segment-scoped in exercise.known
            # (`phi|<from>|<to>|b<body>`); the level-Β evaluator's
            # global→segment-scoped fallback resolves it via the segment context.
            ("gs", ConstantSpec(expression="g*sin(phi)")),
            ("gn", ConstantSpec(expression="g*cos(phi)")),
        ),
        excludes=frozenset(
            {
                # Inclined frame replaces flat-frame y-axis treatment + flat kinematics
                "dynamics.weight_y",
                "flat.fy_force_sum",
                "flat.fy_equilibrium",
                "kinematics.const_accel",
                "kinematics.uniform",
            }
        ),
    ),
    "sliding_down": TagRuleEffect(
        includes=frozenset(
            {
                "inclined_plane.fs_friction_down",
                "energy.work_friction_inclined",
                "inclined_plane.velocity_sign_down",
            }
        ),
    ),
    "sliding_up": TagRuleEffect(
        includes=frozenset(
            {
                "inclined_plane.fs_friction_up",
                "energy.work_friction_inclined",
                "inclined_plane.velocity_sign_up",
            }
        ),
    ),
    # ── Projectile launch ───────────────────────────────────────────
    "projectile_launch": TagRuleEffect(
        # Self-marker: dispatcher reads "kinematics.projectile_launch_decomposition"
        # in resolved families on the FIRST segment to gate the 6-variant emission.
        includes=frozenset({"kinematics.projectile_launch_decomposition"}),
    ),
}


# Keep KNOWN_REGIME_TAGS aligned with TAG_RULE_EFFECTS keys
KNOWN_REGIME_TAGS: frozenset[str] = frozenset(TAG_RULE_EFFECTS.keys())


# ----------------------------------------------------------------------
# DF-2 bootstrap keyword map — Greek surface phrase → regime tag
# ----------------------------------------------------------------------
# Per ARCHITECTURE.md §DF-2: 20-30 unambiguous entries shipped now;
# SME expansion to 50-80 entries deferred until first 50 real-world
# exercises are ingested. Keys are matched against `statement.lower()`,
# so they are stored lowercased. Polysemic phrases («ρίψη»,
# «εκτοξεύεται», «ολίσθηση») deliberately omitted.
_BOOTSTRAP_KEYWORD_TAGS: dict[str, str] = {
    # ── Surface and friction ──
    "λείο": "no_friction",
    "λεία": "no_friction",
    "χωρίς τριβές": "no_friction",
    "χωρίς τριβή": "no_friction",
    "τραχύ": "rough_surface",
    "τραχιά": "rough_surface",
    "τριβή": "rough_surface",
    "συντελεστή τριβής": "rough_surface",
    # ── Inclined plane ──
    "κεκλιμένο επίπεδο": "inclined_plane",
    "κεκλιμένη επιφάνεια": "inclined_plane",
    "γωνία κλίσης": "inclined_plane",
    # ── Projectile / free flight ──
    "ελεύθερη πτώση": "free_flight",
    "αφήνεται να πέσει": "free_flight",
    "αφήνεται από ηρεμία": "free_flight",
    "οριζόντια εκτόξευση": "projectile_launch",
    "πλάγια εκτόξευση": "projectile_launch",
    "εκτοξεύεται με γωνία": "projectile_launch",
    # ── Multi-body coupling ──
    "κινούνται μαζί": "constant_acceleration_shared",
    "με κοινή επιτάχυνση": "constant_acceleration_shared",
    "σε επαφή χωρίς ολίσθηση": "constant_acceleration_shared",
    # ── Motion type ──
    "ομαλή κίνηση": "uniform_velocity",
    "σταθερή ταχύτητα": "uniform_velocity",
    "σταθερή επιτάχυνση": "constant_acceleration",
}


# ----------------------------------------------------------------------
# Resolve helpers
# ----------------------------------------------------------------------
def resolve_rule_families_from_tags(tags: frozenset[str]) -> frozenset[str]:
    """Single-segment resolution: union(includes) − union(excludes).

    Unknown tags (not in `TAG_RULE_EFFECTS`) are silently skipped — Stage 2
    catches them upstream as `unknown_regime_tag` validation errors.
    """
    includes: set[str] = set()
    excludes: set[str] = set()
    for tag in tags:
        effect = TAG_RULE_EFFECTS.get(tag)
        if effect is None:
            continue
        includes |= effect.includes
        excludes |= effect.excludes
    return frozenset(includes - excludes)


def resolve_segment_rule_families(
    segment_regimes: list[SegmentRegime],
) -> dict[tuple[str, str], frozenset[str]]:
    """Per-segment resolution returning `{(from, to): families}`.

    Each segment's `excludes` apply ONLY to that segment's `includes` —
    no global merge. This is the v2 bug fix: v2's
    `resolve_rule_families_from_segments` applied excludes globally,
    silently suppressing friction on rough segments adjacent to smooth
    ones.
    """
    return {
        (seg.from_phase, seg.to_phase): resolve_rule_families_from_tags(frozenset(seg.tags))
        for seg in segment_regimes
    }


__all__ = [
    "KNOWN_REGIME_TAGS",
    "TAG_RULE_EFFECTS",
    "TagRuleEffect",
    "_BOOTSTRAP_KEYWORD_TAGS",
    "resolve_rule_families_from_tags",
    "resolve_segment_rule_families",
]
