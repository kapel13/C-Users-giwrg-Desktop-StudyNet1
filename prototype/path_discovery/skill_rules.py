"""
Complete prototype rule set for 1D high-school physics as SkillVariant objects.

Organization:
- 10 formula families, ~32 total solve-for-target variants
- Each variant has an explicit compute_fn with numeric safety
- Canonical quantity symbol for kinematics displacement is `s`
- Canonical quantity symbol for vertical height in the energy shortcut is `h`
- g is NOT hardcoded - if a rule needs g, it must be in the state

Families (kinematics):
  1. kinematics.velocity        v = v0 + a*t            (4 variants)
  2. kinematics.displacement    s = v0*t + 1/2*a*t^2   (3 variants, NOT t)
  3. kinematics.v_squared       v^2 = v0^2 + 2*a*s     (4 variants)
  4. kinematics.avg_velocity    s = ((v0 + v) / 2)*t   (4 variants)
  5. energy.kinetic_potential   1/2*m*v0^2 = m*g*h     (3 variants)

Families (dynamics - scalar 1D):
  6. dynamics.newton2                Fnet = m*a         (3 variants)
  7. dynamics.weight                 w = m*g            (3 variants)
  8. dynamics.normal_horizontal      N = w              (2 variants)
  9. dynamics.friction               f = mu*N           (3 variants)
  10. dynamics.net_force_horizontal  Fnet = Fapp - f    (3 variants)
"""

from __future__ import annotations

import math

from prototype.path_discovery.models import SkillVariant


def _safe_div(numerator: float, denominator: float) -> float:
    """Division with zero-check."""
    if denominator == 0.0:
        return float("nan")
    return numerator / denominator


def _safe_sqrt(value: float) -> float:
    """Square root with negative-check. Returns the intended physical root."""
    if value < 0.0:
        return float("nan")
    return math.sqrt(value)


_velocity_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vel_solve_v",
        skill_code="kinematics.velocity",
        name="v = v0 + a*t",
        formula_text="v = v0 + a*t",
        needs=("a", "t", "v0"),
        produces="v",
        compute_fn=lambda *, v0, a, t: v0 + a * t,
        description="Find final velocity from initial velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_vel_solve_v0",
        skill_code="kinematics.velocity",
        name="v = v0 + a*t -> solve v0",
        formula_text="v0 = v - a*t",
        needs=("a", "t", "v"),
        produces="v0",
        compute_fn=lambda *, v, a, t: v - a * t,
        description="Find initial velocity from final velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_vel_solve_a",
        skill_code="kinematics.velocity",
        name="v = v0 + a*t -> solve a",
        formula_text="a = (v - v0) / t",
        needs=("t", "v", "v0"),
        produces="a",
        compute_fn=lambda *, v, v0, t: _safe_div(v - v0, t),
        description="Find acceleration from velocities and time",
    ),
    SkillVariant(
        id="kin_vel_solve_t",
        skill_code="kinematics.velocity",
        name="v = v0 + a*t -> solve t",
        formula_text="t = (v - v0) / a",
        needs=("a", "v", "v0"),
        produces="t",
        compute_fn=lambda *, v, v0, a: _safe_div(v - v0, a),
        description="Find time from velocities and acceleration",
    ),
]


_displacement_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_disp_solve_s",
        skill_code="kinematics.displacement",
        name="s = v0*t + 1/2*a*t^2",
        formula_text="s = v0*t + 1/2*a*t^2",
        needs=("a", "t", "v0"),
        produces="s",
        compute_fn=lambda *, v0, a, t: v0 * t + 0.5 * a * t**2,
        description="Find displacement from initial velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_disp_solve_v0",
        skill_code="kinematics.displacement",
        name="s = v0*t + 1/2*a*t^2 -> solve v0",
        formula_text="v0 = (s - 1/2*a*t^2) / t",
        needs=("a", "s", "t"),
        produces="v0",
        compute_fn=lambda *, s, a, t: _safe_div(s - 0.5 * a * t**2, t),
        description="Find initial velocity from displacement, acceleration, time",
    ),
    SkillVariant(
        id="kin_disp_solve_a",
        skill_code="kinematics.displacement",
        name="s = v0*t + 1/2*a*t^2 -> solve a",
        formula_text="a = 2*(s - v0*t) / t^2",
        needs=("s", "t", "v0"),
        produces="a",
        compute_fn=lambda *, s, v0, t: _safe_div(2.0 * (s - v0 * t), t**2),
        description="Find acceleration from displacement, initial velocity, time",
    ),
]


