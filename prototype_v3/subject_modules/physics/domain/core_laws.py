"""Kinematic primitives — parametric for flat & slope frame reuse.

Per ARCHITECTURE.md §"core_laws.py — parametric kinematic primitives"
+ §B4 (kinematics.const_accel ≠ kinematics.uniform are SEPARATE families)
+ §OQ-1 (vy sign at impact: launch-only inverse + GROUND_IMPACT fallback).

Five public functions:
  - kinematics_1d_const_accel_core_laws(start, end, body)
      Flat-frame: vel="vx", acc="ax", disp="dx", family="kinematics.const_accel"
  - kinematics_1d_uniform_core_laws(start, end, body)
      Flat-frame: vel="vx", disp="dx", family="kinematics.uniform"
  - projectile_vertical_motion_laws(start, end, body)
      Vertical projectile chain (vy/ay/dt/dy) — port from v2
  - projectile_horizontal_motion_laws(start, end, body)
      Horizontal projectile chain (vx/ax/dt/dx) — forward only (port from v2)
  - projectile_launch_decomposition_rules(launch_phase, body)
      Six variants: 2 forwards (vm,th→vx; vm,th→vy) + 4 inverses
      (vx,th→vm; vy,th→vm; vx,vm→th; vy,vm→th).

Two private parametric helpers:
  - kinematics_1d_const_accel_parametric(start, end, body, vel, acc, disp, family)
  - kinematics_1d_uniform_parametric(start, end, body, vel, disp, family)
Both reused by inclined_plane_laws.py (PR-09) with vel="vs", acc="as",
disp="ds" and family="inclined_plane.kinematics_*".

Trig contract: all trig calls go through _trig.py (degrees in/out).
Direct math.{sin,cos,...} imports are CI-forbidden in this file
(test_trig_imports.py).
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain import RuleVariant, safe_div
from prototype_v3.subject_modules.physics.domain._trig import (
    acos_deg,
    asin_deg,
    cos_deg,
    sin_deg,
)
from prototype_v3.subject_modules.physics.domain.quantities import segment, state

# ----------------------------------------------------------------------
# Numeric utilities (private to this module)
#
# `safe_div` lives in shared_kernel.domain.numeric (PR-09b refactor).
# The two solver helpers below are kinematic-specific (quadratic root
# selection, time-from-velocity-update) so they stay here.
# ----------------------------------------------------------------------
_ZERO_GUARD = 1e-12


def _solve_forward_time(*, disp: float, vel: float, acc: float) -> float:
    """Forward-in-time root for `disp = vel·t + ½·acc·t²`.

    Reduces to `t = disp/vel` when |acc| < zero-guard.
    Otherwise solves the quadratic, picks the non-negative root.
    """
    if abs(acc) < _ZERO_GUARD:
        return safe_div(disp, vel)
    discriminant = vel * vel + 2.0 * acc * disp
    if discriminant < 0:
        raise ValueError("no real time root for displacement update")
    sqrt_disc = discriminant**0.5
    candidates = ((-vel + sqrt_disc) / acc, (-vel - sqrt_disc) / acc)
    non_negative = [c for c in candidates if c >= -_ZERO_GUARD]
    if not non_negative:
        raise ValueError("no forward time root")
    positive = [c for c in non_negative if c > _ZERO_GUARD]
    return max(positive) if positive else max(non_negative)


def _solve_time_from_velocity(*, vel_end: float, vel_start: float, acc: float) -> float:
    """`t = (vel_end - vel_start) / acc` with sign / zero guards."""
    if abs(acc) < _ZERO_GUARD:
        raise ValueError("cannot solve time from velocity update when acceleration is zero")
    t = (vel_end - vel_start) / acc
    if t < -_ZERO_GUARD:
        raise ValueError("velocity update produced negative time")
    return 0.0 if abs(t) <= _ZERO_GUARD else t


# ----------------------------------------------------------------------
# Parametric helper — kinematics_1d_const_accel_parametric
# ----------------------------------------------------------------------
def kinematics_1d_const_accel_parametric(
    start: str,
    end: str,
    body: int,
    *,
    vel: str,
    acc: str,
    disp: str,
    family: str,
) -> tuple[RuleVariant, ...]:
    """Constant-acceleration kinematic chain — parametric on quantity names.

    Emits 13 rules covering velocity_update, displacement_update, v²,
    and average-velocity formulations, each forward + relevant inverses.
    """
    vel_start = state(vel, start, body)
    vel_end = state(vel, end, body)
    acc_ref = segment(acc, start, end, body)
    dt_ref = segment("dt", start, end, body)
    disp_ref = segment(disp, start, end, body)

    return (
        # ---- velocity_update : v = v0 + a·t ----
        RuleVariant(
            id=f"{family}::vel_end_from_v0_a_t::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, acc_ref, dt_ref),
            input_names=("vel_start", "acc", "dt"),
            produces=vel_end,
            formula_text=f"{vel_end.render()} = {vel_start.render()} + {acc_ref.render()}·{dt_ref.render()}",
            compute_fn=lambda *, vel_start, acc, dt: vel_start + acc * dt,
        ),
        RuleVariant(
            id=f"{family}::vel_start_from_v_a_t::{start}::{end}::b{body}",
            family=family,
            needs=(vel_end, acc_ref, dt_ref),
            input_names=("vel_end", "acc", "dt"),
            produces=vel_start,
            formula_text=f"{vel_start.render()} = {vel_end.render()} - {acc_ref.render()}·{dt_ref.render()}",
            compute_fn=lambda *, vel_end, acc, dt: vel_end - acc * dt,
        ),
        RuleVariant(
            id=f"{family}::acc_from_v0_v_t::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, vel_end, dt_ref),
            input_names=("vel_start", "vel_end", "dt"),
            produces=acc_ref,
            formula_text=f"{acc_ref.render()} = ({vel_end.render()} - {vel_start.render()})/{dt_ref.render()}",
            compute_fn=lambda *, vel_start, vel_end, dt: safe_div(vel_end - vel_start, dt),
        ),
        RuleVariant(
            id=f"{family}::dt_from_v0_v_a::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, vel_end, acc_ref),
            input_names=("vel_start", "vel_end", "acc"),
            produces=dt_ref,
            formula_text=f"{dt_ref.render()} = ({vel_end.render()} - {vel_start.render()})/{acc_ref.render()}",
            compute_fn=lambda *, vel_start, vel_end, acc: _solve_time_from_velocity(
                vel_end=vel_end, vel_start=vel_start, acc=acc
            ),
        ),
        # ---- displacement_update : s = v0·t + ½·a·t² ----
        RuleVariant(
            id=f"{family}::disp_from_v0_a_t::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, acc_ref, dt_ref),
            input_names=("vel_start", "acc", "dt"),
            produces=disp_ref,
            formula_text=f"{disp_ref.render()} = {vel_start.render()}·{dt_ref.render()} + ½·{acc_ref.render()}·{dt_ref.render()}²",
            compute_fn=lambda *, vel_start, acc, dt: vel_start * dt + 0.5 * acc * dt * dt,
        ),
        RuleVariant(
            id=f"{family}::vel_start_from_disp_a_t::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, acc_ref, dt_ref),
            input_names=("disp", "acc", "dt"),
            produces=vel_start,
            formula_text=f"{vel_start.render()} = ({disp_ref.render()} - ½·{acc_ref.render()}·{dt_ref.render()}²)/{dt_ref.render()}",
            compute_fn=lambda *, disp, acc, dt: safe_div(disp - 0.5 * acc * dt * dt, dt),
        ),
        RuleVariant(
            id=f"{family}::acc_from_disp_v0_t::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, vel_start, dt_ref),
            input_names=("disp", "vel_start", "dt"),
            produces=acc_ref,
            formula_text=f"{acc_ref.render()} = 2·({disp_ref.render()} - {vel_start.render()}·{dt_ref.render()})/{dt_ref.render()}²",
            compute_fn=lambda *, disp, vel_start, dt: safe_div(2.0 * (disp - vel_start * dt), dt * dt),
        ),
        RuleVariant(
            id=f"{family}::dt_from_disp_v0_a::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, vel_start, acc_ref),
            input_names=("disp", "vel_start", "acc"),
            produces=dt_ref,
            formula_text=f"{dt_ref.render()} = solve({disp_ref.render()} = {vel_start.render()}·t + ½·{acc_ref.render()}·t²)",
            compute_fn=lambda *, disp, vel_start, acc: _solve_forward_time(disp=disp, vel=vel_start, acc=acc),
        ),
        # ---- v² = v0² + 2·a·s ----
        RuleVariant(
            id=f"{family}::acc_from_v0_v_disp::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, vel_end, disp_ref),
            input_names=("vel_start", "vel_end", "disp"),
            produces=acc_ref,
            formula_text=f"{acc_ref.render()} = ({vel_end.render()}² - {vel_start.render()}²)/(2·{disp_ref.render()})",
            compute_fn=lambda *, vel_start, vel_end, disp: safe_div(
                vel_end * vel_end - vel_start * vel_start, 2.0 * disp
            ),
        ),
        RuleVariant(
            id=f"{family}::disp_from_v0_v_a::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, vel_end, acc_ref),
            input_names=("vel_start", "vel_end", "acc"),
            produces=disp_ref,
            formula_text=f"{disp_ref.render()} = ({vel_end.render()}² - {vel_start.render()}²)/(2·{acc_ref.render()})",
            compute_fn=lambda *, vel_start, vel_end, acc: safe_div(
                vel_end * vel_end - vel_start * vel_start, 2.0 * acc
            ),
        ),
        # ---- avg-velocity : s = ½·(v0 + v)·t ----
        RuleVariant(
            id=f"{family}::disp_from_avg_v_t::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, vel_end, dt_ref),
            input_names=("vel_start", "vel_end", "dt"),
            produces=disp_ref,
            formula_text=f"{disp_ref.render()} = ½·({vel_start.render()} + {vel_end.render()})·{dt_ref.render()}",
            compute_fn=lambda *, vel_start, vel_end, dt: 0.5 * (vel_start + vel_end) * dt,
        ),
        RuleVariant(
            id=f"{family}::vel_start_from_avg::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, vel_end, dt_ref),
            input_names=("disp", "vel_end", "dt"),
            produces=vel_start,
            formula_text=f"{vel_start.render()} = 2·{disp_ref.render()}/{dt_ref.render()} - {vel_end.render()}",
            compute_fn=lambda *, disp, vel_end, dt: safe_div(2.0 * disp, dt) - vel_end,
        ),
        RuleVariant(
            id=f"{family}::vel_end_from_avg::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, vel_start, dt_ref),
            input_names=("disp", "vel_start", "dt"),
            produces=vel_end,
            formula_text=f"{vel_end.render()} = 2·{disp_ref.render()}/{dt_ref.render()} - {vel_start.render()}",
            compute_fn=lambda *, disp, vel_start, dt: safe_div(2.0 * disp, dt) - vel_start,
        ),
    )


# ----------------------------------------------------------------------
# Parametric helper — kinematics_1d_uniform_parametric
# ----------------------------------------------------------------------
def kinematics_1d_uniform_parametric(
    start: str,
    end: str,
    body: int,
    *,
    vel: str,
    disp: str,
    family: str,
) -> tuple[RuleVariant, ...]:
    """Uniform-velocity (constant velocity) kinematic chain.

    Rules:
      disp = vel · dt + 2 inverses (solve for vel, solve for dt)
      vel_end = vel_start + reverse (constant-velocity identity, both directions)
    """
    vel_start = state(vel, start, body)
    vel_end = state(vel, end, body)
    dt_ref = segment("dt", start, end, body)
    disp_ref = segment(disp, start, end, body)

    return (
        RuleVariant(
            id=f"{family}::disp_from_v_t::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start, dt_ref),
            input_names=("vel", "dt"),
            produces=disp_ref,
            formula_text=f"{disp_ref.render()} = {vel_start.render()}·{dt_ref.render()}",
            compute_fn=lambda *, vel, dt: vel * dt,
        ),
        RuleVariant(
            id=f"{family}::vel_from_disp_t::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, dt_ref),
            input_names=("disp", "dt"),
            produces=vel_start,
            formula_text=f"{vel_start.render()} = {disp_ref.render()}/{dt_ref.render()}",
            compute_fn=lambda *, disp, dt: safe_div(disp, dt),
        ),
        RuleVariant(
            id=f"{family}::dt_from_disp_v::{start}::{end}::b{body}",
            family=family,
            needs=(disp_ref, vel_start),
            input_names=("disp", "vel"),
            produces=dt_ref,
            formula_text=f"{dt_ref.render()} = {disp_ref.render()}/{vel_start.render()}",
            compute_fn=lambda *, disp, vel: safe_div(disp, vel),
        ),
        RuleVariant(
            id=f"{family}::vel_end_equals_vel_start::{start}::{end}::b{body}",
            family=family,
            needs=(vel_start,),
            input_names=("vel",),
            produces=vel_end,
            formula_text=f"{vel_end.render()} = {vel_start.render()}",
            compute_fn=lambda *, vel: vel,
        ),
        RuleVariant(
            id=f"{family}::vel_start_equals_vel_end::{start}::{end}::b{body}",
            family=family,
            needs=(vel_end,),
            input_names=("vel",),
            produces=vel_start,
            formula_text=f"{vel_start.render()} = {vel_end.render()}",
            compute_fn=lambda *, vel: vel,
        ),
    )


# ----------------------------------------------------------------------
# Public flat-frame callers
# ----------------------------------------------------------------------
def kinematics_1d_const_accel_core_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Flat-frame x-axis constant-acceleration chain."""
    return kinematics_1d_const_accel_parametric(
        start, end, body, vel="vx", acc="ax", disp="dx", family="kinematics.const_accel"
    )


