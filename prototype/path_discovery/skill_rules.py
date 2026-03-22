"""
Complete prototype rule set for 1D high-school physics as SkillVariant objects.

Organization:
- 13 formula families, ~43 total solve-for-target variants
- Each variant has an explicit compute_fn with numeric safety
- Canonical quantity symbols for horizontal simple-1D kinematics are
  `vx`, `vx0`, and `x`
- Canonical quantity symbols for vertical throw kinematics are
  `vy`, `vy0`, `h`, and `g`
- g is NOT hardcoded - if a rule needs g, it must be in the state

Families (kinematics):
  1. kinematics.velocity        vx = vx0 + a*t            (4 variants)
  2. kinematics.displacement    x = vx0*t + 1/2*a*t^2    (3 variants, NOT t)
  3. kinematics.v_squared       vx^2 = vx0^2 + 2*a*x     (4 variants)
  4. kinematics.avg_velocity    x = ((vx0 + vx) / 2)*t   (4 variants)
  5. kinematics.vertical_velocity      vy = vy0 - g*t            (4 variants)
  6. kinematics.vertical_displacement  h = vy0*t - 1/2*g*t^2    (3 variants, NOT t)
  7. kinematics.vertical_v_squared     vy^2 = vy0^2 - 2*g*h     (4 variants)
  8. energy.kinetic_potential          1/2*m*vy0^2 = m*g*h      (3 variants)

Families (dynamics - scalar 1D):
  9. dynamics.newton2                Fnet_x = m*a       (3 variants)
  10. dynamics.weight                 w = m*g            (3 variants)
  11. dynamics.normal_horizontal      N = w              (2 variants)
  12. dynamics.friction               f = mu*N           (3 variants)
  13. dynamics.net_force_horizontal   Fnet_x = Fapp - f  (3 variants)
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
        id="kin_vel_solve_vx",
        skill_code="kinematics.velocity",
        name="vx = vx0 + a*t",
        formula_text="vx = vx0 + a*t",
        needs=("a", "t", "vx0"),
        produces="vx",
        compute_fn=lambda *, vx0, a, t: vx0 + a * t,
        description="Find final horizontal velocity from initial horizontal velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_vel_solve_vx0",
        skill_code="kinematics.velocity",
        name="vx = vx0 + a*t -> solve vx0",
        formula_text="vx0 = vx - a*t",
        needs=("a", "t", "vx"),
        produces="vx0",
        compute_fn=lambda *, vx, a, t: vx - a * t,
        description="Find initial horizontal velocity from final horizontal velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_vel_solve_a",
        skill_code="kinematics.velocity",
        name="vx = vx0 + a*t -> solve a",
        formula_text="a = (vx - vx0) / t",
        needs=("t", "vx", "vx0"),
        produces="a",
        compute_fn=lambda *, vx, vx0, t: _safe_div(vx - vx0, t),
        description="Find acceleration from horizontal velocities and time",
    ),
    SkillVariant(
        id="kin_vel_solve_t",
        skill_code="kinematics.velocity",
        name="vx = vx0 + a*t -> solve t",
        formula_text="t = (vx - vx0) / a",
        needs=("a", "vx", "vx0"),
        produces="t",
        compute_fn=lambda *, vx, vx0, a: _safe_div(vx - vx0, a),
        description="Find time from horizontal velocities and acceleration",
    ),
]


_displacement_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_disp_solve_x",
        skill_code="kinematics.displacement",
        name="x = vx0*t + 1/2*a*t^2",
        formula_text="x = vx0*t + 1/2*a*t^2",
        needs=("a", "t", "vx0"),
        produces="x",
        compute_fn=lambda *, vx0, a, t: vx0 * t + 0.5 * a * t**2,
        description="Find horizontal displacement from initial horizontal velocity, acceleration, time",
    ),
    SkillVariant(
        id="kin_disp_solve_vx0",
        skill_code="kinematics.displacement",
        name="x = vx0*t + 1/2*a*t^2 -> solve vx0",
        formula_text="vx0 = (x - 1/2*a*t^2) / t",
        needs=("a", "t", "x"),
        produces="vx0",
        compute_fn=lambda *, x, a, t: _safe_div(x - 0.5 * a * t**2, t),
        description="Find initial horizontal velocity from horizontal displacement, acceleration, time",
    ),
    SkillVariant(
        id="kin_disp_solve_a",
        skill_code="kinematics.displacement",
        name="x = vx0*t + 1/2*a*t^2 -> solve a",
        formula_text="a = 2*(x - vx0*t) / t^2",
        needs=("t", "vx0", "x"),
        produces="a",
        compute_fn=lambda *, x, vx0, t: _safe_div(2.0 * (x - vx0 * t), t**2),
        description="Find acceleration from horizontal displacement, initial horizontal velocity, time",
    ),
]


_v_squared_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vsq_solve_vx",
        skill_code="kinematics.v_squared",
        name="vx^2 = vx0^2 + 2*a*x -> solve vx",
        formula_text="vx = sqrt(vx0^2 + 2*a*x)",
        needs=("a", "vx0", "x"),
        produces="vx",
        compute_fn=lambda *, vx0, a, x: _safe_sqrt(vx0**2 + 2 * a * x),
        description="Find final horizontal velocity (positive root) from vx0, a, x",
    ),
    SkillVariant(
        id="kin_vsq_solve_vx0",
        skill_code="kinematics.v_squared",
        name="vx^2 = vx0^2 + 2*a*x -> solve vx0",
        formula_text="vx0 = sqrt(vx^2 - 2*a*x)",
        needs=("a", "vx", "x"),
        produces="vx0",
        compute_fn=lambda *, vx, a, x: _safe_sqrt(vx**2 - 2 * a * x),
        description="Find initial horizontal velocity (positive root) from vx, a, x",
    ),
    SkillVariant(
        id="kin_vsq_solve_a",
        skill_code="kinematics.v_squared",
        name="vx^2 = vx0^2 + 2*a*x -> solve a",
        formula_text="a = (vx^2 - vx0^2) / (2*x)",
        needs=("vx", "vx0", "x"),
        produces="a",
        compute_fn=lambda *, vx, vx0, x: _safe_div(vx**2 - vx0**2, 2 * x),
        description="Find acceleration from horizontal velocities and displacement",
    ),
    SkillVariant(
        id="kin_vsq_solve_x",
        skill_code="kinematics.v_squared",
        name="vx^2 = vx0^2 + 2*a*x -> solve x",
        formula_text="x = (vx^2 - vx0^2) / (2*a)",
        needs=("a", "vx", "vx0"),
        produces="x",
        compute_fn=lambda *, vx, vx0, a: _safe_div(vx**2 - vx0**2, 2 * a),
        description="Find horizontal displacement from velocities and acceleration",
    ),
]


_avg_velocity_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_avg_solve_x",
        skill_code="kinematics.avg_velocity",
        name="x = ((vx0 + vx) / 2) * t",
        formula_text="x = ((vx0 + vx) / 2) * t",
        needs=("t", "vx", "vx0"),
        produces="x",
        compute_fn=lambda *, vx0, vx, t: ((vx0 + vx) / 2) * t,
        description="Find horizontal displacement from average velocity and time",
    ),
    SkillVariant(
        id="kin_avg_solve_vx0",
        skill_code="kinematics.avg_velocity",
        name="x = ((vx0 + vx) / 2) * t -> solve vx0",
        formula_text="vx0 = 2*x/t - vx",
        needs=("t", "vx", "x"),
        produces="vx0",
        compute_fn=lambda *, x, vx, t: _safe_div(2 * x, t) - vx,
        description="Find initial horizontal velocity from displacement, final horizontal velocity, time",
    ),
    SkillVariant(
        id="kin_avg_solve_vx",
        skill_code="kinematics.avg_velocity",
        name="x = ((vx0 + vx) / 2) * t -> solve vx",
        formula_text="vx = 2*x/t - vx0",
        needs=("t", "vx0", "x"),
        produces="vx",
        compute_fn=lambda *, x, vx0, t: _safe_div(2 * x, t) - vx0,
        description="Find final horizontal velocity from displacement, initial horizontal velocity, time",
    ),
    SkillVariant(
        id="kin_avg_solve_t",
        skill_code="kinematics.avg_velocity",
        name="x = ((vx0 + vx) / 2) * t -> solve t",
        formula_text="t = 2*x / (vx0 + vx)",
        needs=("vx", "vx0", "x"),
        produces="t",
        compute_fn=lambda *, x, vx0, vx: _safe_div(2 * x, vx0 + vx),
        description="Find time from horizontal displacement and velocities",
    ),
]


_vertical_velocity_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vel_y_solve_vy",
        skill_code="kinematics.vertical_velocity",
        name="vy = vy0 - g*t",
        formula_text="vy = vy0 - g*t",
        needs=("g", "t", "vy0"),
        produces="vy",
        compute_fn=lambda *, vy0, g, t: vy0 - g * t,
        description="Find vertical velocity from launch vertical velocity, gravity, and time",
    ),
    SkillVariant(
        id="kin_vel_y_solve_vy0",
        skill_code="kinematics.vertical_velocity",
        name="vy = vy0 - g*t -> solve vy0",
        formula_text="vy0 = vy + g*t",
        needs=("g", "t", "vy"),
        produces="vy0",
        compute_fn=lambda *, vy, g, t: vy + g * t,
        description="Find launch vertical velocity from vertical velocity, gravity, and time",
    ),
    SkillVariant(
        id="kin_vel_y_solve_g",
        skill_code="kinematics.vertical_velocity",
        name="vy = vy0 - g*t -> solve g",
        formula_text="g = (vy0 - vy) / t",
        needs=("t", "vy", "vy0"),
        produces="g",
        compute_fn=lambda *, vy0, vy, t: _safe_div(vy0 - vy, t),
        description="Find gravity from vertical velocities and time",
    ),
    SkillVariant(
        id="kin_vel_y_solve_t",
        skill_code="kinematics.vertical_velocity",
        name="vy = vy0 - g*t -> solve t",
        formula_text="t = (vy0 - vy) / g",
        needs=("g", "vy", "vy0"),
        produces="t",
        compute_fn=lambda *, vy0, vy, g: _safe_div(vy0 - vy, g),
        description="Find time from vertical velocities and gravity",
    ),
]


_vertical_displacement_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_disp_y_solve_h",
        skill_code="kinematics.vertical_displacement",
        name="h = vy0*t - 1/2*g*t^2",
        formula_text="h = vy0*t - 1/2*g*t^2",
        needs=("g", "t", "vy0"),
        produces="h",
        compute_fn=lambda *, vy0, g, t: vy0 * t - 0.5 * g * t**2,
        description="Find vertical height from launch vertical velocity, gravity, and time",
    ),
    SkillVariant(
        id="kin_disp_y_solve_vy0",
        skill_code="kinematics.vertical_displacement",
        name="h = vy0*t - 1/2*g*t^2 -> solve vy0",
        formula_text="vy0 = (h + 1/2*g*t^2) / t",
        needs=("g", "h", "t"),
        produces="vy0",
        compute_fn=lambda *, h, g, t: _safe_div(h + 0.5 * g * t**2, t),
        description="Find launch vertical velocity from height, gravity, and time",
    ),
    SkillVariant(
        id="kin_disp_y_solve_g",
        skill_code="kinematics.vertical_displacement",
        name="h = vy0*t - 1/2*g*t^2 -> solve g",
        formula_text="g = 2*(vy0*t - h) / t^2",
        needs=("h", "t", "vy0"),
        produces="g",
        compute_fn=lambda *, h, vy0, t: _safe_div(2.0 * (vy0 * t - h), t**2),
        description="Find gravity from height, launch vertical velocity, and time",
    ),
]


_vertical_v_squared_variants: list[SkillVariant] = [
    SkillVariant(
        id="kin_vsq_y_solve_vy",
        skill_code="kinematics.vertical_v_squared",
        name="vy^2 = vy0^2 - 2*g*h -> solve vy",
        formula_text="vy = sqrt(vy0^2 - 2*g*h)",
        needs=("g", "h", "vy0"),
        produces="vy",
        compute_fn=lambda *, vy0, g, h: _safe_sqrt(vy0**2 - 2 * g * h),
        description="Find vertical velocity (positive magnitude root) from vy0, g, h",
    ),
    SkillVariant(
        id="kin_vsq_y_solve_vy0",
        skill_code="kinematics.vertical_v_squared",
        name="vy^2 = vy0^2 - 2*g*h -> solve vy0",
        formula_text="vy0 = sqrt(vy^2 + 2*g*h)",
        needs=("g", "h", "vy"),
        produces="vy0",
        compute_fn=lambda *, vy, g, h: _safe_sqrt(vy**2 + 2 * g * h),
        description="Find launch vertical velocity (positive root) from vy, g, h",
    ),
    SkillVariant(
        id="kin_vsq_y_solve_g",
        skill_code="kinematics.vertical_v_squared",
        name="vy^2 = vy0^2 - 2*g*h -> solve g",
        formula_text="g = (vy0^2 - vy^2) / (2*h)",
        needs=("h", "vy", "vy0"),
        produces="g",
        compute_fn=lambda *, vy0, vy, h: _safe_div(vy0**2 - vy**2, 2 * h),
        description="Find gravity from vertical velocities and height",
    ),
    SkillVariant(
        id="kin_vsq_y_solve_h",
        skill_code="kinematics.vertical_v_squared",
        name="vy^2 = vy0^2 - 2*g*h -> solve h",
        formula_text="h = (vy0^2 - vy^2) / (2*g)",
        needs=("g", "vy", "vy0"),
        produces="h",
        compute_fn=lambda *, vy0, vy, g: _safe_div(vy0**2 - vy**2, 2 * g),
        description="Find vertical height from vertical velocities and gravity",
    ),
]


_energy_variants: list[SkillVariant] = [
    SkillVariant(
        id="energy_kp_solve_h",
        skill_code="energy.kinetic_potential",
        name="1/2*vy0^2 = g*h -> solve h (height)",
        formula_text="h = vy0^2 / (2*g)",
        needs=("g", "vy0"),
        produces="h",
        compute_fn=lambda *, vy0, g: _safe_div(vy0**2, 2 * g),
        description="Find max height from launch vertical velocity and g (energy method)",
    ),
    SkillVariant(
        id="energy_kp_solve_v0",
        skill_code="energy.kinetic_potential",
        name="1/2*vy0^2 = g*h -> solve vy0",
        formula_text="vy0 = sqrt(2*g*h)",
        needs=("g", "h"),
        produces="vy0",
        compute_fn=lambda *, g, h: _safe_sqrt(2 * g * h),
        description="Find launch vertical velocity from height and g (energy method)",
    ),
    SkillVariant(
        id="energy_kp_solve_g",
        skill_code="energy.kinetic_potential",
        name="1/2*vy0^2 = g*h -> solve g",
        formula_text="g = vy0^2 / (2*h)",
        needs=("h", "vy0"),
        produces="g",
        compute_fn=lambda *, vy0, h: _safe_div(vy0**2, 2 * h),
        description="Find g from launch vertical velocity and height (energy method)",
    ),
]


_newton2_variants: list[SkillVariant] = [
    SkillVariant(
        id="dyn_n2_solve_Fnet",
        skill_code="dynamics.newton2",
        name="Fnet_x = m*a",
        formula_text="Fnet_x = m*a",
        needs=("a", "m"),
        produces="Fnet_x",
        compute_fn=lambda *, m, a: m * a,
        description="Find horizontal net force from mass and acceleration",
    ),
    SkillVariant(
        id="dyn_n2_solve_m",
        skill_code="dynamics.newton2",
        name="Fnet_x = m*a -> solve m",
        formula_text="m = Fnet_x / a",
        needs=("Fnet_x", "a"),
        produces="m",
        compute_fn=lambda *, Fnet_x, a: _safe_div(Fnet_x, a),
        description="Find mass from horizontal net force and acceleration",
    ),
    SkillVariant(
        id="dyn_n2_solve_a",
        skill_code="dynamics.newton2",
        name="Fnet_x = m*a -> solve a",
        formula_text="a = Fnet_x / m",
        needs=("Fnet_x", "m"),
        produces="a",
        compute_fn=lambda *, Fnet_x, m: _safe_div(Fnet_x, m),
        description="Find acceleration from horizontal net force and mass",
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
        name="Fnet_x = Fapp - f",
        formula_text="Fnet_x = Fapp - f",
        needs=("Fapp", "f"),
        produces="Fnet_x",
        compute_fn=lambda *, Fapp, f: Fapp - f,
        description="Find horizontal net force from applied force minus friction",
    ),
    SkillVariant(
        id="dyn_netf_solve_Fapp",
        skill_code="dynamics.net_force_horizontal",
        name="Fnet_x = Fapp - f -> solve Fapp",
        formula_text="Fapp = Fnet_x + f",
        needs=("Fnet_x", "f"),
        produces="Fapp",
        compute_fn=lambda *, Fnet_x, f: Fnet_x + f,
        description="Find applied force from horizontal net force and friction",
    ),
    SkillVariant(
        id="dyn_netf_solve_f",
        skill_code="dynamics.net_force_horizontal",
        name="Fnet_x = Fapp - f -> solve f",
        formula_text="f = Fapp - Fnet_x",
        needs=("Fapp", "Fnet_x"),
        produces="f",
        compute_fn=lambda *, Fapp, Fnet_x: Fapp - Fnet_x,
        description="Find friction from applied force and horizontal net force",
    ),
]


_ALL_VARIANTS: list[SkillVariant] = (
    _velocity_variants
    + _displacement_variants
    + _v_squared_variants
    + _avg_velocity_variants
    + _vertical_velocity_variants
    + _vertical_displacement_variants
    + _vertical_v_squared_variants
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