_v_squared_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vsq_solve_v",
        skill_code="kinematics.v_squared",
        name="v^2 = v0^2 + 2*a*s -> solve v",
        formula_text="v = sqrt(v0^2 + 2*a*s)",
        needs=("a", "s", "v0"),
        produces="v",
        compute_fn=lambda *, v0, a, s: _safe_sqrt(v0**2 + 2 * a * s),
        description="Find final velocity (positive root) from v0, a, s",
    ),
    SkillVariant(
        id="kin_vsq_solve_v0",
        skill_code="kinematics.v_squared",
        name="v^2 = v0^2 + 2*a*s -> solve v0",
        formula_text="v0 = sqrt(v^2 - 2*a*s)",
        needs=("a", "s", "v"),
        produces="v0",
        compute_fn=lambda *, v, a, s: _safe_sqrt(v**2 - 2 * a * s),
        description="Find initial velocity (positive root) from v, a, s",
    ),
    SkillVariant(
        id="kin_vsq_solve_a",
        skill_code="kinematics.v_squared",
        name="v^2 = v0^2 + 2*a*s -> solve a",
        formula_text="a = (v^2 - v0^2) / (2*s)",
        needs=("s", "v", "v0"),
        produces="a",
        compute_fn=lambda *, v, v0, s: _safe_div(v**2 - v0**2, 2 * s),
        description="Find acceleration from velocities and displacement",
    ),
    SkillVariant(
        id="kin_vsq_solve_s",
        skill_code="kinematics.v_squared",
        name="v^2 = v0^2 + 2*a*s -> solve s",
        formula_text="s = (v^2 - v0^2) / (2*a)",
        needs=("a", "v", "v0"),
        produces="s",
        compute_fn=lambda *, v, v0, a: _safe_div(v**2 - v0**2, 2 * a),
        description="Find displacement from velocities and acceleration",
    ),
]


_avg_velocity_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_avg_solve_s",
        skill_code="kinematics.avg_velocity",
        name="s = ((v0 + v) / 2) * t",
        formula_text="s = ((v0 + v) / 2) * t",
        needs=("t", "v", "v0"),
        produces="s",
        compute_fn=lambda *, v0, v, t: ((v0 + v) / 2) * t,
        description="Find displacement from average velocity and time",
    ),
    SkillVariant(
        id="kin_avg_solve_v0",
        skill_code="kinematics.avg_velocity",
        name="s = ((v0 + v) / 2) * t -> solve v0",
        formula_text="v0 = 2*s/t - v",
        needs=("s", "t", "v"),
        produces="v0",
        compute_fn=lambda *, s, v, t: _safe_div(2 * s, t) - v,
        description="Find initial velocity from displacement, final velocity, time",
    ),
    SkillVariant(
        id="kin_avg_solve_v",
        skill_code="kinematics.avg_velocity",
        name="s = ((v0 + v) / 2) * t -> solve v",
        formula_text="v = 2*s/t - v0",
        needs=("s", "t", "v0"),
        produces="v",
        compute_fn=lambda *, s, v0, t: _safe_div(2 * s, t) - v0,
        description="Find final velocity from displacement, initial velocity, time",
    ),
    SkillVariant(
        id="kin_avg_solve_t",
        skill_code="kinematics.avg_velocity",
        name="s = ((v0 + v) / 2) * t -> solve t",
        formula_text="t = 2*s / (v0 + v)",
        needs=("s", "v", "v0"),
        produces="t",
        compute_fn=lambda *, s, v0, v: _safe_div(2 * s, v0 + v),
        description="Find time from displacement and velocities",
    ),
]


