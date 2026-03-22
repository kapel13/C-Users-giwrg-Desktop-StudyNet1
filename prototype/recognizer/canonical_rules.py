"""
Small symbolic-first canonical rule registry for parser-based student formula matching.

This module intentionally covers only a narrow subset for the current parser
matching pass:
- kinematics.velocity
- kinematics.displacement
- kinematics.vertical_velocity
- kinematics.vertical_displacement
- kinematics.vertical_v_squared
- energy.kinetic_potential
- dynamics.newton2
- dynamics.weight
- dynamics.normal_horizontal
- dynamics.friction
- dynamics.net_force_horizontal

The matcher uses family-level relation equivalence first, then applies an
explicit target-isolation rule to decide whether a specific variant id can be
claimed safely.

Parser/policy note:
- The parser now knows about future canonical symbols such as vx, vy, v_mag,
  x, and theta at the registry level
- Horizontal kinematics families below now use canonical vx / vx0 / x
- Ordinary scalar surface notation is still accepted upstream and parsed into
  those canonical horizontal relations
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype.physics_quantities import CANONICAL_QUANTITY_KEYS
from prototype.recognizer.parser import parse_equation_line


@dataclass(frozen=True)
class CanonicalRelationForm:
    surface_form: str
    lhs_text: str
    parsed_equation: str
    canonical_equation: str


@dataclass(frozen=True)
class CanonicalVariantTarget:
    variant_id: str
    produced: str


@dataclass(frozen=True)
class CanonicalRuleFamily:
    skill_code: str
    relation: CanonicalRelationForm
    variants: tuple[CanonicalVariantTarget, ...]


PARSER_REGISTERED_CANONICAL_SYMBOLS: frozenset[str] = frozenset(
    CANONICAL_QUANTITY_KEYS
)


def _build_relation(surface_form: str) -> CanonicalRelationForm:
    parsed = parse_equation_line(surface_form)
    if (
        not parsed.parsed_ok
        or parsed.parsed_equation is None
        or parsed.canonical_equation is None
        or parsed.lhs_text is None
    ):
        raise ValueError(f"Invalid canonical relation form: {surface_form}")

    return CanonicalRelationForm(
        surface_form=surface_form,
        lhs_text=parsed.lhs_text,
        parsed_equation=parsed.parsed_equation,
        canonical_equation=parsed.canonical_equation,
    )


PARSER_CANONICAL_RULE_FAMILIES: tuple[CanonicalRuleFamily, ...] = (
    CanonicalRuleFamily(
        skill_code="kinematics.velocity",
        relation=_build_relation("vx = vx0 + a*t"),
        variants=(
            CanonicalVariantTarget("kin_vel_solve_vx", "vx"),
            CanonicalVariantTarget("kin_vel_solve_vx0", "vx0"),
            CanonicalVariantTarget("kin_vel_solve_a", "a"),
            CanonicalVariantTarget("kin_vel_solve_t", "t"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="kinematics.displacement",
        relation=_build_relation("x = vx0*t + 0.5*a*t^2"),
        variants=(
            CanonicalVariantTarget("kin_disp_solve_x", "x"),
            CanonicalVariantTarget("kin_disp_solve_vx0", "vx0"),
            CanonicalVariantTarget("kin_disp_solve_a", "a"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="kinematics.vertical_velocity",
        relation=_build_relation("vy = vy0 - g*t"),
        variants=(
            CanonicalVariantTarget("kin_vel_y_solve_vy", "vy"),
            CanonicalVariantTarget("kin_vel_y_solve_vy0", "vy0"),
            CanonicalVariantTarget("kin_vel_y_solve_g", "g"),
            CanonicalVariantTarget("kin_vel_y_solve_t", "t"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="kinematics.vertical_displacement",
        relation=_build_relation("h = vy0*t - 0.5*g*t^2"),
        variants=(
            CanonicalVariantTarget("kin_disp_y_solve_h", "h"),
            CanonicalVariantTarget("kin_disp_y_solve_vy0", "vy0"),
            CanonicalVariantTarget("kin_disp_y_solve_g", "g"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="kinematics.vertical_v_squared",
        relation=_build_relation("vy^2 = vy0^2 - 2*g*h"),
        variants=(
            CanonicalVariantTarget("kin_vsq_y_solve_vy", "vy"),
            CanonicalVariantTarget("kin_vsq_y_solve_vy0", "vy0"),
            CanonicalVariantTarget("kin_vsq_y_solve_g", "g"),
            CanonicalVariantTarget("kin_vsq_y_solve_h", "h"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="energy.kinetic_potential",
        relation=_build_relation("h = vy0^2 / (2*g)"),
        variants=(
            CanonicalVariantTarget("energy_kp_solve_h", "h"),
            CanonicalVariantTarget("energy_kp_solve_v0", "vy0"),
            CanonicalVariantTarget("energy_kp_solve_g", "g"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="dynamics.newton2",
        relation=_build_relation("Fnet_x = m*a"),
        variants=(
            CanonicalVariantTarget("dyn_n2_solve_Fnet", "Fnet_x"),
            CanonicalVariantTarget("dyn_n2_solve_m", "m"),
            CanonicalVariantTarget("dyn_n2_solve_a", "a"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="dynamics.weight",
        relation=_build_relation("w = m*g"),
        variants=(
            CanonicalVariantTarget("dyn_weight_solve_w", "w"),
            CanonicalVariantTarget("dyn_weight_solve_m", "m"),
            CanonicalVariantTarget("dyn_weight_solve_g", "g"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="dynamics.normal_horizontal",
        relation=_build_relation("N = w"),
        variants=(
            CanonicalVariantTarget("dyn_normal_solve_N", "N"),
            CanonicalVariantTarget("dyn_normal_solve_w", "w"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="dynamics.friction",
        relation=_build_relation("f = mu*N"),
        variants=(
            CanonicalVariantTarget("dyn_friction_solve_f", "f"),
            CanonicalVariantTarget("dyn_friction_solve_mu", "mu"),
            CanonicalVariantTarget("dyn_friction_solve_N", "N"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="dynamics.net_force_horizontal",
        relation=_build_relation("Fnet_x = Fapp - f"),
        variants=(
            CanonicalVariantTarget("dyn_netf_solve_Fnet", "Fnet_x"),
            CanonicalVariantTarget("dyn_netf_solve_Fapp", "Fapp"),
            CanonicalVariantTarget("dyn_netf_solve_f", "f"),
        ),
    ),
)


def get_parser_canonical_rule_families() -> tuple[CanonicalRuleFamily, ...]:
    """Return the narrow parser-based family registry."""

    return PARSER_CANONICAL_RULE_FAMILIES


def get_parser_registered_canonical_symbols() -> frozenset[str]:
    """Return canonical symbols known at parser/policy level."""

    return PARSER_REGISTERED_CANONICAL_SYMBOLS