def kinematics_1d_uniform_core_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Flat-frame x-axis uniform-velocity chain."""
    return kinematics_1d_uniform_parametric(
        start, end, body, vel="vx", disp="dx", family="kinematics.uniform"
    )


# ----------------------------------------------------------------------
# Projectile vertical motion (port from v2)
# ----------------------------------------------------------------------
def projectile_vertical_motion_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Vertical projectile chain — vy/ay/dt/dy."""
    vy_start = state("vy", start, body)
    vy_end = state("vy", end, body)
    ay_ref = segment("ay", start, end, body)
    dt_ref = segment("dt", start, end, body)
    dy_ref = segment("dy", start, end, body)
    fam_v = "projectile.velocity_update_y"
    fam_d = "projectile.displacement_update_y"

    return (
        RuleVariant(
            id=f"{fam_v}::vy_end::{start}::{end}::b{body}",
            family=fam_v,
            needs=(vy_start, ay_ref, dt_ref),
            input_names=("vy", "ay", "dt"),
            produces=vy_end,
            formula_text=f"{vy_end.render()} = {vy_start.render()} + {ay_ref.render()}·{dt_ref.render()}",
            compute_fn=lambda *, vy, ay, dt: vy + ay * dt,
        ),
        RuleVariant(
            id=f"{fam_v}::vy_start::{start}::{end}::b{body}",
            family=fam_v,
            needs=(vy_end, ay_ref, dt_ref),
            input_names=("vy_end", "ay", "dt"),
            produces=vy_start,
            formula_text=f"{vy_start.render()} = {vy_end.render()} - {ay_ref.render()}·{dt_ref.render()}",
            compute_fn=lambda *, vy_end, ay, dt: vy_end - ay * dt,
        ),
        RuleVariant(
            id=f"{fam_v}::ay::{start}::{end}::b{body}",
            family=fam_v,
            needs=(vy_start, vy_end, dt_ref),
            input_names=("vy_start", "vy_end", "dt"),
            produces=ay_ref,
            formula_text=f"{ay_ref.render()} = ({vy_end.render()} - {vy_start.render()})/{dt_ref.render()}",
            compute_fn=lambda *, vy_start, vy_end, dt: safe_div(vy_end - vy_start, dt),
        ),
        RuleVariant(
            id=f"{fam_v}::dt::{start}::{end}::b{body}",
            family=fam_v,
            needs=(vy_start, vy_end, ay_ref),
            input_names=("vy_start", "vy_end", "ay"),
            produces=dt_ref,
            formula_text=f"{dt_ref.render()} = ({vy_end.render()} - {vy_start.render()})/{ay_ref.render()}",
            compute_fn=lambda *, vy_start, vy_end, ay: _solve_time_from_velocity(
                vel_end=vy_end, vel_start=vy_start, acc=ay
            ),
        ),
        RuleVariant(
            id=f"{fam_d}::dy::{start}::{end}::b{body}",
            family=fam_d,
            needs=(vy_start, ay_ref, dt_ref),
            input_names=("vy", "ay", "dt"),
            produces=dy_ref,
            formula_text=f"{dy_ref.render()} = {vy_start.render()}·{dt_ref.render()} + ½·{ay_ref.render()}·{dt_ref.render()}²",
            compute_fn=lambda *, vy, ay, dt: vy * dt + 0.5 * ay * dt * dt,
        ),
        RuleVariant(
            id=f"{fam_d}::vy_start::{start}::{end}::b{body}",
            family=fam_d,
            needs=(dy_ref, ay_ref, dt_ref),
            input_names=("dy", "ay", "dt"),
            produces=vy_start,
            formula_text=f"{vy_start.render()} = ({dy_ref.render()} - ½·{ay_ref.render()}·{dt_ref.render()}²)/{dt_ref.render()}",
            compute_fn=lambda *, dy, ay, dt: safe_div(dy - 0.5 * ay * dt * dt, dt),
        ),
        RuleVariant(
            id=f"{fam_d}::dt::{start}::{end}::b{body}",
            family=fam_d,
            needs=(dy_ref, vy_start, ay_ref),
            input_names=("dy", "vy", "ay"),
            produces=dt_ref,
            formula_text=f"{dt_ref.render()} = solve({dy_ref.render()} = {vy_start.render()}·t + ½·{ay_ref.render()}·t²)",
            compute_fn=lambda *, dy, vy, ay: _solve_forward_time(disp=dy, vel=vy, acc=ay),
        ),
    )


