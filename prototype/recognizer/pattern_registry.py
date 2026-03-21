"""
Central registry of quantity synonyms and skill patterns.

Design:
- Quantity synonyms map alternative notations to canonical symbols
- Skill patterns are regex templates with {name} placeholders
- {name} placeholders expand to synonym alternation groups
- All other characters in pattern strings are literal regex
- Compiled patterns are cached for reuse

IMPORTANT notation rule:
- `u` is a synonym of `v0` (initial velocity), NOT of `v` (final velocity)
- `v0`, `v_0`, `vâ‚€`, `v_i`, `v_Î±ÏÏ‡`, `u` â†’ canonical `v0`
- `v`, `v_f`, `v_Ï„ÎµÎ»` â†’ canonical `v`
"""

from __future__ import annotations

import re

from prototype.recognizer.models import QuantitySynonym, SkillPattern


# ---------------------------------------------------------------------------
# Quantity synonym definitions
# ---------------------------------------------------------------------------

QUANTITY_SYNONYMS: list[QuantitySynonym] = [
    QuantitySynonym(
        canonical="v",
        synonyms=("v", "v_f", "v_Ï„ÎµÎ»"),
    ),
    QuantitySynonym(
        canonical="v0",
        # CRITICAL: `u` maps to v0 (initial velocity), NOT to v
        synonyms=("v0", "v_0", "vâ‚€", "v_i", "v_Î±ÏÏ‡", "u"),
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
        canonical="s",
        synonyms=("s", "x", "d", "Δx", "Δs"),
    ),
    QuantitySynonym(
        canonical="h",
        synonyms=("h",),
    ),
    QuantitySynonym(
        canonical="g",
        synonyms=("g",),
    ),
]