_energy_variants: list[SkillVariant] = [
    SkillVariant(
        id="energy_kp_solve_h",
        skill_code="energy.kinetic_potential",
        name="1/2*v0^2 = g*h -> solve h (height)",
        formula_text="h = v0^2 / (2*g)",
        needs=("g", "v0"),
        produces="h",
        compute_fn=lambda *, v0, g: _safe_div(v0**2, 2 * g),
        description="Find max height from initial velocity and g (energy method)",
    ),
    SkillVariant(
        id="energy_kp_solve_v0",
        skill_code="energy.kinetic_potential",
        name="1/2*v0^2 = g*h -> solve v0",
        formula_text="v0 = sqrt(2*g*h)",
        needs=("g", "h"),
        produces="v0",
        compute_fn=lambda *, g, h: _safe_sqrt(2 * g * h),
        description="Find initial velocity from height and g (energy method)",
    ),
    SkillVariant(
        id="energy_kp_solve_g",
        skill_code="energy.kinetic_potential",
        name="1/2*v0^2 = g*h -> solve g",
        formula_text="g = v0^2 / (2*h)",
        needs=("h", "v0"),
        produces="g",
        compute_fn=lambda *, v0, h: _safe_div(v0**2, 2 * h),
        description="Find g from initial velocity and height (energy method)",
    ),
]


_newton2_variants: list[SkillVariant] = [
    SkillVariant(
        id="dyn_n2_solve_Fnet",
        skill_code="dynamics.newton2",
        name="Fnet = m*a",
        formula_text="Fnet = m*a",
        needs=("a", "m"),
        produces="Fnet",
        compute_fn=lambda *, m, a: m * a,
        description="Find net force from mass and acceleration",
    ),
    SkillVariant(
        id="dyn_n2_solve_m",
        skill_code="dynamics.newton2",
        name="Fnet = m*a -> solve m",
        formula_text="m = Fnet / a",
        needs=("Fnet", "a"),
        produces="m",
        compute_fn=lambda *, Fnet, a: _safe_div(Fnet, a),
        description="Find mass from net force and acceleration",
    ),
    SkillVariant(
        id="dyn_n2_solve_a",
        skill_code="dynamics.newton2",
        name="Fnet = m*a -> solve a",
        formula_text="a = Fnet / m",
        needs=("Fnet", "m"),
        produces="a",
        compute_fn=lambda *, Fnet, m: _safe_div(Fnet, m),
        description="Find acceleration from net force and mass",
    ),
]


_weight_variants: list[SkillVariant] = [
    SkillVariant(
        id="dyn_weight_solve_w",
        skill_code="dynamics.weight",
        name="w = m*g",
        formula_text="w = m*g",
        needs=("g", "m"),
        produces="w",
        compute_fn=lambda *, m, g: m * g,
        description="Find weight from mass and gravitational acceleration",
    ),
    SkillVariant(
        id="dyn_weight_solve_m",
        skill_code="dynamics.weight",
        name="w = m*g -> solve m",
        formula_text="m = w / g",
        needs=("g", "w"),
        produces="m",
        compute_fn=lambda *, w, g: _safe_div(w, g),
        description="Find mass from weight and gravitational acceleration",
    ),
    SkillVariant(
        id="dyn_weight_solve_g",
        skill_code="dynamics.weight",
        name="w = m*g -> solve g",
        formula_text="g = w / m",
        needs=("m", "w"),
        produces="g",
        compute_fn=lambda *, w, m: _safe_div(w, m),
        description="Find gravitational acceleration from weight and mass",
    ),
]


