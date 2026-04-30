"""Tests for `physics/domain/core_laws.py` — kinematic primitives.

Per ARCHITECTURE.md §"core_laws.py — parametric kinematic primitives"
+ §B4 (kinematics.const_accel ≠ kinematics.uniform) + §OQ-1.

Covers:
  - _kinematics_1d_const_accel parametric helper (used flat + slope)
  - _kinematics_1d_uniform parametric helper
  - kinematics_1d_const_accel_core_laws / kinematics_1d_uniform_core_laws
  - projectile_vertical_motion_laws / projectile_horizontal_motion_laws
  - projectile_launch_decomposition_rules (full 6 variants)
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.subject_modules.physics.domain.core_laws import (
    _kinematics_1d_const_accel,
    _kinematics_1d_uniform,
    _safe_div,
    _solve_forward_time,
    _solve_time_from_velocity,
    kinematics_1d_const_accel_core_laws,
    kinematics_1d_uniform_core_laws,
    projectile_horizontal_motion_laws,
    projectile_launch_decomposition_rules,
    projectile_vertical_motion_laws,
)


# ----------------------------------------------------------------------
# Family separation (B4) — const_accel and uniform are distinct families
# ----------------------------------------------------------------------
class TestFamilySeparation:
    def test_const_accel_family_pure(self) -> None:
        rules = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        for r in rules:
            assert r.family == "kinematics.const_accel"

    def test_uniform_family_pure(self) -> None:
        rules = kinematics_1d_uniform_core_laws("p0", "p1", 1)
        for r in rules:
            assert r.family == "kinematics.uniform"

    def test_families_do_not_overlap(self) -> None:
        ca = {r.family for r in kinematics_1d_const_accel_core_laws("p0", "p1", 1)}
        uf = {r.family for r in kinematics_1d_uniform_core_laws("p0", "p1", 1)}
        assert ca & uf == set()


# ----------------------------------------------------------------------
# kinematics_1d_const_accel_core_laws — public flat-frame caller
# ----------------------------------------------------------------------
class TestKinematicsConstAccelCoreLaws:
    def test_emits_rules_with_vx_ax_dx(self) -> None:
        rules = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        produced_names = {r.produces.name for r in rules}
        # All four kinematic axes accessible (vx_end, vx_start, ax, dt, dx)
        assert "vx" in produced_names
        assert "ax" in produced_names
        assert "dt" in produced_names
        assert "dx" in produced_names

    def test_velocity_update_forward(self) -> None:
        # Parametric helper uses generic input_names (vel_start, acc, dt)
        # so the same rule structure works for vx/ax/dx (flat) and vs/as/ds (slope).
        rules = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        forward = next(
            r
            for r in rules
            if r.produces.name == "vx"
            and r.produces.phase == "p1"
            and r.input_names == ("vel_start", "acc", "dt")
        )
        # v = v0 + a·t : vx0=0, ax=10, dt=2 → vx1=20
        result = forward.compute_fn(vel_start=0.0, acc=10.0, dt=2.0)
        assert result == pytest.approx(20.0)

    def test_displacement_forward(self) -> None:
        rules = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        forward = next(
            r
            for r in rules
            if r.produces.name == "dx" and r.input_names == ("vel_start", "acc", "dt")
        )
        # s = v0·t + 0.5·a·t² : vx0=0, ax=10, dt=2 → dx=20
        result = forward.compute_fn(vel_start=0.0, acc=10.0, dt=2.0)
        assert result == pytest.approx(20.0)

    def test_v_squared_solve_for_dx(self) -> None:
        rules = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        # v² rule produces dx from (vel_start, vel_end, acc)
        rule = next(
            r
            for r in rules
            if r.produces.name == "dx"
            and r.input_names == ("vel_start", "vel_end", "acc")
        )
        # v² - v0² = 2·a·s → s = (v² - v0²) / (2a)
        # vx0=0, vx1=20, ax=10 → dx=(400-0)/20=20
        result = rule.compute_fn(vel_start=0.0, vel_end=20.0, acc=10.0)
        assert result == pytest.approx(20.0)


# ----------------------------------------------------------------------
# kinematics_1d_uniform_core_laws — uniform motion (constant velocity)
# ----------------------------------------------------------------------
class TestKinematicsUniformCoreLaws:
    def test_emits_velocity_equality_rule(self) -> None:
        # Parametric helper uses input_names=("vel",) so the same rule
        # structure works for vx (flat) and vs (slope).
        rules = kinematics_1d_uniform_core_laws("p0", "p1", 1)
        identity = next(
            r
            for r in rules
            if r.produces.name == "vx"
            and r.produces.phase == "p1"
            and r.input_names == ("vel",)
        )
        result = identity.compute_fn(vel=5.0)
        assert result == 5.0

    def test_displacement_via_dt(self) -> None:
        rules = kinematics_1d_uniform_core_laws("p0", "p1", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "dx" and r.input_names == ("vel", "dt")
        )
        # vx=4, dt=3 → dx=12
        result = rule.compute_fn(vel=4.0, dt=3.0)
        assert result == pytest.approx(12.0)


# ----------------------------------------------------------------------
# Parametric helpers — re-usable across flat (vx/ax/dx) and slope (vs/as/ds)
# ----------------------------------------------------------------------
class TestParametricHelpers:
    def test_const_accel_helper_uses_supplied_quantity_names(self) -> None:
        # Slope-frame call: vel="vs", acc="as", disp="ds"
        rules = _kinematics_1d_const_accel(
            "p0", "p1", 1, vel="vs", acc="as", disp="ds", family="inclined_plane.kinematics_const_accel"
        )
        produced_names = {r.produces.name for r in rules}
        assert "vs" in produced_names
        assert "as" in produced_names
        assert "ds" in produced_names
        # And NOT the flat-frame names
        assert "vx" not in produced_names
        assert "ax" not in produced_names
        assert "dx" not in produced_names

    def test_const_accel_helper_carries_supplied_family(self) -> None:
        rules = _kinematics_1d_const_accel(
            "p0", "p1", 1, vel="vs", acc="as", disp="ds", family="custom.family"
        )
        for r in rules:
            assert r.family == "custom.family"

    def test_uniform_helper_uses_supplied_quantity_names(self) -> None:
        rules = _kinematics_1d_uniform(
            "p0", "p1", 1, vel="vs", disp="ds", family="inclined_plane.kinematics_uniform"
        )
        produced_names = {r.produces.name for r in rules}
        assert "vs" in produced_names
        assert "ds" in produced_names

    def test_uniform_helper_carries_supplied_family(self) -> None:
        rules = _kinematics_1d_uniform(
            "p0", "p1", 1, vel="vs", disp="ds", family="custom.fam"
        )
        for r in rules:
            assert r.family == "custom.fam"


# ----------------------------------------------------------------------
# projectile_vertical_motion_laws (port from v2)
# ----------------------------------------------------------------------
class TestProjectileVerticalMotionLaws:
    def test_emits_vy_ay_dt_dy_rules(self) -> None:
        rules = projectile_vertical_motion_laws("p0", "p1", 1)
        produced_names = {r.produces.name for r in rules}
        assert "vy" in produced_names
        assert "ay" in produced_names
        assert "dt" in produced_names
        assert "dy" in produced_names

    def test_velocity_update_forward(self) -> None:
        rules = projectile_vertical_motion_laws("p0", "p1", 1)
        forward = next(
            r
            for r in rules
            if r.produces.name == "vy"
            and r.produces.phase == "p1"
            and {n.name for n in r.needs} == {"vy", "ay", "dt"}
        )
        # vy0=0, ay=-9.81 (downward), dt=2 → vy1 = -19.62
        result = forward.compute_fn(vy=0.0, ay=-9.81, dt=2.0)
        assert result == pytest.approx(-19.62)


# ----------------------------------------------------------------------
# projectile_horizontal_motion_laws (port from v2 — forward-only, 2 rules)
# ----------------------------------------------------------------------
class TestProjectileHorizontalMotionLaws:
    def test_emits_two_forward_rules(self) -> None:
        rules = projectile_horizontal_motion_laws("p0", "p1", 1)
        # v2 has only 2 rules: velocity_update_x + displacement_update_x
        assert len(rules) == 2

    def test_velocity_update_forward(self) -> None:
        rules = projectile_horizontal_motion_laws("p0", "p1", 1)
        forward = next(r for r in rules if r.produces.name == "vx")
        # vx0=10, ax=0, dt=3 → vx1=10 (no horizontal acceleration)
        result = forward.compute_fn(vx=10.0, ax=0.0, dt=3.0)
        assert result == pytest.approx(10.0)

    def test_displacement_forward(self) -> None:
        rules = projectile_horizontal_motion_laws("p0", "p1", 1)
        forward = next(r for r in rules if r.produces.name == "dx")
        # dx = vx·t + 0.5·ax·t² ; vx=10, ax=0, dt=3 → dx=30
        result = forward.compute_fn(vx=10.0, ax=0.0, dt=3.0)
        assert result == pytest.approx(30.0)


# ----------------------------------------------------------------------
# projectile_launch_decomposition_rules — full 6 variants per spec
# ----------------------------------------------------------------------
class TestProjectileLaunchDecomposition:
    def test_emits_six_variants(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        assert len(rules) == 6

    def test_forward_vx_from_vm_th(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vx" and {n.name for n in r.needs} == {"vm", "th"}
        )
        # vm=10, th=60° → vx = 10·cos(60°) = 5
        result = rule.compute_fn(vm=10.0, th=60.0)
        assert result == pytest.approx(5.0)

    def test_forward_vy_from_vm_th(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vy" and {n.name for n in r.needs} == {"vm", "th"}
        )
        # vm=10, th=30° → vy = 10·sin(30°) = 5
        result = rule.compute_fn(vm=10.0, th=30.0)
        assert result == pytest.approx(5.0)

    def test_inverse_vm_from_vx_th(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vm" and {n.name for n in r.needs} == {"vx", "th"}
        )
        # vm = vx / cos(th); vx=5, th=60° → vm = 5 / 0.5 = 10
        result = rule.compute_fn(vx=5.0, th=60.0)
        assert result == pytest.approx(10.0)

    def test_inverse_vm_from_vy_th(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vm" and {n.name for n in r.needs} == {"vy", "th"}
        )
        result = rule.compute_fn(vy=5.0, th=30.0)
        assert result == pytest.approx(10.0)

    def test_inverse_th_from_vx_vm(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "th" and {n.name for n in r.needs} == {"vx", "vm"}
        )
        # th = acos(vx/vm); vx=5, vm=10 → th = 60°
        result = rule.compute_fn(vx=5.0, vm=10.0)
        assert result == pytest.approx(60.0)

    def test_inverse_th_from_vy_vm(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "th" and {n.name for n in r.needs} == {"vy", "vm"}
        )
        # th = asin(vy/vm); vy=5, vm=10 → th = 30°
        result = rule.compute_fn(vy=5.0, vm=10.0)
        assert result == pytest.approx(30.0)


class TestProjectileLaunchGuards:
    """Inverse rules should raise on degenerate inputs (caught by BFS)."""

    def test_vm_from_vx_th_raises_at_th_90(self) -> None:
        # cos(90°) = 0 → division by zero
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vm" and {n.name for n in r.needs} == {"vx", "th"}
        )
        with pytest.raises((ValueError, ArithmeticError)):
            rule.compute_fn(vx=5.0, th=90.0)

    def test_vm_from_vy_th_raises_at_th_0(self) -> None:
        # sin(0°) = 0 → division by zero
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vm" and {n.name for n in r.needs} == {"vy", "th"}
        )
        with pytest.raises((ValueError, ArithmeticError)):
            rule.compute_fn(vy=5.0, th=0.0)

    def test_th_from_vx_vm_raises_when_vx_exceeds_vm(self) -> None:
        # acos(vx/vm) with vx > vm → math.acos domain error → ValueError
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "th" and {n.name for n in r.needs} == {"vx", "vm"}
        )
        with pytest.raises(ValueError):
            rule.compute_fn(vx=10.0, vm=5.0)


# ----------------------------------------------------------------------
# Family coverage — every public function emits ≥1 rule
# ----------------------------------------------------------------------
class TestFamilyCoverage:
    def test_const_accel_at_least_one_rule(self) -> None:
        assert len(kinematics_1d_const_accel_core_laws("p0", "p1", 1)) >= 1

    def test_uniform_at_least_one_rule(self) -> None:
        assert len(kinematics_1d_uniform_core_laws("p0", "p1", 1)) >= 1

    def test_projectile_vertical_at_least_one_rule(self) -> None:
        assert len(projectile_vertical_motion_laws("p0", "p1", 1)) >= 1

    def test_projectile_horizontal_at_least_one_rule(self) -> None:
        assert len(projectile_horizontal_motion_laws("p0", "p1", 1)) >= 1

    def test_projectile_launch_decomposition_at_least_one_rule(self) -> None:
        assert len(projectile_launch_decomposition_rules("p0", 1)) >= 1


# ----------------------------------------------------------------------
# Determinism
# ----------------------------------------------------------------------
class TestDeterminism:
    def test_const_accel_variant_ids_stable(self) -> None:
        a = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        b = kinematics_1d_const_accel_core_laws("p0", "p1", 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_launch_decomp_variant_ids_stable(self) -> None:
        a = projectile_launch_decomposition_rules("launch_0", 1)
        b = projectile_launch_decomposition_rules("launch_0", 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)


# ----------------------------------------------------------------------
# Trig contract — uses _trig.py (degrees), not radians
# ----------------------------------------------------------------------
class TestSafeDiv:
    def test_normal_division(self) -> None:
        assert _safe_div(10.0, 2.0) == 5.0

    def test_zero_divisor_raises(self) -> None:
        with pytest.raises(ValueError, match="division by zero"):
            _safe_div(10.0, 0.0)

    def test_near_zero_divisor_raises(self) -> None:
        with pytest.raises(ValueError):
            _safe_div(10.0, 1e-15)


class TestSolveForwardTime:
    def test_zero_acceleration_falls_back_to_disp_over_vel(self) -> None:
        # |acc| < zero-guard → t = disp/vel
        assert _solve_forward_time(disp=10.0, vel=2.0, acc=0.0) == pytest.approx(5.0)

    def test_zero_acceleration_zero_velocity_raises(self) -> None:
        # disp/0 → ValueError via _safe_div
        with pytest.raises(ValueError):
            _solve_forward_time(disp=10.0, vel=0.0, acc=0.0)

    def test_quadratic_positive_root(self) -> None:
        # disp = v·t + ½·a·t² ; disp=20, v=0, a=10 → 20 = 5t² → t = 2
        assert _solve_forward_time(disp=20.0, vel=0.0, acc=10.0) == pytest.approx(2.0)

    def test_quadratic_with_initial_velocity(self) -> None:
        # disp=10, v=2, a=4 → 10 = 2t + 2t² → 2t² + 2t - 10 = 0 → t = (-2 + sqrt(84))/4
        result = _solve_forward_time(disp=10.0, vel=2.0, acc=4.0)
        assert result > 0
        # Verify by plug-in: 2·result + 2·result² ≈ 10
        assert 2 * result + 2 * result * result == pytest.approx(10.0, abs=1e-6)

    def test_negative_discriminant_raises(self) -> None:
        # vel² + 2·acc·disp < 0
        # vel=1, acc=-10, disp=1 → 1 - 20 = -19 → discriminant negative
        with pytest.raises(ValueError, match="no real time root"):
            _solve_forward_time(disp=1.0, vel=1.0, acc=-10.0)

    def test_only_negative_roots_raises(self) -> None:
        # disp=-5, vel=0, acc=10 → discriminant = 0 + 2·10·(-5) = -100 < 0
        # Different negative-disc case
        with pytest.raises(ValueError):
            _solve_forward_time(disp=-5.0, vel=0.0, acc=10.0)

    def test_both_roots_negative_raises_no_forward_root(self) -> None:
        # vel=10, acc=10, disp=-1 → disc=80, both roots ≈ -0.106 and -1.894
        # disc ≥ 0 (passes line 67), but no non-negative root → line 73
        with pytest.raises(ValueError, match=r"no forward time root|non.negative"):
            _solve_forward_time(disp=-1.0, vel=10.0, acc=10.0)

    def test_picks_positive_root_when_one_negative_one_positive(self) -> None:
        # Standard projectile drop: disp=-5, vel=10, acc=-9.81
        # 10t - 4.905·t² = -5 → 4.905·t² - 10t - 5 = 0
        # roots: (10 ± sqrt(100 + 98.1))/9.81 ≈ (10 ± 14.07)/9.81
        # t1 ≈ 2.45, t2 ≈ -0.41 → pick 2.45
        result = _solve_forward_time(disp=-5.0, vel=10.0, acc=-9.81)
        assert result > 0
        assert result == pytest.approx(2.452, abs=0.01)


class TestSolveTimeFromVelocity:
    def test_normal_case(self) -> None:
        # v = v0 + a·t : v0=0, v=20, a=10 → t=2
        assert _solve_time_from_velocity(vel_end=20.0, vel_start=0.0, acc=10.0) == pytest.approx(2.0)

    def test_zero_acceleration_raises(self) -> None:
        with pytest.raises(ValueError, match="acceleration is zero"):
            _solve_time_from_velocity(vel_end=10.0, vel_start=5.0, acc=0.0)

    def test_negative_time_raises(self) -> None:
        # v0=20, v=0, a=10 → t = -2 (negative, rejected)
        with pytest.raises(ValueError, match="negative time"):
            _solve_time_from_velocity(vel_end=0.0, vel_start=20.0, acc=10.0)

    def test_zero_time_clamped(self) -> None:
        # v0 == v_end → t ≈ 0; result clamped to exact 0.0
        assert _solve_time_from_velocity(vel_end=5.0, vel_start=5.0, acc=10.0) == 0.0


class TestProjectileLaunchDecompositionGuards:
    """Additional edge cases for the decomposition private compute_fn helpers."""

    def test_th_from_vy_vm_zero_vm_raises(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r for r in rules if r.produces.name == "th" and {n.name for n in r.needs} == {"vy", "vm"}
        )
        with pytest.raises(ValueError, match="vm"):
            rule.compute_fn(vy=1.0, vm=0.0)

    def test_th_from_vx_vm_zero_vm_raises(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r for r in rules if r.produces.name == "th" and {n.name for n in r.needs} == {"vx", "vm"}
        )
        with pytest.raises(ValueError, match="vm"):
            rule.compute_fn(vx=1.0, vm=0.0)

    def test_th_from_vy_vm_out_of_domain_raises(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r for r in rules if r.produces.name == "th" and {n.name for n in r.needs} == {"vy", "vm"}
        )
        with pytest.raises(ValueError, match="asin domain"):
            rule.compute_fn(vy=10.0, vm=5.0)


class TestTrigContract:
    def test_decomposition_uses_degrees_not_radians(self) -> None:
        rules = projectile_launch_decomposition_rules("launch_0", 1)
        rule = next(
            r
            for r in rules
            if r.produces.name == "vx" and {n.name for n in r.needs} == {"vm", "th"}
        )
        # If interpreted as radians, vx = vm·cos(60 rad) ≈ -9.5 (wrong sign).
        # Pin against radians-interpretation.
        result = rule.compute_fn(vm=10.0, th=60.0)
        assert result == pytest.approx(5.0)
        assert result != pytest.approx(10.0 * math.cos(60.0))
