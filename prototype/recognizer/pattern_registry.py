"""
Central registry of quantity synonyms and skill patterns.

Design:
- Quantity synonyms map alternative notations to canonical symbols
- Skill patterns are regex templates with {name} placeholders
- {name} placeholders expand to synonym alternation groups
- All other characters in pattern strings are literal regex
- Compiled patterns are cached for reuse

IMPORTANT notation rule:
- `u` is a synonym of initial velocity, never of final velocity
- student-written scalar `v`, `v0`, `s` are interpreted primarily as the
  horizontal canonical quantities `vx`, `vx0`, `x`
- vertical / gravity rules keep their own legacy symbols for now

Compatibility note:
- Horizontal kinematics formula matching now uses canonical
  `vx` / `vx0` / `x` variant identities internally
- Dedicated vertical throw/top-height formula matching now uses canonical
  `vy` / `vy0` / `h` / `g` variant identities internally
- Ordinary school scalar surface notation remains accepted for compatibility
- Scalar dynamics families now have recognizer coverage on their current
  canonical symbols (`w`, `N`, `f`, `Fnet_x`, `Fapp`, `mu`)
- Magnitude-oriented canonical symbols such as `v_mag` and `theta`
  remain registered for later steps
"""

from __future__ import annotations

import re

from prototype.physics_quantities import CANONICAL_QUANTITY_KEYS
from prototype.recognizer.models import QuantitySynonym, SkillPattern


# ---------------------------------------------------------------------------
# Quantity synonym definitions
# ---------------------------------------------------------------------------

QUANTITY_SYNONYMS: list[QuantitySynonym] = [
    QuantitySynonym(
        canonical="vx",
        synonyms=("vx", "v", "v_f", "v_Ï„ÎµÎ»"),
    ),
    QuantitySynonym(
        canonical="vx0",
        # CRITICAL: `u` maps to the initial-velocity group, never to final velocity
        synonyms=("vx0", "v0", "v_0", "vâ‚€", "v_i", "v_Î±ÏÏ‡", "u"),
    ),
    QuantitySynonym(
        canonical="vy",
        synonyms=("vy", "v", "v_f", "v_Ï„ÎµÎ»"),
    ),
    QuantitySynonym(
        canonical="vy0",
        synonyms=("vy0", "v0", "v_0", "vâ‚€", "v_i", "v_Î±ÏÏ‡", "u"),
    ),
    QuantitySynonym(
        canonical="a",
        synonyms=("a",),
    ),
    QuantitySynonym(
        canonical="t",
        synonyms=("t",),
    ),
    QuantitySynonym(
        canonical="x",
        synonyms=("x", "s", "d", "Δx", "Δs"),
    ),
    QuantitySynonym(
        canonical="v",
        synonyms=("v", "v_f", "v_Ï„ÎµÎ»"),
    ),
    QuantitySynonym(
        canonical="v0",
        synonyms=("v0", "v_0", "vâ‚€", "v_i", "v_Î±ÏÏ‡", "u"),
    ),
    QuantitySynonym(
        canonical="s",
        synonyms=("s", "d", "Δs"),
    ),
    QuantitySynonym(
        canonical="h",
        synonyms=("h", "s", "Î”h", "Î”s"),
    ),
    QuantitySynonym(
        canonical="g",
        synonyms=("g",),
    ),
    QuantitySynonym(
        canonical="m",
        synonyms=("m",),
    ),
    QuantitySynonym(
        canonical="mu",
        synonyms=("mu", "μ"),
    ),
    QuantitySynonym(
        canonical="Fapp",
        synonyms=("Fapp", "F_app"),
    ),
    QuantitySynonym(
        canonical="Fnet_x",
        synonyms=("Fnet_x", "Fnet", "F_net"),
    ),
    QuantitySynonym(
        canonical="f",
        synonyms=("f",),
    ),
    QuantitySynonym(
        canonical="w",
        synonyms=("w",),
    ),
    QuantitySynonym(
        canonical="N",
        synonyms=("N",),
    ),
]

