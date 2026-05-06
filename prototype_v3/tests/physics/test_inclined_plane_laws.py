"""Tests for `physics/domain/inclined_plane_laws.py` — slope-frame physics.

Per ARCHITECTURE.md §"inclined_plane_laws.py" + §OD-2 (positive = down the
slope) + §OD-3 (perp axis treatment) + §OD-5 (kinematics gating) + §OD-6
(external force decomposition into slope frame).

15 generators, 14 rule families. All generators are pure functions of their
arguments — no exercise-specific gating logic (gating lives in skill_rules.py
per RQ-9).
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.subject_modules.physics.domain.inclined_plane_laws import (
    inclined_frame_force_decomposition_rules,
    inclined_fs_friction_down_rules,
    inclined_fs_friction_up_rules,
    inclined_gravity_decomposition_rules,
    inclined_kinematics_const_accel_laws,
    inclined_kinematics_uniform_laws,
    inclined_newton_perp_rules,
    inclined_newton_slope_rules,
    inclined_path_geometry_rules,
    inclined_perp_equilibrium_rules,
    inclined_perp_force_sum_rules,
    inclined_slope_force_sum_rules,
    inclined_velocity_magnitude_definition_rules,
    inclined_velocity_sign_down_rules,
    inclined_velocity_sign_up_rules,
)


# ======================================================================
# inclined_gravity_decomposition_rules — 8 variants
# ======================================================================
class TestInclinedGravityDecomposition:
    def test_emits_eight_variants(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        assert len(rules) == 8

    def test_family(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.gravity_decomposition" for r in rules)

    def test_forward_gs_from_g_phi(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        # gs = g·sin(phi). Pick the one taking (g, phi) with produces.name == "gs"
        r = next(
            r for r in rules if r.produces.name == "gs" and {ref.name for ref in r.needs} == {"g", "phi"}
        )
        assert r.compute_fn(g=10.0, phi=30.0) == pytest.approx(10.0 * math.sin(math.radians(30)))

    def test_forward_gn_from_g_phi(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "gn" and {ref.name for ref in r.needs} == {"g", "phi"}
        )
        assert r.compute_fn(g=10.0, phi=30.0) == pytest.approx(10.0 * math.cos(math.radians(30)))

    def test_inverse_g_from_gs_phi(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "g" and {ref.name for ref in r.needs} == {"gs", "phi"}
        )
        # g = gs/sin(phi); gs=5, phi=30° → g = 5/0.5 = 10
        assert r.compute_fn(gs=5.0, phi=30.0) == pytest.approx(10.0)

    def test_inverse_g_from_gs_phi_zero_guard(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "g" and {ref.name for ref in r.needs} == {"gs", "phi"}
        )
        with pytest.raises(ValueError, match="sin"):
            r.compute_fn(gs=5.0, phi=0.0)

    def test_inverse_g_from_gn_phi(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "g" and {ref.name for ref in r.needs} == {"gn", "phi"}
        )
        # gn = g·cos(phi); g=10, phi=60° → gn = 5; inverse: g = 5/cos(60°) = 10
        assert r.compute_fn(gn=5.0, phi=60.0) == pytest.approx(10.0)

    def test_inverse_g_from_gn_phi_at_90deg(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "g" and {ref.name for ref in r.needs} == {"gn", "phi"}
        )
        with pytest.raises(ValueError, match="cos"):
            r.compute_fn(gn=5.0, phi=90.0)

    def test_inverse_phi_from_gs_g(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        # phi = asin(gs/g)
        r = next(r for r in rules if r.produces.name == "phi" and "asin" in r.formula_text)
        assert r.compute_fn(gs=5.0, g=10.0) == pytest.approx(30.0)

    def test_inverse_phi_from_gs_g_zero_g(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "asin" in r.formula_text)
        with pytest.raises(ValueError, match="g"):
            r.compute_fn(gs=5.0, g=0.0)

    def test_inverse_phi_from_gs_g_domain_error(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "asin" in r.formula_text)
        with pytest.raises(ValueError, match="asin"):
            r.compute_fn(gs=15.0, g=10.0)

    def test_inverse_phi_from_gn_g(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "acos" in r.formula_text)
        assert r.compute_fn(gn=5.0, g=10.0) == pytest.approx(60.0)

    def test_inverse_phi_from_gn_g_zero_g(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "acos" in r.formula_text)
        with pytest.raises(ValueError, match="g"):
            r.compute_fn(gn=5.0, g=0.0)

    def test_inverse_phi_from_gn_g_domain_error(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "acos" in r.formula_text)
        with pytest.raises(ValueError, match="acos"):
            r.compute_fn(gn=15.0, g=10.0)

    def test_cross_phi_from_gs_gn(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        # phi = atan(gs/gn)
        r = next(r for r in rules if r.produces.name == "phi" and "atan" in r.formula_text)
        # gs=1, gn=sqrt(3) → phi = atan(1/sqrt(3)) = 30°
        assert r.compute_fn(gs=1.0, gn=math.sqrt(3)) == pytest.approx(30.0)

    def test_cross_phi_from_gs_gn_zero_gn_guard(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "atan" in r.formula_text)
        with pytest.raises(ValueError, match="gn"):
            r.compute_fn(gs=1.0, gn=0.0)

    def test_cross_g_from_gs_gn(self) -> None:
        rules = inclined_gravity_decomposition_rules("p0", "p1", body=1)
        # g = sqrt(gs² + gn²)
        r = next(r for r in rules if r.produces.name == "g" and {ref.name for ref in r.needs} == {"gs", "gn"})
        assert r.compute_fn(gs=3.0, gn=4.0) == pytest.approx(5.0)


# ======================================================================
# inclined_path_geometry_rules — 6 variants (OD-2 sign convention)
# ======================================================================
class TestInclinedPathGeometry:
    def test_emits_six_variants(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        assert len(rules) == 6

    def test_family(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.path_geometry" for r in rules)

    def test_forward_dy_negative_when_ds_positive(self) -> None:
        """OD-2: ds > 0 (sliding down) ⇒ dy < 0 (descending)."""
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "dy")
        # dy = -ds·sin(phi); ds=10, phi=30° → dy = -5
        assert r.compute_fn(ds=10.0, phi=30.0) == pytest.approx(-5.0)

    def test_forward_dx_positive_when_ds_positive(self) -> None:
        """+x-tilt convention: ds > 0 ⇒ dx > 0."""
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "dx")
        # dx = ds·cos(phi); ds=10, phi=60° → dx = 5
        assert r.compute_fn(ds=10.0, phi=60.0) == pytest.approx(5.0)

    def test_inverse_ds_from_dy_phi(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        # ds = -dy/sin(phi); dy=-5, phi=30° → ds = 5/0.5 = 10
        r = next(
            r for r in rules if r.produces.name == "ds" and {ref.name for ref in r.needs} == {"dy", "phi"}
        )
        assert r.compute_fn(dy=-5.0, phi=30.0) == pytest.approx(10.0)

    def test_inverse_ds_from_dy_phi_zero_guard(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "ds" and {ref.name for ref in r.needs} == {"dy", "phi"}
        )
        with pytest.raises(ValueError, match="sin"):
            r.compute_fn(dy=-5.0, phi=0.0)

    def test_inverse_ds_from_dx_phi(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "ds" and {ref.name for ref in r.needs} == {"dx", "phi"}
        )
        # ds = dx/cos(phi); dx=5, phi=60° → ds = 5/0.5 = 10
        assert r.compute_fn(dx=5.0, phi=60.0) == pytest.approx(10.0)

    def test_inverse_ds_from_dx_phi_at_90deg(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(
            r for r in rules if r.produces.name == "ds" and {ref.name for ref in r.needs} == {"dx", "phi"}
        )
        with pytest.raises(ValueError, match="cos"):
            r.compute_fn(dx=5.0, phi=90.0)

    def test_inverse_phi_from_dy_ds(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        # phi = asin(-dy/ds); dy=-5, ds=10 → phi = asin(0.5) = 30°
        r = next(r for r in rules if r.produces.name == "phi" and "asin" in r.formula_text)
        assert r.compute_fn(dy=-5.0, ds=10.0) == pytest.approx(30.0)

    def test_inverse_phi_from_dy_ds_zero_ds_guard(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "asin" in r.formula_text)
        with pytest.raises(ValueError, match="ds"):
            r.compute_fn(dy=-5.0, ds=0.0)

    def test_inverse_phi_from_dy_ds_domain_error(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "asin" in r.formula_text)
        with pytest.raises(ValueError, match="asin"):
            r.compute_fn(dy=-15.0, ds=10.0)

    def test_inverse_phi_from_dx_ds(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "acos" in r.formula_text)
        # phi = acos(dx/ds); dx=5, ds=10 → phi = acos(0.5) = 60°
        assert r.compute_fn(dx=5.0, ds=10.0) == pytest.approx(60.0)

    def test_inverse_phi_from_dx_ds_zero_ds_guard(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "acos" in r.formula_text)
        with pytest.raises(ValueError, match="ds"):
            r.compute_fn(dx=5.0, ds=0.0)

    def test_inverse_phi_from_dx_ds_domain_error(self) -> None:
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "phi" and "acos" in r.formula_text)
        with pytest.raises(ValueError, match="acos"):
            r.compute_fn(dx=15.0, ds=10.0)


# ======================================================================
# inclined_perp_force_sum_rules — variable arity, signed (gn − n + Σfn)
# ======================================================================
class TestInclinedPerpForceSum:
    def test_zero_external_emits_three_rules(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        # fnn = gn - n → 2 terms → 3 rules (forward + solve-gn + solve-n)
        assert len(rules) == 3

    def test_two_external_emits_five_rules(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1)
        # fnn = gn - n + fn1 + fn2 → 4 terms → 5 rules
        assert len(rules) == 5

    def test_family(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(1,), start="p0", end="p1", body=1)
        assert all(r.family == "inclined_plane.perp_force_sum" for r in rules)

    def test_forward_zero_external(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        forward = next(r for r in rules if r.produces.name == "fnn")
        # fnn = gn - n
        assert forward.compute_fn(**{"gn": 10.0, "n": 8.0}) == pytest.approx(2.0)

    def test_forward_with_two_external(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1)
        forward = next(r for r in rules if r.produces.name == "fnn")
        # fnn = gn - n + fn1 + fn2
        result = forward.compute_fn(**{"gn": 10.0, "n": 8.0, "fn1": 1.0, "fn2": -0.5})
        assert result == pytest.approx(10.0 - 8.0 + 1.0 - 0.5)

    def test_inverse_solves_n_zero_external(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "n")
        # n = gn - fnn (rearrangement of fnn = gn - n)
        assert r.compute_fn(**{"fnn": 0.0, "gn": 10.0}) == pytest.approx(10.0)

    def test_inverse_solves_gn(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "gn")
        # gn = fnn + n
        assert r.compute_fn(**{"fnn": 2.0, "n": 8.0}) == pytest.approx(10.0)

    def test_inverse_solves_fn1_with_two_external(self) -> None:
        rules = inclined_perp_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fn1")
        # fn1 = fnn - gn + n - fn2
        result = r.compute_fn(**{"fnn": 0.0, "gn": 10.0, "n": 8.0, "fn2": -0.5})
        assert result == pytest.approx(0.0 - 10.0 + 8.0 - -0.5)


# ======================================================================
# inclined_perp_equilibrium_rules — zero-arg fnn = 0
# ======================================================================
class TestInclinedPerpEquilibrium:
    def test_one_zero_arg_rule(self) -> None:
        rules = inclined_perp_equilibrium_rules("p0", "p1", body=1)
        assert len(rules) == 1
        assert rules[0].needs == ()

    def test_family(self) -> None:
        rules = inclined_perp_equilibrium_rules("p0", "p1", body=1)
        assert rules[0].family == "inclined_plane.perp_equilibrium"

    def test_produces_fnn(self) -> None:
        rules = inclined_perp_equilibrium_rules("p0", "p1", body=1)
        assert rules[0].produces.name == "fnn"

    def test_returns_zero(self) -> None:
        rules = inclined_perp_equilibrium_rules("p0", "p1", body=1)
        assert rules[0].compute_fn() == 0.0


# ======================================================================
# inclined_newton_perp_rules — fnn = m·an_perp + 2 inverses
# ======================================================================
class TestInclinedNewtonPerp:
    def test_three_rules(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.newton_perp" for r in rules)

    def test_forward_compute(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fnn")
        assert r.compute_fn(m=2.0, an_perp=3.0) == 6.0

    def test_inverse_solve_an_perp(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "an_perp")
        assert r.compute_fn(fnn=10.0, m=2.0) == 5.0

    def test_inverse_solve_an_perp_zero_div(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "an_perp")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(fnn=10.0, m=0.0)

    def test_inverse_solve_m(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        assert r.compute_fn(fnn=10.0, an_perp=5.0) == 2.0

    def test_inverse_solve_m_zero_div(self) -> None:
        rules = inclined_newton_perp_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(fnn=10.0, an_perp=0.0)


# ======================================================================
# inclined_newton_slope_rules — fns = m·as + 2 inverses
# ======================================================================
class TestInclinedNewtonSlope:
    def test_three_rules(self) -> None:
        rules = inclined_newton_slope_rules("p0", "p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = inclined_newton_slope_rules("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.newton_slope" for r in rules)

    def test_forward_compute(self) -> None:
        rules = inclined_newton_slope_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fns")
        # `as` is a Python keyword — kwargs key must use `as_` literal name
        # ... but since we control input_names it can be any string. The rule uses "as".
        assert r.compute_fn(**{"m": 2.0, "as": 3.0}) == 6.0

    def test_inverse_solve_as(self) -> None:
        rules = inclined_newton_slope_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "as")
        assert r.compute_fn(**{"fns": 10.0, "m": 2.0}) == 5.0

    def test_inverse_solve_m(self) -> None:
        rules = inclined_newton_slope_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        assert r.compute_fn(**{"fns": 10.0, "as": 5.0}) == 2.0

    def test_inverse_solve_m_zero_div(self) -> None:
        rules = inclined_newton_slope_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(**{"fns": 10.0, "as": 0.0})


# ======================================================================
# inclined_slope_force_sum_rules — variable arity, all-+1 (fns = gs + … + Σfsi)
# ======================================================================
class TestInclinedSlopeForceSum:
    def test_no_friction_no_external_emits_two_rules(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(), start="p0", end="p1", body=1, has_friction=False
        )
        # fns = gs → 2 rules (forward + solve-gs)
        assert len(rules) == 2

    def test_with_friction_no_external_emits_three_rules(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(), start="p0", end="p1", body=1, has_friction=True
        )
        # fns = gs + fs_friction → 2 terms → 3 rules
        assert len(rules) == 3

    def test_two_external_no_friction_emits_four_rules(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False
        )
        # fns = gs + fs1 + fs2 → 3 terms → 4 rules
        assert len(rules) == 4

    def test_two_external_with_friction_emits_five_rules(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        # fns = gs + fs_friction + fs1 + fs2 → 4 terms → 5 rules
        assert len(rules) == 5

    def test_family(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1,), start="p0", end="p1", body=1, has_friction=True
        )
        assert all(r.family == "inclined_plane.slope_force_sum" for r in rules)

    def test_forward_includes_fs_friction_when_has_friction(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1,), start="p0", end="p1", body=1, has_friction=True
        )
        forward = next(r for r in rules if r.produces.name == "fns")
        needs_names = {ref.name for ref in forward.needs}
        assert "fs_friction" in needs_names
        assert "gs" in needs_names
        assert "fs1" in needs_names

    def test_forward_excludes_fs_friction_when_no_friction(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1,), start="p0", end="p1", body=1, has_friction=False
        )
        forward = next(r for r in rules if r.produces.name == "fns")
        needs_names = {ref.name for ref in forward.needs}
        assert "fs_friction" not in needs_names

    def test_forward_compute_with_friction_two_external(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        forward = next(r for r in rules if r.produces.name == "fns")
        # fns = gs + fs_friction + fs1 + fs2
        result = forward.compute_fn(**{"gs": 5.0, "fs_friction": -2.0, "fs1": 1.0, "fs2": 0.5})
        assert result == pytest.approx(5.0 - 2.0 + 1.0 + 0.5)

    def test_inverse_solve_fs1(self) -> None:
        rules = inclined_slope_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        r = next(r for r in rules if r.produces.name == "fs1")
        # fs1 = fns - gs - fs_friction - fs2
        result = r.compute_fn(**{"fns": 5.0, "gs": 5.0, "fs_friction": -2.0, "fs2": 0.5})
        assert result == pytest.approx(5.0 - 5.0 - -2.0 - 0.5)


# ======================================================================
# inclined_fs_friction_down_rules / up_rules
# ======================================================================
class TestInclinedFsFrictionDown:
    def test_two_rules(self) -> None:
        rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        assert len(rules) == 2

    def test_family(self) -> None:
        rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.fs_friction_down" for r in rules)

    def test_forward_negative(self) -> None:
        rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fs_friction")
        assert r.compute_fn(f=5.0) == -5.0

    def test_inverse_f_from_negative_fs_friction(self) -> None:
        rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fs_friction=-5.0) == 5.0

    def test_inverse_zero_passes(self) -> None:
        rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fs_friction=0.0) == 0.0

    def test_inverse_positive_input_raises(self) -> None:
        rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        with pytest.raises(ValueError, match="sliding_down"):
            r.compute_fn(fs_friction=5.0)


class TestInclinedFsFrictionUp:
    def test_two_rules(self) -> None:
        rules = inclined_fs_friction_up_rules("p0", "p1", body=1)
        assert len(rules) == 2

    def test_family(self) -> None:
        rules = inclined_fs_friction_up_rules("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.fs_friction_up" for r in rules)

    def test_forward_positive(self) -> None:
        rules = inclined_fs_friction_up_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fs_friction")
        assert r.compute_fn(f=5.0) == 5.0

    def test_inverse_f_from_positive_fs_friction(self) -> None:
        rules = inclined_fs_friction_up_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fs_friction=5.0) == 5.0

    def test_inverse_zero_passes(self) -> None:
        rules = inclined_fs_friction_up_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fs_friction=0.0) == 0.0

    def test_inverse_negative_input_raises(self) -> None:
        rules = inclined_fs_friction_up_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        with pytest.raises(ValueError, match="sliding_up"):
            r.compute_fn(fs_friction=-5.0)


# ======================================================================
# inclined_frame_force_decomposition_rules — 6 variants per index (OD-6)
# ======================================================================
class TestInclinedFrameForceDecomposition:
    def test_six_variants(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        assert len(rules) == 6

    def test_family(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        assert all(r.family == "inclined_plane.slope_force_decomposition" for r in rules)

    def test_forward_fsi_from_fxi_fyi_phi(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fs1")
        # Post-PR-A6 (closes finding 1.7): fsi = fxi·cos(phi) − fyi·sin(phi)
        # under OD-2 (+s = down-slope). fxi=1, fyi=0, phi=0° → fsi = 1 (unchanged
        # — fy=0 makes the changed term zero).
        assert r.compute_fn(fx=1.0, fy=0.0, phi=0.0) == pytest.approx(1.0)
        # fxi=0, fyi=1, phi=90° → fsi = 0·cos(90°) − 1·sin(90°) = −1
        # (sign flipped from the pre-PR-A6 +1 — this exposes the convention).
        assert r.compute_fn(fx=0.0, fy=1.0, phi=90.0) == pytest.approx(-1.0)

    def test_forward_fni_from_fxi_fyi_phi(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fn1")
        # Post-PR-A6: fni = −fxi·sin(phi) − fyi·cos(phi); fxi=1, fyi=0, phi=90°
        # → fni = −1·sin(90°) − 0·cos(90°) = −1 (sign flipped from the pre-PR-A6 +1).
        assert r.compute_fn(fx=1.0, fy=0.0, phi=90.0) == pytest.approx(-1.0)

    def test_inverse_fxi_from_fsi_fyi_phi(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        # Post-PR-A6: fxi = (fsi + fyi·sin(phi)) / cos(phi); fsi=1, fyi=0, phi=0°
        # → fxi = 1 (unchanged — fy=0 makes the changed term zero).
        r = next(
            r
            for r in rules
            if r.produces.name == "fx1" and {ref.name for ref in r.needs} == {"fs1", "fy1", "phi"}
        )
        assert r.compute_fn(fs=1.0, fy=0.0, phi=0.0) == pytest.approx(1.0)

    def test_inverse_fxi_from_fsi_guard_at_90deg(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "fx1" and {ref.name for ref in r.needs} == {"fs1", "fy1", "phi"}
        )
        with pytest.raises(ValueError, match="cos"):
            r.compute_fn(fs=1.0, fy=0.0, phi=90.0)

    def test_inverse_fyi_from_fsi_fxi_phi(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        # Post-PR-A6: fyi = (fxi·cos(phi) − fsi) / sin(phi); fsi=1, fxi=0, phi=90°
        # → fyi = (0 − 1) / 1 = −1 (sign flipped from the pre-PR-A6 +1).
        r = next(
            r
            for r in rules
            if r.produces.name == "fy1" and {ref.name for ref in r.needs} == {"fs1", "fx1", "phi"}
        )
        assert r.compute_fn(fs=1.0, fx=0.0, phi=90.0) == pytest.approx(-1.0)

    def test_inverse_fyi_from_fsi_guard_at_0deg(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "fy1" and {ref.name for ref in r.needs} == {"fs1", "fx1", "phi"}
        )
        with pytest.raises(ValueError, match="sin"):
            r.compute_fn(fs=1.0, fx=0.0, phi=0.0)

    def test_inverse_fxi_from_fni_fyi_phi(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        # Post-PR-A6: fxi = −(fni + fyi·cos(phi)) / sin(phi); fni=1, fyi=0, phi=90°
        # → fxi = −(1 + 0) / 1 = −1 (sign flipped from the pre-PR-A6 +1).
        r = next(
            r
            for r in rules
            if r.produces.name == "fx1" and {ref.name for ref in r.needs} == {"fn1", "fy1", "phi"}
        )
        assert r.compute_fn(fn=1.0, fy=0.0, phi=90.0) == pytest.approx(-1.0)

    def test_inverse_fxi_from_fni_guard_at_0deg(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "fx1" and {ref.name for ref in r.needs} == {"fn1", "fy1", "phi"}
        )
        with pytest.raises(ValueError, match="sin"):
            r.compute_fn(fn=1.0, fy=0.0, phi=0.0)

    def test_inverse_fyi_from_fni_fxi_phi(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        # Post-PR-A6: fyi = −(fni + fxi·sin(phi)) / cos(phi); fxi=0, fni=−1, phi=0°
        # → fyi = −(−1 + 0) / 1 = 1 (unchanged — fx=0 makes the changed term zero).
        r = next(
            r
            for r in rules
            if r.produces.name == "fy1" and {ref.name for ref in r.needs} == {"fn1", "fx1", "phi"}
        )
        assert r.compute_fn(fn=-1.0, fx=0.0, phi=0.0) == pytest.approx(1.0)

    def test_inverse_fyi_from_fni_guard_at_90deg(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "fy1" and {ref.name for ref in r.needs} == {"fn1", "fx1", "phi"}
        )
        with pytest.raises(ValueError, match="cos"):
            r.compute_fn(fn=1.0, fx=0.0, phi=90.0)

    def test_higher_index(self) -> None:
        rules = inclined_frame_force_decomposition_rules(i=3, start="p0", end="p1", body=1)
        produced = {r.produces.name for r in rules}
        assert produced == {"fs3", "fn3", "fx3", "fy3"}

    # ------------------------------------------------------------------
    # PR-A6 lock-in: gravity-consistency at non-degenerate phi
    # (closes findings 1.7 + 8.1 of post-implementation review 2026-05-04)
    # ------------------------------------------------------------------
    def test_phi_30_gravity_consistency_with_gs_gn(self) -> None:
        """The most important regression test of PR-A6.

        At a non-degenerate angle (φ=30°) with gravity-shaped input
        (fx=0, fy=−9.81), the slope-frame forward formulas of
        `inclined_frame_force_decomposition_rules` MUST produce the same
        signed components as `inclined_gravity_decomposition_rules`. Both
        live under the OD-2 convention (+s = down-slope, +n = into-surface).

        Pre-PR-A6 the test would FAIL: the old `fs = fx·cos(phi) + fy·sin(phi)`
        produced fs = −g·sin(30°) ≈ −4.905, the negative of gs = +g·sin(30°).
        That sign split is the bug closed by PR-A6. The previous test suite
        only exercised degenerate angles (φ=0° / φ=90°) where the bug was
        invisible.
        """
        # Frame decomposition rules (the family being fixed in PR-A6).
        frame_rules = inclined_frame_force_decomposition_rules(
            i=1, start="launch_0", end="contact_1", body=1
        )
        fs_rule = next(
            r for r in frame_rules
            if r.produces.name == "fs1" and r.input_names == ("fx", "fy", "phi")
        )
        fn_rule = next(
            r for r in frame_rules
            if r.produces.name == "fn1" and r.input_names == ("fx", "fy", "phi")
        )

        # Gravity decomposition rules (the already-correct reference family).
        gravity_rules = inclined_gravity_decomposition_rules(
            start="launch_0", end="contact_1", body=1
        )
        gs_rule = next(
            r for r in gravity_rules
            if r.produces.name == "gs" and r.input_names == ("g", "phi")
        )
        gn_rule = next(
            r for r in gravity_rules
            if r.produces.name == "gn" and r.input_names == ("g", "phi")
        )

        # Apply gravity-shaped input (fx=0, fy=-g) at phi=30°.
        g_scalar = 9.81
        phi = 30.0
        fs_value = fs_rule.compute_fn(fx=0.0, fy=-g_scalar, phi=phi)
        fn_value = fn_rule.compute_fn(fx=0.0, fy=-g_scalar, phi=phi)
        gs_value = gs_rule.compute_fn(g=g_scalar, phi=phi)
        gn_value = gn_rule.compute_fn(g=g_scalar, phi=phi)

        # Both axes must agree, AND match the closed-form physics expectation.
        expected_gs = g_scalar * math.sin(math.radians(phi))
        expected_gn = g_scalar * math.cos(math.radians(phi))
        assert math.isclose(fs_value, gs_value, abs_tol=1e-9), (
            f"slope-frame convention split: fs={fs_value} vs gs={gs_value}"
        )
        assert math.isclose(fn_value, gn_value, abs_tol=1e-9), (
            f"perp-frame convention split: fn={fn_value} vs gn={gn_value}"
        )
        assert math.isclose(fs_value, expected_gs, abs_tol=1e-9)
        assert math.isclose(fn_value, expected_gn, abs_tol=1e-9)

    def test_phi_30_horizontal_force_slope_component(self) -> None:
        """Sanity counterpart at a non-degenerate angle.

        A horizontal applied force (fx=F, fy=0) on a phi=30° incline
        should project onto the down-slope axis as +F·cos(30°). Pre-PR-A6
        this happened to be correct (because fy=0 made the buggy term zero),
        but pinning it here defends against any future formula change that
        also breaks the horizontal-force case.
        """
        frame_rules = inclined_frame_force_decomposition_rules(
            i=1, start="launch_0", end="contact_1", body=1
        )
        fs_rule = next(
            r for r in frame_rules
            if r.produces.name == "fs1" and r.input_names == ("fx", "fy", "phi")
        )
        fs_value = fs_rule.compute_fn(fx=10.0, fy=0.0, phi=30.0)
        expected = 10.0 * math.cos(math.radians(30.0))
        assert math.isclose(fs_value, expected, abs_tol=1e-9)

    def test_phi_30_round_trip_through_inverse(self) -> None:
        """Forward then inverse must reproduce the original (fx, fy) pair.

        At phi=30°, take a non-trivial (fx=10, fy=−5), compute (fs, fn),
        then invert via the fy-from-fs and fx-from-fs paths. Both should
        recover the original.
        """
        frame_rules = inclined_frame_force_decomposition_rules(
            i=1, start="launch_0", end="contact_1", body=1
        )
        fs_rule = next(
            r for r in frame_rules
            if r.produces.name == "fs1" and r.input_names == ("fx", "fy", "phi")
        )
        fn_rule = next(
            r for r in frame_rules
            if r.produces.name == "fn1" and r.input_names == ("fx", "fy", "phi")
        )
        fx_from_fs_rule = next(
            r for r in frame_rules
            if r.produces.name == "fx1" and {ref.name for ref in r.needs} == {"fs1", "fy1", "phi"}
        )
        fy_from_fs_rule = next(
            r for r in frame_rules
            if r.produces.name == "fy1" and {ref.name for ref in r.needs} == {"fs1", "fx1", "phi"}
        )

        fx_in, fy_in, phi = 10.0, -5.0, 30.0
        fs_val = fs_rule.compute_fn(fx=fx_in, fy=fy_in, phi=phi)
        fn_val = fn_rule.compute_fn(fx=fx_in, fy=fy_in, phi=phi)

        # Recover fx via the (fs, fy, phi) inverse.
        fx_recovered = fx_from_fs_rule.compute_fn(fs=fs_val, fy=fy_in, phi=phi)
        assert math.isclose(fx_recovered, fx_in, abs_tol=1e-9)
        # Recover fy via the (fs, fx, phi) inverse.
        fy_recovered = fy_from_fs_rule.compute_fn(fs=fs_val, fx=fx_in, phi=phi)
        assert math.isclose(fy_recovered, fy_in, abs_tol=1e-9)
        # Sanity: fn was computed but not asserted here — the (fn, *)
        # inverses are exercised by their own tests above.
        assert math.isfinite(fn_val)


# ======================================================================
# inclined_kinematics_const_accel_laws + uniform_laws — delegation
# ======================================================================
class TestInclinedKinematicsConstAccel:
    def test_thirteen_rules(self) -> None:
        rules = inclined_kinematics_const_accel_laws("p0", "p1", body=1)
        # Same shape as core_laws._kinematics_1d_const_accel
        assert len(rules) == 13

    def test_family(self) -> None:
        rules = inclined_kinematics_const_accel_laws("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.kinematics_const_accel" for r in rules)

    def test_uses_slope_quantities(self) -> None:
        """Slope-frame: vs (state), as / ds (segment)."""
        rules = inclined_kinematics_const_accel_laws("p0", "p1", body=1)
        produced_names = {r.produces.name for r in rules}
        assert "vs" in produced_names
        assert "as" in produced_names
        assert "ds" in produced_names
        # No flat-frame quantities leak through
        assert "vx" not in produced_names
        assert "ax" not in produced_names
        assert "dx" not in produced_names

    def test_velocity_update_compute(self) -> None:
        """vs_end = vs_start + as·dt"""
        rules = inclined_kinematics_const_accel_laws("p0", "p1", body=1)
        # forward velocity update has 3 inputs (vel_start, acc, dt) and produces vs at end
        r = next(
            r
            for r in rules
            if r.produces.name == "vs"
            and r.produces.phase == "p1"
            and len(r.needs) == 3
            and {ref.name for ref in r.needs} == {"vs", "as", "dt"}
        )
        assert r.compute_fn(**{"vel_start": 0.0, "acc": 2.0, "dt": 5.0}) == 10.0


class TestInclinedKinematicsUniform:
    def test_five_rules(self) -> None:
        rules = inclined_kinematics_uniform_laws("p0", "p1", body=1)
        assert len(rules) == 5

    def test_family(self) -> None:
        rules = inclined_kinematics_uniform_laws("p0", "p1", body=1)
        assert all(r.family == "inclined_plane.kinematics_uniform" for r in rules)

    def test_uses_slope_quantities(self) -> None:
        rules = inclined_kinematics_uniform_laws("p0", "p1", body=1)
        produced_names = {r.produces.name for r in rules}
        assert produced_names == {"vs", "ds", "dt"}
        # No flat-frame quantities leak through
        assert "vx" not in produced_names
        assert "dx" not in produced_names


# ======================================================================
# inclined_velocity_magnitude_definition / sign_down / sign_up
# ======================================================================
class TestInclinedVelocityMagnitudeDefinition:
    def test_one_rule(self) -> None:
        rules = inclined_velocity_magnitude_definition_rules(phase="p0", body=1)
        assert len(rules) == 1

    def test_family(self) -> None:
        rules = inclined_velocity_magnitude_definition_rules(phase="p0", body=1)
        assert rules[0].family == "inclined_plane.velocity_magnitude_definition"

    def test_produces_vm_state(self) -> None:
        rules = inclined_velocity_magnitude_definition_rules(phase="p0", body=1)
        r = rules[0]
        assert r.produces.name == "vm"
        assert r.produces.phase == "p0"
        assert r.produces.is_state

    def test_compute_positive_vs(self) -> None:
        rules = inclined_velocity_magnitude_definition_rules(phase="p0", body=1)
        # vm = sqrt(vs²) = |vs|; vs=+5 → vm=5
        assert rules[0].compute_fn(vs=5.0) == pytest.approx(5.0)

    def test_compute_negative_vs(self) -> None:
        rules = inclined_velocity_magnitude_definition_rules(phase="p0", body=1)
        # vs=-5 → vm = sqrt(25) = 5
        assert rules[0].compute_fn(vs=-5.0) == pytest.approx(5.0)

    def test_compute_zero(self) -> None:
        rules = inclined_velocity_magnitude_definition_rules(phase="p0", body=1)
        assert rules[0].compute_fn(vs=0.0) == 0.0


class TestInclinedVelocitySignDown:
    def test_one_rule(self) -> None:
        rules = inclined_velocity_sign_down_rules(phase="p0", body=1)
        assert len(rules) == 1

    def test_family(self) -> None:
        rules = inclined_velocity_sign_down_rules(phase="p0", body=1)
        assert rules[0].family == "inclined_plane.velocity_sign_down"

    def test_produces_vs(self) -> None:
        rules = inclined_velocity_sign_down_rules(phase="p0", body=1)
        assert rules[0].produces.name == "vs"

    def test_compute_positive(self) -> None:
        # OD-2: sliding_down ⇒ vs > 0 ⇒ vs = +vm
        rules = inclined_velocity_sign_down_rules(phase="p0", body=1)
        assert rules[0].compute_fn(vm=5.0) == 5.0


class TestInclinedVelocitySignUp:
    def test_one_rule(self) -> None:
        rules = inclined_velocity_sign_up_rules(phase="p0", body=1)
        assert len(rules) == 1

    def test_family(self) -> None:
        rules = inclined_velocity_sign_up_rules(phase="p0", body=1)
        assert rules[0].family == "inclined_plane.velocity_sign_up"

    def test_produces_vs(self) -> None:
        rules = inclined_velocity_sign_up_rules(phase="p0", body=1)
        assert rules[0].produces.name == "vs"

    def test_compute_negative(self) -> None:
        # OD-2: sliding_up ⇒ vs < 0 ⇒ vs = -vm
        rules = inclined_velocity_sign_up_rules(phase="p0", body=1)
        assert rules[0].compute_fn(vm=5.0) == -5.0


# ======================================================================
# Family naming + atomic decomposition
# ======================================================================
class TestFamilyNaming:
    def test_all_emitted_use_inclined_plane_prefix(self) -> None:
        all_rules = (
            inclined_gravity_decomposition_rules("p0", "p1", 1)
            + inclined_path_geometry_rules("p0", "p1", 1)
            + inclined_perp_force_sum_rules((1, 2), "p0", "p1", 1)
            + inclined_perp_equilibrium_rules("p0", "p1", 1)
            + inclined_newton_perp_rules("p0", "p1", 1)
            + inclined_newton_slope_rules("p0", "p1", 1)
            + inclined_slope_force_sum_rules((1,), "p0", "p1", 1, has_friction=True)
            + inclined_fs_friction_down_rules("p0", "p1", 1)
            + inclined_fs_friction_up_rules("p0", "p1", 1)
            + inclined_frame_force_decomposition_rules(1, "p0", "p1", 1)
            + inclined_kinematics_const_accel_laws("p0", "p1", 1)
            + inclined_kinematics_uniform_laws("p0", "p1", 1)
            + inclined_velocity_magnitude_definition_rules("p0", 1)
            + inclined_velocity_sign_down_rules("p0", 1)
            + inclined_velocity_sign_up_rules("p0", 1)
        )
        for r in all_rules:
            assert r.family.startswith("inclined_plane."), (
                f"Family {r.family} must use inclined_plane.* taxonomy"
            )


# ======================================================================
# Variant-id stability + determinism
# ======================================================================
class TestVariantIdStability:
    def test_gravity_decomposition_ids_stable(self) -> None:
        a = inclined_gravity_decomposition_rules("p0", "p1", 1)
        b = inclined_gravity_decomposition_rules("p0", "p1", 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_perp_force_sum_ids_differ_per_arity(self) -> None:
        a = inclined_perp_force_sum_rules((), "p0", "p1", 1)
        b = inclined_perp_force_sum_rules((1,), "p0", "p1", 1)
        c = inclined_perp_force_sum_rules((1, 2), "p0", "p1", 1)
        assert {r.id for r in a}.isdisjoint({r.id for r in b})
        assert {r.id for r in b}.isdisjoint({r.id for r in c})

    def test_slope_force_sum_ids_differ_per_friction(self) -> None:
        a = inclined_slope_force_sum_rules((1, 2), "p0", "p1", 1, has_friction=True)
        b = inclined_slope_force_sum_rules((1, 2), "p0", "p1", 1, has_friction=False)
        assert {r.id for r in a}.isdisjoint({r.id for r in b})

    def test_decomposition_ids_differ_per_index(self) -> None:
        a = inclined_frame_force_decomposition_rules(1, "p0", "p1", 1)
        b = inclined_frame_force_decomposition_rules(2, "p0", "p1", 1)
        assert {r.id for r in a}.isdisjoint({r.id for r in b})


# ======================================================================
# OD-2 sign convention pin: ds > 0 ⇒ dy < 0; ds < 0 ⇒ dy > 0
# ======================================================================
class TestOD2SignConvention:
    def test_descending_motion_negative_dy_positive_ds(self) -> None:
        """ds > 0 (down the slope) ⇒ dy < 0 (descending in world frame)."""
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "dy")
        # ds=+10, phi=30° (down slope) ⇒ dy = -5 (descended 5m)
        assert r.compute_fn(ds=10.0, phi=30.0) == pytest.approx(-5.0)

    def test_ascending_motion_positive_dy_negative_ds(self) -> None:
        """ds < 0 (up the slope) ⇒ dy > 0 (ascending in world frame)."""
        rules = inclined_path_geometry_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "dy")
        assert r.compute_fn(ds=-10.0, phi=30.0) == pytest.approx(+5.0)


# ======================================================================
# Smoke — slope-frame Newton chain: gs + fs_friction (down) → fns → as
# ======================================================================
class TestSlopePhysicalSanity:
    def test_chain_gs_fs_friction_to_as(self) -> None:
        """body sliding down: gs=+5, friction f=+1 ⇒ fs_friction=-1 ⇒ fns=4 ⇒ as=fns/m."""
        # sliding_down: fs_friction = -f
        fric_rules = inclined_fs_friction_down_rules("p0", "p1", body=1)
        fric = next(r for r in fric_rules if r.produces.name == "fs_friction")
        fs_friction = fric.compute_fn(f=1.0)
        assert fs_friction == -1.0

        # slope_force_sum: fns = gs + fs_friction (no external)
        sum_rules = inclined_slope_force_sum_rules(
            force_indices=(), start="p0", end="p1", body=1, has_friction=True
        )
        forward = next(r for r in sum_rules if r.produces.name == "fns")
        fns = forward.compute_fn(**{"gs": 5.0, "fs_friction": fs_friction})
        assert fns == pytest.approx(4.0)

        # newton_slope: as = fns / m
        newton_rules = inclined_newton_slope_rules("p0", "p1", body=1)
        as_rule = next(r for r in newton_rules if r.produces.name == "as")
        as_value = as_rule.compute_fn(**{"fns": fns, "m": 2.0})
        assert as_value == pytest.approx(2.0)


# ======================================================================
# Determinism
# ======================================================================
class TestDeterminism:
    @pytest.mark.parametrize(
        "generator",
        [
            lambda: inclined_gravity_decomposition_rules("p0", "p1", 1),
            lambda: inclined_path_geometry_rules("p0", "p1", 1),
            lambda: inclined_perp_force_sum_rules((1,), "p0", "p1", 1),
            lambda: inclined_perp_equilibrium_rules("p0", "p1", 1),
            lambda: inclined_newton_perp_rules("p0", "p1", 1),
            lambda: inclined_newton_slope_rules("p0", "p1", 1),
            lambda: inclined_slope_force_sum_rules((1,), "p0", "p1", 1, has_friction=True),
            lambda: inclined_fs_friction_down_rules("p0", "p1", 1),
            lambda: inclined_fs_friction_up_rules("p0", "p1", 1),
            lambda: inclined_frame_force_decomposition_rules(1, "p0", "p1", 1),
            lambda: inclined_kinematics_const_accel_laws("p0", "p1", 1),
            lambda: inclined_kinematics_uniform_laws("p0", "p1", 1),
            lambda: inclined_velocity_magnitude_definition_rules("p0", 1),
            lambda: inclined_velocity_sign_down_rules("p0", 1),
            lambda: inclined_velocity_sign_up_rules("p0", 1),
        ],
    )
    def test_generator_deterministic(self, generator) -> None:
        a = generator()
        b = generator()
        assert tuple(r.id for r in a) == tuple(r.id for r in b)
