"""
Complete prototype rule set for 1D high-school kinematics as SkillVariant objects.

Organization:
- 5 formula families, ~17 total solve-for-target variants
- Each variant has an explicit compute_fn with numeric safety
- Canonical quantity symbol for displacement/height is `s` everywhere
- g is NOT hardcoded — if a rule needs g, it must be in the state

Families:
  1. kinematics.velocity        v = v₀ + a·t           (4 variants)
  2. kinematics.displacement    s = v₀·t + ½·a·t²      (3 variants, NOT t)
  3. kinematics.v_squared       v² = v₀² + 2·a·s       (4 variants)
  4. kinematics.avg_velocity    s = ((v₀ + v) / 2) · t  (4 variants)
  5. energy.kinetic_potential   ½·m·v₀² = m·g·s        (2 variants)
"""

from __future__ import annotations

import math

from prototype.path_discovery.models import SkillVariant


# ---------------------------------------------------------------------------
# Numeric safety helpers
# ---------------------------------------------------------------------------

def _safe_div(numerator: float, denominator: float) -> float:
    """Division with zero-check."""
    if denominator == 0.0:
        return float("nan")
    return numerator / denominator


def _safe_sqrt(value: float) -> float:
    """Square root with negative-check. Returns intended physical root."""
    if value < 0.0:
        return float("nan")
    return math.sqrt(value)


# ---------------------------------------------------------------------------
# Family 1: kinematics.velocity — v = v₀ + a·t  (4 variants)
# ---------------------------------------------------------------------------

_velocity_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vel_solve_v",
        skill_code="kinematics.velocity",
        name="v = v₀ + a·t",
        formula_text="v = v₀ + a·t",
        needs=("a", "t", "v0"),
        produces="v",
        compute_fn=lambda *, v0, a, t: v0 + a * t,
        description="Find final velocity from initial velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_vel_solve_v0",
        skill_code="kinematics.velocity",
        name="v = v₀ + a·t → solve v₀",
        formula_text="v₀ = v - a·t",
        needs=("a", "t", "v"),
        produces="v0",
        compute_fn=lambda *, v, a, t: v - a * t,
        description="Find initial velocity from final velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_vel_solve_a",
        skill_code="kinematics.velocity",
        name="v = v₀ + a·t → solve a",
        formula_text="a = (v - v₀) / t",
        needs=("t", "v", "v0"),
        produces="a",
        compute_fn=lambda *, v, v0, t: _safe_div(v - v0, t),
        description="Find acceleration from velocities and time",
    ),
    SkillVariant(
        id="kin_vel_solve_t",
        skill_code="kinematics.velocity",
        name="v = v₀ + a·t → solve t",
        formula_text="t = (v - v₀) / a",
        needs=("a", "v", "v0"),
        produces="t",
        compute_fn=lambda *, v, v0, a: _safe_div(v - v0, a),
        description="Find time from velocities and acceleration",
    ),
]


# ---------------------------------------------------------------------------
# Family 2: kinematics.displacement — s = v₀·t + ½·a·t²  (3 variants, NOT t)
# ---------------------------------------------------------------------------

_displacement_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_disp_solve_s",
        skill_code="kinematics.displacement",
        name="s = v₀·t + ½·a·t²",
        formula_text="s = v₀·t + ½·a·t²",
        needs=("a", "t", "v0"),
        produces="s",
        compute_fn=lambda *, v0, a, t: v0 * t + 0.5 * a * t ** 2,
        description="Find displacement from initial velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_disp_solve_v0",
        skill_code="kinematics.displacement",
        name="s = v₀·t + ½·a·t² → solve v₀",
        formula_text="v₀ = (s - ½·a·t²) / t",
        needs=("a", "s", "t"),
        produces="v0",
        compute_fn=lambda *, s, a, t: _safe_div(s - 0.5 * a * t ** 2, t),
        description="Find initial velocity from displacement, acceleration, time",
    ),
    SkillVariant(
        id="kin_disp_solve_a",
        skill_code="kinematics.displacement",
        name="s = v₀·t + ½·a·t² → solve a",
        formula_text="a = 2·(s - v₀·t) / t²",
        needs=("s", "t", "v0"),
        produces="a",
        compute_fn=lambda *, s, v0, t: _safe_div(2.0 * (s - v0 * t), t ** 2),
        description="Find acceleration from displacement, initial velocity, time",
    ),
    # NOT solving for t — quadratic, excluded from prototype
]


# ---------------------------------------------------------------------------
# Family 3: kinematics.v_squared — v² = v₀² + 2·a·s  (4 variants)
# ---------------------------------------------------------------------------