_normal_horizontal_variants: list[SkillVariant] = [
    SkillVariant(
        id="dyn_normal_solve_N",
        skill_code="dynamics.normal_horizontal",
        name="N = w",
        formula_text="N = w",
        needs=("w",),
        produces="N",
        compute_fn=lambda *, w: w,
        description="Normal force equals weight on horizontal surface",
    ),
    SkillVariant(
        id="dyn_normal_solve_w",
        skill_code="dynamics.normal_horizontal",
        name="N = w -> solve w",
        formula_text="w = N",
        needs=("N",),
        produces="w",
        compute_fn=lambda *, N: N,
        description="Weight equals normal force on horizontal surface",
    ),
]


_friction_variants: list[SkillVariant] = [
    SkillVariant(
        id="dyn_friction_solve_f",
        skill_code="dynamics.friction",
        name="f = mu*N",
        formula_text="f = mu*N",
        needs=("N", "mu"),
        produces="f",
        compute_fn=lambda *, mu, N: mu * N,
        description="Find friction force from coefficient and normal force",
    ),
    SkillVariant(
        id="dyn_friction_solve_mu",
        skill_code="dynamics.friction",
        name="f = mu*N -> solve mu",
        formula_text="mu = f / N",
        needs=("N", "f"),
        produces="mu",
        compute_fn=lambda *, f, N: _safe_div(f, N),
        description="Find friction coefficient from friction and normal force",
    ),
    SkillVariant(
        id="dyn_friction_solve_N",
        skill_code="dynamics.friction",
        name="f = mu*N -> solve N",
        formula_text="N = f / mu",
        needs=("f", "mu"),
        produces="N",
        compute_fn=lambda *, f, mu: _safe_div(f, mu),
        description="Find normal force from friction and coefficient",
    ),
]


_net_force_horizontal_variants: list[SkillVariant] = [
    SkillVariant(
        id="dyn_netf_solve_Fnet",
        skill_code="dynamics.net_force_horizontal",
        name="Fnet = Fapp - f",
        formula_text="Fnet = Fapp - f",
        needs=("Fapp", "f"),
        produces="Fnet",
        compute_fn=lambda *, Fapp, f: Fapp - f,
        description="Find net force from applied force minus friction",
    ),
    SkillVariant(
        id="dyn_netf_solve_Fapp",
        skill_code="dynamics.net_force_horizontal",
        name="Fnet = Fapp - f -> solve Fapp",
        formula_text="Fapp = Fnet + f",
        needs=("Fnet", "f"),
        produces="Fapp",
        compute_fn=lambda *, Fnet, f: Fnet + f,
        description="Find applied force from net force and friction",
    ),
    SkillVariant(
        id="dyn_netf_solve_f",
        skill_code="dynamics.net_force_horizontal",
        name="Fnet = Fapp - f -> solve f",
        formula_text="f = Fapp - Fnet",
        needs=("Fapp", "Fnet"),
        produces="f",
        compute_fn=lambda *, Fapp, Fnet: Fapp - Fnet,
        description="Find friction from applied force and net force",
    ),
]


_ALL_VARIANTS: list[SkillVariant] = (
    _velocity_variants
    + _displacement_variants
    + _v_squared_variants
    + _avg_velocity_variants
    + _energy_variants
    + _newton2_variants
    + _weight_variants
    + _normal_horizontal_variants
    + _friction_variants
    + _net_force_horizontal_variants
)


def get_all_skill_variants() -> list[SkillVariant]:
    """Return all prototype SkillVariants (kinematics + dynamics)."""
    return list(_ALL_VARIANTS)


def get_variants_grouped_by_family() -> dict[str, list[SkillVariant]]:
    """Group variants by skill_code (formula family)."""
    groups: dict[str, list[SkillVariant]] = {}
    for variant in _ALL_VARIANTS:
        groups.setdefault(variant.skill_code, []).append(variant)
    return groups


def get_variants_grouped_by_target() -> dict[str, list[SkillVariant]]:
    """Group variants by the quantity they produce."""
    groups: dict[str, list[SkillVariant]] = {}
    for variant in _ALL_VARIANTS:
        groups.setdefault(variant.produces, []).append(variant)
    return groups
