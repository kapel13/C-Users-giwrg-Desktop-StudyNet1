"""
Small symbolic-first canonical rule registry for parser-based student formula matching.

This module intentionally covers only a narrow subset for the current parser
matching pass:
- kinematics.velocity
- kinematics.displacement
- dynamics.newton2

The matcher uses family-level relation equivalence first, then applies an
explicit target-isolation rule to decide whether a specific variant id can be
claimed safely.
"""

from __future__ import annotations

from dataclasses import dataclass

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
        relation=_build_relation("v = v0 + a*t"),
        variants=(
            CanonicalVariantTarget("kin_vel_solve_v", "v"),
            CanonicalVariantTarget("kin_vel_solve_v0", "v0"),
            CanonicalVariantTarget("kin_vel_solve_a", "a"),
            CanonicalVariantTarget("kin_vel_solve_t", "t"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="kinematics.displacement",
        relation=_build_relation("s = v0*t + 0.5*a*t^2"),
        variants=(
            CanonicalVariantTarget("kin_disp_solve_s", "s"),
            CanonicalVariantTarget("kin_disp_solve_v0", "v0"),
            CanonicalVariantTarget("kin_disp_solve_a", "a"),
        ),
    ),
    CanonicalRuleFamily(
        skill_code="dynamics.newton2",
        relation=_build_relation("Fnet = m*a"),
        variants=(
            CanonicalVariantTarget("dyn_n2_solve_Fnet", "Fnet"),
            CanonicalVariantTarget("dyn_n2_solve_m", "m"),
            CanonicalVariantTarget("dyn_n2_solve_a", "a"),
        ),
    ),
)


def get_parser_canonical_rule_families() -> tuple[CanonicalRuleFamily, ...]:
    """Return the narrow parser-based family registry."""

    return PARSER_CANONICAL_RULE_FAMILIES