# Additional canonical registrations exposed for parser/policy groundwork.
FUTURE_CANONICAL_SYNONYMS: tuple[QuantitySynonym, ...] = (
    QuantitySynonym(canonical="vx", synonyms=("vx",)),
    QuantitySynonym(canonical="vx0", synonyms=("vx0",)),
    QuantitySynonym(canonical="vy", synonyms=("vy", "v")),
    QuantitySynonym(canonical="vy0", synonyms=("vy0", "v0", "u")),
    QuantitySynonym(canonical="v_mag", synonyms=("v_mag",)),
    QuantitySynonym(canonical="x", synonyms=("x",)),
    QuantitySynonym(canonical="Fnet_x", synonyms=("Fnet_x", "Fnet", "F_net")),
    QuantitySynonym(canonical="theta", synonyms=("theta", "θ")),
)

REGISTERED_CANONICAL_SYMBOLS: frozenset[str] = frozenset(CANONICAL_QUANTITY_KEYS)

# Build lookup: canonical -> synonym list
_SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    qs.canonical: qs.synonyms for qs in QUANTITY_SYNONYMS
}
_CANONICAL_CANDIDATES_BY_SYNONYM_LOWER: dict[str, tuple[str, ...]] = {}
for quantity_synonym in QUANTITY_SYNONYMS:
    for synonym in quantity_synonym.synonyms:
        key = synonym.lower()
        existing = _CANONICAL_CANDIDATES_BY_SYNONYM_LOWER.get(key, ())
        if quantity_synonym.canonical not in existing:
            _CANONICAL_CANDIDATES_BY_SYNONYM_LOWER[key] = (
                *existing,
                quantity_synonym.canonical,
            )

_CANONICAL_BY_SYNONYM_LOWER: dict[str, str] = {
    synonym: candidates[0]
    for synonym, candidates in _CANONICAL_CANDIDATES_BY_SYNONYM_LOWER.items()
}


# ---------------------------------------------------------------------------
# Placeholder expansion
# ---------------------------------------------------------------------------

def _build_placeholder_regex(canonical: str) -> str:
    """Build a regex alternation for a canonical quantity's synonyms.

    Returns a non-capturing group like (?:v0|v_0|vâ‚€|v_i|v_Î±ÏÏ‡|u)
    Synonyms are sorted longest-first to ensure greedy matching.
    """
    syns = _SYNONYM_MAP.get(canonical)
    if not syns:
        return re.escape(canonical)
    sorted_syns = sorted(syns, key=len, reverse=True)
    escaped = [re.escape(s) for s in sorted_syns]
    return "(?:" + "|".join(escaped) + ")"


def expand_pattern(template: str) -> str:
    """Expand {name} placeholders in a regex template.

    Only {name} tokens are replaced. Everything else in the template
    is already valid regex and is kept as-is.

    Example:
        r"{v0}\\s*=\\s*{v}\\s*-\\s*{a}\\s*\\*\\s*{t}"
        â†’ "(?:v_Î±ÏÏ‡|v_0|vâ‚€|v_i|v0|u)\\s*=\\s*(?:v_Ï„ÎµÎ»|v_f|v)\\s*..."
    """
    parts = re.split(r"\{(\w+)\}", template)
    result_parts: list[str] = []
    for i, part in enumerate(parts):
        if i % 2 == 0:
            result_parts.append(part)
        else:
            result_parts.append(_build_placeholder_regex(part))
    return "".join(result_parts)


# ---------------------------------------------------------------------------
# Compiled pattern cache
# ---------------------------------------------------------------------------

_compiled_cache: dict[str, list[re.Pattern]] = {}


def _compile_patterns(pattern: SkillPattern) -> list[re.Pattern]:
    """Compile and cache regex patterns for a SkillPattern."""
    if pattern.variant_id in _compiled_cache:
        return _compiled_cache[pattern.variant_id]

    compiled = []
    for tmpl in pattern.patterns:
        expanded = expand_pattern(tmpl)
        regex = re.compile("^" + expanded + "$", re.IGNORECASE)
        compiled.append(regex)

    _compiled_cache[pattern.variant_id] = compiled
    return compiled


# ---------------------------------------------------------------------------
# Shorthand for flexible whitespace in patterns
# ---------------------------------------------------------------------------
# Patterns are written as regex. Use W between tokens for optional whitespace.
W = r"\s*"