# ----------------------------------------------------------------------
# Projectile horizontal motion (port from v2 — forward-only, 2 rules)
# ----------------------------------------------------------------------
def projectile_horizontal_motion_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Horizontal projectile chain — vx/ax/dt/dx, forward-only (port v2)."""
    vx_start = state("vx", start, body)
    vx_end = state("vx", end, body)
    ax_ref = segment("ax", start, end, body)
    dt_ref = segment("dt", start, end, body)
    dx_ref = segment("dx", start, end, body)
    fam_v = "projectile.velocity_update_x"
    fam_d = "projectile.displacement_update_x"

    return (
        RuleVariant(
            id=f"{fam_v}::vx_end::{start}::{end}::b{body}",
            family=fam_v,
            needs=(vx_start, ax_ref, dt_ref),
            input_names=("vx", "ax", "dt"),
            produces=vx_end,
            formula_text=f"{vx_end.render()} = {vx_start.render()} + {ax_ref.render()}·{dt_ref.render()}",
            compute_fn=lambda *, vx, ax, dt: vx + ax * dt,
        ),
        RuleVariant(
            id=f"{fam_d}::dx::{start}::{end}::b{body}",
            family=fam_d,
            needs=(vx_start, ax_ref, dt_ref),
            input_names=("vx", "ax", "dt"),
            produces=dx_ref,
            formula_text=f"{dx_ref.render()} = {vx_start.render()}·{dt_ref.render()} + ½·{ax_ref.render()}·{dt_ref.render()}²",
            compute_fn=lambda *, vx, ax, dt: vx * dt + 0.5 * ax * dt * dt,
        ),
    )


# ----------------------------------------------------------------------
# Projectile free-flight acceleration constraints (M2 gap fix)
# ----------------------------------------------------------------------
def projectile_free_flight_acceleration_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """In free flight (no contact), only gravity acts: `ax = 0`, `ay = -g`.

    Required so the projectile kinematic chain (`vy_end = vy_start + ay·dt`,
    `vx_end = vx_start + ax·dt`) can fire when ax/ay are not in `known`.
    Closes the gap from PR-07 — v3 dropped v2's `projectile.constraint_*`
    families but didn't replace them with explicit acceleration rules.

    Family naming: `projectile.free_flight_ax`, `projectile.free_flight_ay`.
    Gated by the `free_flight` regime tag (see regime_rule_registry).
    """
    from prototype_v3.subject_modules.physics.domain.quantities import gravity

    g_ref = gravity()
    ax_ref = segment("ax", start, end, body)
    ay_ref = segment("ay", start, end, body)
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"projectile.free_flight_ax::{suffix}",
            family="projectile.free_flight_ax",
            needs=(),
            input_names=(),
            produces=ax_ref,
            formula_text=f"{ax_ref.render()} = 0",
            compute_fn=lambda: 0.0,
        ),
        RuleVariant(
            id=f"projectile.free_flight_ay::{suffix}",
            family="projectile.free_flight_ay",
            needs=(g_ref,),
            input_names=("g",),
            produces=ay_ref,
            formula_text=f"{ay_ref.render()} = -{g_ref.render()}",
            compute_fn=lambda *, g: -g,
        ),
    )


# ----------------------------------------------------------------------
# Projectile launch decomposition — full 6 variants
# ----------------------------------------------------------------------
def projectile_launch_decomposition_rules(launch_phase: str, body: int) -> tuple[RuleVariant, ...]:
    """6-variant decomposition at launch phase (signed inverses justified
    by launch-direction context per OQ-1).
    """
    vm = state("vm", launch_phase, body)
    th = state("th", launch_phase, body)
    vx = state("vx", launch_phase, body)
    vy = state("vy", launch_phase, body)
    fam_x = "projectile.decomposition_horizontal"
    fam_y = "projectile.decomposition_vertical_launch"
    fam_inv_vm_from_vx = "projectile.inverse_magnitude_vm_from_vx"
    fam_inv_vm_from_vy = "projectile.inverse_magnitude_vm_from_vy"
    fam_inv_th_from_vx = "projectile.angle_from_vx_vm"
    fam_inv_th_from_vy = "projectile.angle_from_vy_vm"

    def _vm_from_vx_th(*, vx: float, th: float) -> float:
        c = cos_deg(th)
        if abs(c) < _ZERO_GUARD:
            raise ValueError("cos(th) ≈ 0; cannot recover vm from vx alone")
        return vx / c

    def _vm_from_vy_th(*, vy: float, th: float) -> float:
        s = sin_deg(th)
        if abs(s) < _ZERO_GUARD:
            raise ValueError("sin(th) ≈ 0; cannot recover vm from vy alone")
        return vy / s

    def _th_from_vx_vm(*, vx: float, vm: float) -> float:
        if abs(vm) < _ZERO_GUARD:
            raise ValueError("vm ≈ 0; angle undefined")
        ratio = vx / vm
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"acos domain error: vx/vm = {ratio}")
        return acos_deg(ratio)

    def _th_from_vy_vm(*, vy: float, vm: float) -> float:
        if abs(vm) < _ZERO_GUARD:
            raise ValueError("vm ≈ 0; angle undefined")
        ratio = vy / vm
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"asin domain error: vy/vm = {ratio}")
        return asin_deg(ratio)

    return (
        RuleVariant(
            id=f"{fam_x}::vx::{launch_phase}::b{body}",
            family=fam_x,
            needs=(vm, th),
            input_names=("vm", "th"),
            produces=vx,
            formula_text=f"{vx.render()} = {vm.render()}·cos({th.render()})",
            compute_fn=lambda *, vm, th: vm * cos_deg(th),
        ),
        RuleVariant(
            id=f"{fam_y}::vy::{launch_phase}::b{body}",
            family=fam_y,
            needs=(vm, th),
            input_names=("vm", "th"),
            produces=vy,
            formula_text=f"{vy.render()} = {vm.render()}·sin({th.render()})",
            compute_fn=lambda *, vm, th: vm * sin_deg(th),
        ),
        RuleVariant(
            id=f"{fam_inv_vm_from_vx}::{launch_phase}::b{body}",
            family=fam_inv_vm_from_vx,
            needs=(vx, th),
            input_names=("vx", "th"),
            produces=vm,
            formula_text=f"{vm.render()} = {vx.render()}/cos({th.render()})",
            compute_fn=_vm_from_vx_th,
        ),
        RuleVariant(
            id=f"{fam_inv_vm_from_vy}::{launch_phase}::b{body}",
            family=fam_inv_vm_from_vy,
            needs=(vy, th),
            input_names=("vy", "th"),
            produces=vm,
            formula_text=f"{vm.render()} = {vy.render()}/sin({th.render()})",
            compute_fn=_vm_from_vy_th,
        ),
        RuleVariant(
            id=f"{fam_inv_th_from_vx}::{launch_phase}::b{body}",
            family=fam_inv_th_from_vx,
            needs=(vx, vm),
            input_names=("vx", "vm"),
            produces=th,
            formula_text=f"{th.render()} = acos({vx.render()}/{vm.render()})",
            compute_fn=_th_from_vx_vm,
        ),
        RuleVariant(
            id=f"{fam_inv_th_from_vy}::{launch_phase}::b{body}",
            family=fam_inv_th_from_vy,
            needs=(vy, vm),
            input_names=("vy", "vm"),
            produces=th,
            formula_text=f"{th.render()} = asin({vy.render()}/{vm.render()})",
            compute_fn=_th_from_vy_vm,
        ),
    )