# Build lookup: canonical -> synonym list
_SYNONYM_MAP: dict[str, tuple[str, ...]] = {
    qs.canonical: qs.synonyms for qs in QUANTITY_SYNONYMS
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
    # Family 1: kinematics.velocity â€” v = vâ‚€ + aÂ·t
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_vel_solve_v",
        skill_code="kinematics.velocity",
        produced="v",
        canonical_form="v = v0 + a*t",
        patterns=(
            rf"{{v}}{W}={W}{{v0}}{W}\+{W}{{a}}{W}\*{W}{{t}}",
            rf"{{v}}{W}={W}{{v0}}{W}\+{W}{{t}}{W}\*{W}{{a}}",
            rf"{{v}}{W}={W}{{a}}{W}\*{W}{{t}}{W}\+{W}{{v0}}",
            rf"{{v}}{W}={W}{{t}}{W}\*{W}{{a}}{W}\+{W}{{v0}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_solve_v0",
        skill_code="kinematics.velocity",
        produced="v0",
        canonical_form="v0 = v - a*t",
        patterns=(
            rf"{{v0}}{W}={W}{{v}}{W}-{W}{{a}}{W}\*{W}{{t}}",
            rf"{{v0}}{W}={W}{{v}}{W}-{W}{{t}}{W}\*{W}{{a}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_solve_a",
        skill_code="kinematics.velocity",
        produced="a",
        canonical_form="a = (v - v0) / t",
        patterns=(
            rf"{{a}}{W}={W}\({W}{{v}}{W}-{W}{{v0}}{W}\){W}/{W}{{t}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_vel_solve_t",
        skill_code="kinematics.velocity",
        produced="t",
        canonical_form="t = (v - v0) / a",
        patterns=(
            rf"{{t}}{W}={W}\({W}{{v}}{W}-{W}{{v0}}{W}\){W}/{W}{{a}}",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 2: kinematics.displacement â€” s = vâ‚€Â·t + Â½Â·aÂ·tÂ²
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_disp_solve_s",
        skill_code="kinematics.displacement",
        produced="s",
        canonical_form="s = v0*t + (1/2)*a*t^2",
        patterns=(
            rf"{{s}}{W}={W}{{v0}}{W}\*{W}{{t}}{W}\+{W}{HALF}{W}\*{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2",
            rf"{{s}}{W}={W}{{v0}}{W}\*{W}{{t}}{W}\+{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2{W}/{W}2",
            rf"{{s}}{W}={W}{{v0}}{W}\*{W}{{t}}{W}\+{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2{W}\*{W}{HALF}",
        ),
    ),
    SkillPattern(
        variant_id="kin_disp_solve_v0",
        skill_code="kinematics.displacement",
        produced="v0",
        canonical_form="v0 = (s - (1/2)*a*t^2) / t",
        patterns=(
            rf"{{v0}}{W}={W}\({W}{{s}}{W}-{W}{HALF}{W}\*{W}{{a}}{W}\*{W}{{t}}{W}\^{W}2{W}\){W}/{W}{{t}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_disp_solve_a",
        skill_code="kinematics.displacement",
        produced="a",
        canonical_form="a = 2*(s - v0*t) / t^2",
        patterns=(
            rf"{{a}}{W}={W}2{W}\*{W}\({W}{{s}}{W}-{W}{{v0}}{W}\*{W}{{t}}{W}\){W}/{W}{{t}}{W}\^{W}2",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 3: kinematics.v_squared â€” vÂ² = vâ‚€Â² + 2Â·aÂ·s
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_vsq_solve_v",
        skill_code="kinematics.v_squared",
        produced="v",
        canonical_form="v = sqrt(v0^2 + 2*a*s)",
        patterns=(
            rf"{{v}}{W}={W}sqrt{W}\({W}{{v0}}{W}\^{W}2{W}\+{W}2{W}\*{W}{{a}}{W}\*{W}{{s}}{W}\)",
            rf"{{v}}{W}={W}sqrt{W}\({W}{{v0}}{W}\^{W}2{W}\+{W}2{W}\*{W}{{s}}{W}\*{W}{{a}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_solve_v0",
        skill_code="kinematics.v_squared",
        produced="v0",
        canonical_form="v0 = sqrt(v^2 - 2*a*s)",
        patterns=(
            rf"{{v0}}{W}={W}sqrt{W}\({W}{{v}}{W}\^{W}2{W}-{W}2{W}\*{W}{{a}}{W}\*{W}{{s}}{W}\)",
            rf"{{v0}}{W}={W}sqrt{W}\({W}{{v}}{W}\^{W}2{W}-{W}2{W}\*{W}{{s}}{W}\*{W}{{a}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_solve_a",
        skill_code="kinematics.v_squared",
        produced="a",
        canonical_form="a = (v^2 - v0^2) / (2*s)",
        patterns=(
            rf"{{a}}{W}={W}\({W}{{v}}{W}\^{W}2{W}-{W}{{v0}}{W}\^{W}2{W}\){W}/{W}\({W}2{W}\*{W}{{s}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="kin_vsq_solve_s",
        skill_code="kinematics.v_squared",
        produced="s",
        canonical_form="s = (v^2 - v0^2) / (2*a)",
        patterns=(
            rf"{{s}}{W}={W}\({W}{{v}}{W}\^{W}2{W}-{W}{{v0}}{W}\^{W}2{W}\){W}/{W}\({W}2{W}\*{W}{{a}}{W}\)",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 4: kinematics.avg_velocity â€” s = ((vâ‚€ + v) / 2) Â· t
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="kin_avg_solve_s",
        skill_code="kinematics.avg_velocity",
        produced="s",
        canonical_form="s = ((v0 + v) / 2) * t",
        patterns=(
            rf"{{s}}{W}={W}\({W}\({W}{{v0}}{W}\+{W}{{v}}{W}\){W}/{W}2{W}\){W}\*{W}{{t}}",
            rf"{{s}}{W}={W}\({W}{{v0}}{W}\+{W}{{v}}{W}\){W}\*{W}{{t}}{W}/{W}2",
            rf"{{s}}{W}={W}\({W}\({W}{{v}}{W}\+{W}{{v0}}{W}\){W}/{W}2{W}\){W}\*{W}{{t}}",
            rf"{{s}}{W}={W}\({W}{{v}}{W}\+{W}{{v0}}{W}\){W}\*{W}{{t}}{W}/{W}2",
        ),
    ),
    SkillPattern(
        variant_id="kin_avg_solve_v0",
        skill_code="kinematics.avg_velocity",
        produced="v0",
        canonical_form="v0 = 2*s/t - v",
        patterns=(
            rf"{{v0}}{W}={W}2{W}\*{W}{{s}}{W}/{W}{{t}}{W}-{W}{{v}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_avg_solve_v",
        skill_code="kinematics.avg_velocity",
        produced="v",
        canonical_form="v = 2*s/t - v0",
        patterns=(
            rf"{{v}}{W}={W}2{W}\*{W}{{s}}{W}/{W}{{t}}{W}-{W}{{v0}}",
        ),
    ),
    SkillPattern(
        variant_id="kin_avg_solve_t",
        skill_code="kinematics.avg_velocity",
        produced="t",
        canonical_form="t = 2*s / (v0 + v)",
        patterns=(
            rf"{{t}}{W}={W}2{W}\*{W}{{s}}{W}/{W}\({W}{{v0}}{W}\+{W}{{v}}{W}\)",
            rf"{{t}}{W}={W}2{W}\*{W}{{s}}{W}/{W}\({W}{{v}}{W}\+{W}{{v0}}{W}\)",
        ),
    ),

    # -----------------------------------------------------------------------
    # Family 5: energy.kinetic_potential â€” Â½Â·vâ‚€Â² = gÂ·s  (m cancels)
    # -----------------------------------------------------------------------
    SkillPattern(
        variant_id="energy_kp_solve_h",
        skill_code="energy.kinetic_potential",
        produced="h",
        canonical_form="h = v0^2 / (2*g)",
        patterns=(
            rf"{{h}}{W}={W}{{v0}}{W}\^{W}2{W}/{W}\({W}2{W}\*{W}{{g}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="energy_kp_solve_v0",
        skill_code="energy.kinetic_potential",
        produced="v0",
        canonical_form="v0 = sqrt(2*g*h)",
        patterns=(
            rf"{{v0}}{W}={W}sqrt{W}\({W}2{W}\*{W}{{g}}{W}\*{W}{{h}}{W}\)",
            rf"{{v0}}{W}={W}sqrt{W}\({W}2{W}\*{W}{{h}}{W}\*{W}{{g}}{W}\)",
        ),
    ),
    SkillPattern(
        variant_id="energy_kp_solve_g",
        skill_code="energy.kinetic_potential",
        produced="g",
        canonical_form="g = v0^2 / (2*h)",
        patterns=(
            rf"{{g}}{W}={W}{{v0}}{W}\^{W}2{W}/{W}\({W}2{W}\*{W}{{h}}{W}\)",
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
    """Return the canonical â†’ synonyms mapping."""
    return dict(_SYNONYM_MAP)


def clear_cache() -> None:
    """Clear the compiled pattern cache (useful for testing)."""
    _compiled_cache.clear()