# Helper: half coefficient Â½ or 0.5 or 1/2, with optional surrounding parens
HALF = r"(?:\(?\s*(?:1/2|0\.5|Â½)\s*\)?)"


# ---------------------------------------------------------------------------
# Skill pattern definitions
# ---------------------------------------------------------------------------
# Each pattern maps to an exact SkillVariant.id from skill_rules.py.
# Patterns are proper regex with {name} as the only shorthand.
# W = \s* for flexible whitespace between tokens.
# ---------------------------------------------------------------------------

SKILL_PATTERNS: list[SkillPattern] = [
    # -----------------------------------------------------------------------
    # Family 1: kinematics.velocity â€” vx = vx0 + aÂ·t
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_vel_solve_vx",
        skill_code="kinematics.velocity",
        produced="vx",
        canonical_form="vx = vx0 + a*t",
        patterns=(
            rf"{{vx}}{W}={W}{{vx0}}{W}\+{W}{{a}}{W}\*{W}{{t}}",
            rf"{{vx}}{W}={W}{{vx0}}{W}\+{W}{{t}}{W}\*{W}{{a}}",
            rf"{{vx}}{W}={W}{{a}}{W}\*{W}{{t}}{W}\+{W}{{vx0}}",
            rf"{{vx}}{W}={W}{{t}}{W}\*{W}{{a}}{W}\+{W}{{vx0}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_solve_vx0",
        skill_code="kinematics.velocity",
        produced="vx0",
        canonical_form="vx0 = vx - a*t",
        patterns=(
            rf"{{vx0}}{W}={W}{{vx}}{W}-{W}{{a}}{W}\*{W}{{t}}",
            rf"{{vx0}}{W}={W}{{vx}}{W}-{W}{{t}}{W}\*{W}{{a}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_solve_a",
        skill_code="kinematics.velocity",
        produced="a",
        canonical_form="a = (vx - vx0) / t",
        patterns=(
            rf"{{a}}{W}={W}\({W}{{vx}}{W}-{W}{{vx0}}{W}\){W}/{W}{{t}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_solve_t",
        skill_code="kinematics.velocity",
        produced="t",
        canonical_form="t = (vx - vx0) / a",
        patterns=(
            rf"{{t}}{W}={W}\({W}{{vx}}{W}-{W}{{vx0}}{W}\){W}/{W}{{a}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 2: kinematics.displacement â€” x = vx0Â·t + Â½Â·aÂ·tÂ²
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_disp_solve_x",
        skill_code="kinematics.displacement",
        produced="x",
        canonical_form="x = vx0*t + (1/2)*a*t^2",
        patterns=(
            rf"{{x}}{W}={W}{{vx0}}{W}\*{W}{{t}}{W}\+{W}{HALF}{W}\*{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2",
            rf"{{x}}{W}={W}{{vx0}}{W}\*{W}{{t}}{W}\+{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2{W}/{W}2",
            rf"{{x}}{W}={W}{{vx0}}{W}\*{W}{{t}}{W}\+{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2{W}\*{W}{HALF}",
        ),
    ),
    SkillPattern(
        variant_id="kin_disp_solve_vx0",
        skill_code="kinematics.displacement",
        produced="vx0",
        canonical_form="vx0 = (x - (1/2)*a*t^2) / t",
        patterns=(
            rf"{{vx0}}{W}={W}\({W}{{x}}{W}-{W}{HALF}{W}\*{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2{W}\){W}/{W}{{t}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_disp_solve_a",
        skill_code="kinematics.displacement",
        produced="a",
        canonical_form="a = 2*(x - vx0*t) / t^2",
        patterns=(
            rf"{{a}}{W}={W}2{W}\*{W}\({W}{{x}}{W}-{W}{{vx0}}{W}\*{W}{{t}}{W}\){W}/{W}{{t}}{W}\^{W}2",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 3: kinematics.v_squared â€” vxÂ² = vx0Â² + 2Â·aÂ·x
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_vsq_solve_vx",
        skill_code="kinematics.v_squared",
        produced="vx",
        canonical_form="vx = sqrt(vx0^2 + 2*a*x)",
        patterns=(
            rf"{{vx}}{W}={W}sqrt{W}\({W}{{vx0}}{W}\^{W}2{W}\+{W}2{W}\*{W}{{a}}{W}\*{W}{{x}}{W}\)",
            rf"{{vx}}{W}={W}sqrt{W}\({W}{{vx0}}{W}\^{W}2{W}\+{W}2{W}\*{W}{{x}}{W}\*{W}{{a}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_solve_vx0",
        skill_code="kinematics.v_squared",
        produced="vx0",
        canonical_form="vx0 = sqrt(vx^2 - 2*a*x)",
        patterns=(
            rf"{{vx0}}{W}={W}sqrt{W}\({W}{{vx}}{W}\^{W}2{W}-{W}2{W}\*{W}{{a}}{W}\*{W}{{x}}{W}\)",
            rf"{{vx0}}{W}={W}sqrt{W}\({W}{{vx}}{W}\^{W}2{W}-{W}2{W}\*{W}{{x}}{W}\*{W}{{a}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_solve_a",
        skill_code="kinematics.v_squared",
        produced="a",
        canonical_form="a = (vx^2 - vx0^2) / (2*x)",
        patterns=(
            rf"{{a}}{W}={W}\({W}{{vx}}{W}\^{W}2{W}-{W}{{vx0}}{W}\^{W}2{W}\){W}/{W}\({W}2{W}\*{W}{{x}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_solve_x",
        skill_code="kinematics.v_squared",
        produced="x",
        canonical_form="x = (vx^2 - vx0^2) / (2*a)",
        patterns=(
            rf"{{x}}{W}={W}\({W}{{vx}}{W}\^{W}2{W}-{W}{{vx0}}{W}\^{W}2{W}\){W}/{W}\({W}2{W}\*{W}{{a}}{W}\)",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 4: kinematics.avg_velocity â€” x = ((vx0 + vx) / 2) Â· t
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_avg_solve_x",
        skill_code="kinematics.avg_velocity",
        produced="x",
        canonical_form="x = ((vx0 + vx) / 2) * t",
        patterns=(
            rf"{{x}}{W}={W}\({W}\({W}{{vx0}}{W}\+{W}{{vx}}{W}\){W}/{W}2{W}\){W}\*{W}{{t}}",
            rf"{{x}}{W}={W}\({W}{{vx0}}{W}\+{W}{{vx}}{W}\){W}\*{W}{{t}}{W}/{W}2",
            rf"{{x}}{W}={W}\({W}\({W}{{vx}}{W}\+{W}{{vx0}}{W}\){W}/{W}2{W}\){W}\*{W}{{t}}",
            rf"{{x}}{W}={W}\({W}{{vx}}{W}\+{W}{{vx0}}{W}\){W}\*{W}{{t}}{W}/{W}2",
        ),
    ),
    SkillPattern(
        variant_id="kin_avg_solve_vx0",
        skill_code="kinematics.avg_velocity",
        produced="vx0",
        canonical_form="vx0 = 2*x/t - vx",
        patterns=(
            rf"{{vx0}}{W}={W}2{W}\*{W}{{x}}{W}/{W}{{t}}{W}-{W}{{vx}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_avg_solve_vx",
        skill_code="kinematics.avg_velocity",
        produced="vx",
        canonical_form="vx = 2*x/t - vx0",
        patterns=(
            rf"{{vx}}{W}={W}2{W}\*{W}{{x}}{W}/{W}{{t}}{W}-{W}{{vx0}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_avg_solve_t",
        skill_code="kinematics.avg_velocity",
        produced="t",
        canonical_form="t = 2*x / (vx0 + vx)",
        patterns=(
            rf"{{t}}{W}={W}2{W}\*{W}{{x}}{W}/{W}\({W}{{vx0}}{W}\+{W}{{vx}}{W}\)",
            rf"{{t}}{W}={W}2{W}\*{W}{{x}}{W}/{W}\({W}{{vx}}{W}\+{W}{{vx0}}{W}\)",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 5: kinematics.vertical_velocity â€” vy = vy0 - gÂ·t
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_vel_y_solve_vy",
        skill_code="kinematics.vertical_velocity",
        produced="vy",
        canonical_form="vy = vy0 - g*t",
        patterns=(
            rf"{{vy}}{W}={W}{{vy0}}{W}-{W}{{g}}{W}\*{W}{{t}}",
            rf"{{vy}}{W}={W}{{vy0}}{W}-{W}{{t}}{W}\*{W}{{g}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_y_solve_vy0",
        skill_code="kinematics.vertical_velocity",
        produced="vy0",
        canonical_form="vy0 = vy + g*t",
        patterns=(
            rf"{{vy0}}{W}={W}{{vy}}{W}\+{W}{{g}}{W}\*{W}{{t}}",
            rf"{{vy0}}{W}={W}{{vy}}{W}\+{W}{{t}}{W}\*{W}{{g}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_y_solve_g",
        skill_code="kinematics.vertical_velocity",
        produced="g",
        canonical_form="g = (vy0 - vy) / t",
        patterns=(
            rf"{{g}}{W}={W}\({W}{{vy0}}{W}-{W}{{vy}}{W}\){W}/{W}{{t}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_y_solve_t",
        skill_code="kinematics.vertical_velocity",
        produced="t",
        canonical_form="t = (vy0 - vy) / g",
        patterns=(
            rf"{{t}}{W}={W}\({W}{{vy0}}{W}-{W}{{vy}}{W}\){W}/{W}{{g}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 6: kinematics.vertical_displacement â€” h = vy0Â·t - Â½Â·gÂ·tÂ²
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_disp_y_solve_h",
        skill_code="kinematics.vertical_displacement",
        produced="h",
        canonical_form="h = vy0*t - (1/2)*g*t^2",
        patterns=(
            rf"{{h}}{W}={W}{{vy0}}{W}\*{W}{{t}}{W}-{W}{HALF}{W}\*{W}{{g}}{W}\*{W}{{t}}{W}\^{W}2",
            rf"{{h}}{W}={W}{{vy0}}{W}\*{W}{{t}}{W}-{W}{{g}}{W}\*{W}{{t}}{W}\^{W}2{W}/{W}2",
            rf"{{h}}{W}={W}{{vy0}}{W}\*{W}{{t}}{W}-{W}{{g}}{W}\*{W}{{t}}{W}\^{W}2{W}\*{W}{HALF}",
        ),
    ),
    SkillPattern(
        variant_id="kin_disp_y_solve_vy0",
        skill_code="kinematics.vertical_displacement",
        produced="vy0",
        canonical_form="vy0 = (h + (1/2)*g*t^2) / t",
        patterns=(
            rf"{{vy0}}{W}={W}\({W}{{h}}{W}\+{W}{HALF}{W}\*{W}{{g}}{W}\*{W}{{t}}{W}\^{W}2{W}\){W}/{W}{{t}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_disp_y_solve_g",
        skill_code="kinematics.vertical_displacement",
        produced="g",
        canonical_form="g = 2*(vy0*t - h) / t^2",
        patterns=(
            rf"{{g}}{W}={W}2{W}\*{W}\({W}{{vy0}}{W}\*{W}{{t}}{W}-{W}{{h}}{W}\){W}/{W}{{t}}{W}\^{W}2",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 7: kinematics.vertical_v_squared â€” vyÂ² = vy0Â² - 2Â·gÂ·h
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_vsq_y_solve_vy",
        skill_code="kinematics.vertical_v_squared",
        produced="vy",
        canonical_form="vy = sqrt(vy0^2 - 2*g*h)",
        patterns=(
            rf"{{vy}}{W}={W}sqrt{W}\({W}{{vy0}}{W}\^{W}2{W}-{W}2{W}\*{W}{{g}}{W}\*{W}{{h}}{W}\)",
            rf"{{vy}}{W}={W}sqrt{W}\({W}{{vy0}}{W}\^{W}2{W}-{W}2{W}\*{W}{{h}}{W}\*{W}{{g}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_y_solve_vy0",
        skill_code="kinematics.vertical_v_squared",
        produced="vy0",
        canonical_form="vy0 = sqrt(vy^2 + 2*g*h)",
        patterns=(
            rf"{{vy0}}{W}={W}sqrt{W}\({W}{{vy}}{W}\^{W}2{W}\+{W}2{W}\*{W}{{g}}{W}\*{W}{{h}}{W}\)",
            rf"{{vy0}}{W}={W}sqrt{W}\({W}{{vy}}{W}\^{W}2{W}\+{W}2{W}\*{W}{{h}}{W}\*{W}{{g}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_y_solve_g",
        skill_code="kinematics.vertical_v_squared",
        produced="g",
        canonical_form="g = (vy0^2 - vy^2) / (2*h)",
        patterns=(
            rf"{{g}}{W}={W}\({W}{{vy0}}{W}\^{W}2{W}-{W}{{vy}}{W}\^{W}2{W}\){W}/{W}\({W}2{W}\*{W}{{h}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_y_solve_h",
        skill_code="kinematics.vertical_v_squared",
        produced="h",
        canonical_form="h = (vy0^2 - vy^2) / (2*g)",
        patterns=(
            rf"{{h}}{W}={W}\({W}{{vy0}}{W}\^{W}2{W}-{W}{{vy}}{W}\^{W}2{W}\){W}/{W}\({W}2{W}\*{W}{{g}}{W}\)",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 8: energy.kinetic_potential â€” Â½Â·vy0Â² = gÂ·h  (m cancels)
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="energy_kp_solve_h",
        skill_code="energy.kinetic_potential",
        produced="h",
        canonical_form="h = vy0^2 / (2*g)",
        patterns=(
            rf"{{h}}{W}={W}{{vy0}}{W}\^{W}2{W}/{W}\({W}2{W}\*{W}{{g}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="energy_kp_solve_v0",
        skill_code="energy.kinetic_potential",
        produced="vy0",
        canonical_form="vy0 = sqrt(2*g*h)",
        patterns=(
            rf"{{vy0}}{W}={W}sqrt{W}\({W}2{W}\*{W}{{g}}{W}\*{W}{{h}}{W}\)",
            rf"{{vy0}}{W}={W}sqrt{W}\({W}2{W}\*{W}{{h}}{W}\*{W}{{g}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="energy_kp_solve_g",
        skill_code="energy.kinetic_potential",
        produced="g",
        canonical_form="g = vy0^2 / (2*h)",
        patterns=(
            rf"{{g}}{W}={W}{{vy0}}{W}\^{W}2{W}/{W}\({W}2{W}\*{W}{{h}}{W}\)",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 6: dynamics.newton2 -- Fnet_x = m*a
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="dyn_n2_solve_Fnet",
        skill_code="dynamics.newton2",
        produced="Fnet_x",
        canonical_form="Fnet_x = m*a",
        patterns=(
            rf"{{Fnet_x}}{W}={W}{{m}}{W}(?:\*{W})?{{a}}",
            rf"{{Fnet_x}}{W}={W}{{a}}{W}(?:\*{W})?{{m}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_n2_solve_m",
        skill_code="dynamics.newton2",
        produced="m",
        canonical_form="m = Fnet_x / a",
        patterns=(
            rf"{{m}}{W}={W}{{Fnet_x}}{W}/{W}{{a}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_n2_solve_a",
        skill_code="dynamics.newton2",
        produced="a",
        canonical_form="a = Fnet_x / m",
        patterns=(
            rf"{{a}}{W}={W}{{Fnet_x}}{W}/{W}{{m}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 7: dynamics.weight -- w = m*g
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="dyn_weight_solve_w",
        skill_code="dynamics.weight",
        produced="w",
        canonical_form="w = m*g",
        patterns=(
            rf"{{w}}{W}={W}{{m}}{W}(?:\*{W})?{{g}}",
            rf"{{w}}{W}={W}{{g}}{W}(?:\*{W})?{{m}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_weight_solve_m",
        skill_code="dynamics.weight",
        produced="m",
        canonical_form="m = w / g",
        patterns=(
            rf"{{m}}{W}={W}{{w}}{W}/{W}{{g}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_weight_solve_g",
        skill_code="dynamics.weight",
        produced="g",
        canonical_form="g = w / m",
        patterns=(
            rf"{{g}}{W}={W}{{w}}{W}/{W}{{m}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 8: dynamics.normal_horizontal -- N = w
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="dyn_normal_solve_N",
        skill_code="dynamics.normal_horizontal",
        produced="N",
        canonical_form="N = w",
        patterns=(
            rf"{{N}}{W}={W}{{w}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_normal_solve_w",
        skill_code="dynamics.normal_horizontal",
        produced="w",
        canonical_form="w = N",
        patterns=(
            rf"{{w}}{W}={W}{{N}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 9: dynamics.friction -- f = mu*N
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="dyn_friction_solve_f",
        skill_code="dynamics.friction",
        produced="f",
        canonical_form="f = mu*N",
        patterns=(
            rf"{{f}}{W}={W}{{mu}}{W}(?:\*{W})?{{N}}",
            rf"{{f}}{W}={W}{{N}}{W}(?:\*{W})?{{mu}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_friction_solve_mu",
        skill_code="dynamics.friction",
        produced="mu",
        canonical_form="mu = f / N",
        patterns=(
            rf"{{mu}}{W}={W}{{f}}{W}/{W}{{N}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_friction_solve_N",
        skill_code="dynamics.friction",
        produced="N",
        canonical_form="N = f / mu",
        patterns=(
            rf"{{N}}{W}={W}{{f}}{W}/{W}{{mu}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 10: dynamics.net_force_horizontal -- Fnet_x = Fapp - f
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="dyn_netf_solve_Fnet",
        skill_code="dynamics.net_force_horizontal",
        produced="Fnet_x",
        canonical_form="Fnet_x = Fapp - f",
        patterns=(
            rf"{{Fnet_x}}{W}={W}{{Fapp}}{W}-{W}{{f}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_netf_solve_Fapp",
        skill_code="dynamics.net_force_horizontal",
        produced="Fapp",
        canonical_form="Fapp = Fnet_x + f",
        patterns=(
            rf"{{Fapp}}{W}={W}{{Fnet_x}}{W}\+{W}{{f}}",
            rf"{{Fapp}}{W}={W}{{f}}{W}\+{W}{{Fnet_x}}",
        ),
    ),
    SkillPattern(
        variant_id="dyn_netf_solve_f",
        skill_code="dynamics.net_force_horizontal",
        produced="f",
        canonical_form="f = Fapp - Fnet_x",
        patterns=(
            rf"{{f}}{W}={W}{{Fapp}}{W}-{W}{{Fnet_x}}",
        ),
    ),
]


# ---------------------------------------------------------------------------
# Registry access
# ---------------------------------------------------------------------------

def get_all_patterns() -> list[SkillPattern]:
    """Return all registered skill patterns."""
    return list(SKILL_PATTERNS)


def get_compiled_patterns() -> list[tuple[SkillPattern, list[re.Pattern]]]:
    """Return all patterns with their compiled regexes."""
    result = []
    for sp in SKILL_PATTERNS:
        compiled = _compile_patterns(sp)
        result.append((sp, compiled))
    return result


def get_synonym_map() -> dict[str, tuple[str, ...]]:
    """Return the active matcher canonical â†’ synonyms mapping."""
    return dict(_SYNONYM_MAP)


def canonicalize_quantity_symbol(symbol: str) -> str | None:
    """Map one student-written quantity token to its active canonical symbol."""

    return _CANONICAL_BY_SYNONYM_LOWER.get(symbol.lower())


def get_quantity_symbol_candidates(symbol: str) -> tuple[str, ...]:
    """Return deterministic canonical candidates for one surface quantity token."""

    return _CANONICAL_CANDIDATES_BY_SYNONYM_LOWER.get(symbol.lower(), ())


def get_future_canonical_synonym_map() -> dict[str, tuple[str, ...]]:
    """Return future-facing canonical symbol registrations for later steps."""

    return {
        qs.canonical: qs.synonyms for qs in FUTURE_CANONICAL_SYNONYMS
    }


def get_registered_canonical_symbols() -> frozenset[str]:
    """Return the recognizer's policy-level canonical quantity set."""

    return REGISTERED_CANONICAL_SYMBOLS


def clear_cache() -> None:
    """Clear the compiled pattern cache (useful for testing)."""
    _compiled_cache.clear()