_v_squared_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vsq_solve_v",
        skill_code="kinematics.v_squared",
        name="v² = v₀² + 2·a·s → solve v",
        formula_text="v = √(v₀² + 2·a·s)",
        needs=("a", "s", "v0"),
        produces="v",
        compute_fn=lambda *, v0, a, s: _safe_sqrt(v0 ** 2 + 2 * a * s),
        description="Find final velocity (positive root) from v₀, a, s",
    ),
    SkillVariant(
        id="kin_vsq_solve_v0",
        skill_code="kinematics.v_squared",
        name="v² = v₀² + 2·a·s → solve v₀",
        formula_text="v₀ = √(v² - 2·a·s)",
        needs=("a", "s", "v"),
        produces="v0",
        compute_fn=lambda *, v, a, s: _safe_sqrt(v ** 2 - 2 * a * s),
        description="Find initial velocity (positive root) from v, a, s",
    ),
    SkillVariant(
        id="kin_vsq_solve_a",
        skill_code="kinematics.v_squared",
        name="v² = v₀² + 2·a·s → solve a",
        formula_text="a = (v² - v₀²) / (2·s)",
        needs=("s", "v", "v0"),
        produces="a",
        compute_fn=lambda *, v, v0, s: _safe_div(v ** 2 - v0 ** 2, 2 * s),
        description="Find acceleration from velocities and displacement",
    ),
    SkillVariant(
        id="kin_vsq_solve_s",
        skill_code="kinematics.v_squared",
        name="v² = v₀² + 2·a·s → solve s",
        formula_text="s = (v² - v₀²) / (2·a)",
        needs=("a", "v", "v0"),
        produces="s",
        compute_fn=lambda *, v, v0, a: _safe_div(v ** 2 - v0 ** 2, 2 * a),
        description="Find displacement from velocities and acceleration",
    ),
]


# ---------------------------------------------------------------------------
# Family 4: kinematics.avg_velocity — s = ((v₀ + v) / 2) · t  (4 variants)
# ---------------------------------------------------------------------------

_avg_velocity_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_avg_solve_s",
        skill_code="kinematics.avg_velocity",
        name="s = ((v₀ + v) / 2) · t",
        formula_text="s = ((v₀ + v) / 2) · t",
        needs=("t", "v", "v0"),
        produces="s",
        compute_fn=lambda *, v0, v, t: ((v0 + v) / 2) * t,
        description="Find displacement from average velocity and time",
    ),
    SkillVariant(
        id="kin_avg_solve_v0",
        skill_code="kinematics.avg_velocity",
        name="s = ((v₀ + v) / 2) · t → solve v₀",
        formula_text="v₀ = 2·s/t - v",
        needs=("s", "t", "v"),
        produces="v0",
        compute_fn=lambda *, s, v, t: _safe_div(2 * s, t) - v,
        description="Find initial velocity from displacement, final velocity, time",
    ),
    SkillVariant(
        id="kin_avg_solve_v",
        skill_code="kinematics.avg_velocity",
        name="s = ((v₀ + v) / 2) · t → solve v",
        formula_text="v = 2·s/t - v₀",
        needs=("s", "t", "v0"),
        produces="v",
        compute_fn=lambda *, s, v0, t: _safe_div(2 * s, t) - v0,
        description="Find final velocity from displacement, initial velocity, time",
    ),
    SkillVariant(
        id="kin_avg_solve_t",
        skill_code="kinematics.avg_velocity",
        name="s = ((v₀ + v) / 2) · t → solve t",
        formula_text="t = 2·s / (v₀ + v)",
        needs=("s", "v", "v0"),
        produces="t",
        compute_fn=lambda *, s, v0, v: _safe_div(2 * s, v0 + v),
        description="Find time from displacement and velocities",
    ),
]


# ---------------------------------------------------------------------------
# Family 5: energy.kinetic_potential — ½·m·v₀² = m·g·s  (2 variants)
# Uses `s` as canonical symbol for vertical displacement / height.
# m cancels out; g must come from state, NOT hardcoded.
# ---------------------------------------------------------------------------

_energy_variants: list[SkillVariant] = [
    SkillVariant(
        id="energy_kp_solve_s",
        skill_code="energy.kinetic_potential",
        name="½·v₀² = g·s → solve s (height)",
        formula_text="s = v₀² / (2·g)",
        needs=("g", "v0"),
        produces="s",
        compute_fn=lambda *, v0, g: _safe_div(v0 ** 2, 2 * g),
        description="Find max height from initial velocity and g (energy method)",
    ),
    SkillVariant(
        id="energy_kp_solve_v0",
        skill_code="energy.kinetic_potential",
        name="½·v₀² = g·s → solve v₀",
        formula_text="v₀ = √(2·g·s)",
        needs=("g", "s"),
        produces="v0",
        compute_fn=lambda *, g, s: _safe_sqrt(2 * g * s),
        description="Find initial velocity from height and g (energy method)",
    ),
    SkillVariant(
        id="energy_kp_solve_g",
        skill_code="energy.kinetic_potential",
        name="½·v₀² = g·s → solve g",
        formula_text="g = v₀² / (2·s)",
        needs=("s", "v0"),
        produces="g",
        compute_fn=lambda *, v0, s: _safe_div(v0 ** 2, 2 * s),
        description="Find g from initial velocity and height (energy method)",
    ),
]


# ---------------------------------------------------------------------------
# Registry / utility functions
# ---------------------------------------------------------------------------

_ALL_VARIANTS: list[SkillVariant] = (
    _velocity_variants
    + _displacement_variants
    + _v_squared_variants
    + _avg_velocity_variants
    + _energy_variants
)


def get_all_skill_variants() -> list[SkillVariant]:
    """Return all 18 prototype SkillVariants."""
    return list(_ALL_VARIANTS)


def get_variants_grouped_by_family() -> dict[str, list[SkillVariant]]:
    """Group variants by skill_code (formula family)."""
    groups: dict[str, list[SkillVariant]] = {}
    for v in _ALL_VARIANTS:
        groups.setdefault(v.skill_code, []).append(v)
    return groups


def get_variants_grouped_by_target() -> dict[str, list[SkillVariant]]:
    """Group variants by the quantity they produce."""
    groups: dict[str, list[SkillVariant]] = {}
    for v in _ALL_VARIANTS:
        groups.setdefault(v.produces, []).append(v)
    return groups
