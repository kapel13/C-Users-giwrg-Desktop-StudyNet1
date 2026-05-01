"""Tests for `physics/domain/dynamics_laws.py` — flat-frame forces (RQ-4).

Per ARCHITECTURE.md §"dynamics_laws.py" + §RQ-4:
  - Carried-over v2 rule generators (newton_axis, weight_magnitude, weight_y, friction_scalar)
  - NEW v3 rule generators:
      force_decomposition_rules (6 variants per index)
      collinear_force_sum_rules (variable arity, with optional fx_friction)
      flat_fy_force_sum_rules / flat_fy_equilibrium_rules / flat_newton_y_rules
      flat_fx_friction_moving_right_rules / flat_fx_friction_moving_left_rules

Tests stay parametric on phase names — no exercise-specific gating logic
inside the law module (gating lives in skill_rules.py per RQ-9).
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.subject_modules.physics.domain.dynamics_laws import (
    collinear_force_sum_rules,
    flat_fx_friction_moving_left_rules,
    flat_fx_friction_moving_right_rules,
    flat_fy_equilibrium_rules,
    flat_fy_force_sum_rules,
    flat_newton_y_rules,
    force_decomposition_rules,
    friction_scalar_laws,
    newton_axis_laws,
    weight_magnitude_laws,
    weight_y_laws,
)


# ======================================================================
# Carried-over v2 rule generators — pinned for regression safety
# ======================================================================
class TestNewtonAxisLaws:
    def test_emits_four_rules_per_phase_pair(self) -> None:
        rules = newton_axis_laws(("p0", "p1"), body=1)
        # 1 phase pair × 4 variants (newton_x forward/inverse + newton_y forward/inverse)
        assert len(rules) == 4

    def test_emits_for_all_ordered_pairs(self) -> None:
        rules = newton_axis_laws(("p0", "p1", "p2"), body=1)
        # 3 ordered pairs (p0,p1), (p0,p2), (p1,p2) × 4 variants = 12
        assert len(rules) == 12

    def test_families_are_dynamics_newton_x_y(self) -> None:
        rules = newton_axis_laws(("p0", "p1"), body=1)
        families = {r.family for r in rules}
        assert families == {"dynamics.newton_x", "dynamics.newton_y"}

    def test_newton_x_forward_compute(self) -> None:
        rules = newton_axis_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.family == "dynamics.newton_x" and r.produces.name == "fnx")
        assert r.compute_fn(m=2.0, ax=3.0) == 6.0

    def test_newton_x_inverse_solves_ax(self) -> None:
        rules = newton_axis_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.family == "dynamics.newton_x" and r.produces.name == "ax")
        assert r.compute_fn(fnx=10.0, m=2.0) == 5.0

    def test_newton_y_forward_and_inverse(self) -> None:
        rules = newton_axis_laws(("p0", "p1"), body=1)
        forward = next(r for r in rules if r.family == "dynamics.newton_y" and r.produces.name == "fny")
        inverse = next(r for r in rules if r.family == "dynamics.newton_y" and r.produces.name == "ay")
        assert forward.compute_fn(m=3.0, ay=4.0) == 12.0
        assert inverse.compute_fn(fny=12.0, m=3.0) == 4.0


class TestWeightMagnitudeLaws:
    def test_emits_three_rules_per_pair(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        assert len(rules) == 3

    def test_family_dynamics_weight_magnitude(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        assert all(r.family == "dynamics.weight_magnitude" for r in rules)

    def test_solve_w(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "w")
        assert r.compute_fn(m=2.0, g=9.81) == pytest.approx(19.62)

    def test_solve_m(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "m")
        assert r.compute_fn(w=20.0, g=10.0) == 2.0

    def test_solve_g(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "g")
        assert r.compute_fn(w=20.0, m=2.0) == 10.0

    def test_solve_m_zero_div_guard(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "m")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(w=20.0, g=0.0)

    def test_solve_g_zero_div_guard(self) -> None:
        rules = weight_magnitude_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "g")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(w=20.0, m=0.0)


class TestWeightYLaws:
    def test_emits_one_rule_per_pair(self) -> None:
        rules = weight_y_laws(("p0", "p1"), body=1)
        assert len(rules) == 1

    def test_family_dynamics_weight_y(self) -> None:
        rules = weight_y_laws(("p0", "p1"), body=1)
        assert rules[0].family == "dynamics.weight_y"

    def test_wy_is_negative_mg(self) -> None:
        rules = weight_y_laws(("p0", "p1"), body=1)
        assert rules[0].compute_fn(m=2.0, g=9.81) == pytest.approx(-19.62)


class TestFrictionScalarLaws:
    def test_emits_three_rules_per_pair(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        assert len(rules) == 3

    def test_family_dynamics_friction(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        assert all(r.family == "dynamics.friction" for r in rules)

    def test_solve_f(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(mu=0.3, n=10.0) == 3.0

    def test_solve_mu(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "mu")
        assert r.compute_fn(f=3.0, n=10.0) == 0.3

    def test_solve_n(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "n")
        assert r.compute_fn(f=3.0, mu=0.3) == 10.0

    def test_solve_n_zero_mu_guard(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "n")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(f=3.0, mu=0.0)

    def test_solve_mu_zero_n_guard(self) -> None:
        rules = friction_scalar_laws(("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.name == "mu")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(f=3.0, n=0.0)


# ======================================================================
# NEW v3 — force_decomposition_rules (6 variants per force index)
# ======================================================================
class TestForceDecompositionRules:
    def test_emits_six_variants(self) -> None:
        rules = force_decomposition_rules(i=1, start="contact_0", end="release_1", body=1)
        assert len(rules) == 6

    def test_family_dynamics_force_decomposition(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        assert all(r.family == "dynamics.force_decomposition" for r in rules)

    def test_forward_fx_from_F_th(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx1")
        # F=10, th=0° → fx = 10·cos(0) = 10
        assert r.compute_fn(F=10.0, th_F=0.0) == pytest.approx(10.0)

    def test_forward_fy_from_F_th(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fy1")
        # F=10, th=90° → fy = 10·sin(90) = 10
        assert r.compute_fn(F=10.0, th_F=90.0) == pytest.approx(10.0)

    def test_inverse_F_from_fx_th(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        # inverse: fx, th → F
        r = next(
            r
            for r in rules
            if r.produces.name == "F1" and "fx1" in r.formula_text and "cos" in r.formula_text
        )
        # fx=8, th=0° → F = 8/cos(0°) = 8
        assert r.compute_fn(fx=8.0, th_F=0.0) == pytest.approx(8.0)

    def test_inverse_F_from_fx_guard_at_90deg(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "F1" and "fx1" in r.formula_text and "cos" in r.formula_text
        )
        with pytest.raises(ValueError, match="cos"):
            r.compute_fn(fx=5.0, th_F=90.0)

    def test_inverse_F_from_fy_th(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "F1" and "fy1" in r.formula_text and "sin" in r.formula_text
        )
        # fy=5, th=90° → F = 5/sin(90°) = 5
        assert r.compute_fn(fy=5.0, th_F=90.0) == pytest.approx(5.0)

    def test_inverse_F_from_fy_guard_at_0deg(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "F1" and "fy1" in r.formula_text and "sin" in r.formula_text
        )
        with pytest.raises(ValueError, match="sin"):
            r.compute_fn(fy=5.0, th_F=0.0)

    def test_inverse_th_from_fx_F(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "th_F1" and "acos" in r.formula_text)
        # fx=10, F=10 → th = acos(1.0) = 0°
        assert r.compute_fn(fx=10.0, F=10.0) == pytest.approx(0.0)

    def test_inverse_th_from_fx_F_vm_zero_guard(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "th_F1" and "acos" in r.formula_text)
        with pytest.raises(ValueError, match="F"):
            r.compute_fn(fx=1.0, F=0.0)

    def test_inverse_th_from_fx_F_domain_error(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "th_F1" and "acos" in r.formula_text)
        with pytest.raises(ValueError, match="acos"):
            r.compute_fn(fx=15.0, F=10.0)  # fx/F > 1

    def test_inverse_th_from_fy_F(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "th_F1" and "asin" in r.formula_text)
        # fy=10, F=10 → th = asin(1.0) = 90°
        assert r.compute_fn(fy=10.0, F=10.0) == pytest.approx(90.0)

    def test_inverse_th_from_fy_F_vm_zero_guard(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "th_F1" and "asin" in r.formula_text)
        with pytest.raises(ValueError, match="F"):
            r.compute_fn(fy=1.0, F=0.0)

    def test_inverse_th_from_fy_F_domain_error(self) -> None:
        rules = force_decomposition_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "th_F1" and "asin" in r.formula_text)
        with pytest.raises(ValueError, match="asin"):
            r.compute_fn(fy=15.0, F=10.0)

    def test_works_with_higher_index(self) -> None:
        rules = force_decomposition_rules(i=3, start="p0", end="p1", body=1)
        produced_names = {r.produces.name for r in rules}
        assert produced_names == {"fx3", "fy3", "F3", "th_F3"}

    def test_works_with_semantic_phase_names(self) -> None:
        rules = force_decomposition_rules(i=1, start="contact_0", end="release_1", body=1)
        first = rules[0]
        assert first.produces.phase == "contact_0"
        assert first.produces.end_phase == "release_1"


# ======================================================================
# NEW v3 — collinear_force_sum_rules (variable arity)
# ======================================================================
class TestCollinearForceSumRules:
    def test_two_forces_no_friction_emits_three_rules(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False
        )
        # 2 force terms → 1 forward + 2 inverses = 3 rules
        assert len(rules) == 3

    def test_two_forces_with_friction_emits_four_rules(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        # 2 force + 1 friction = 3 terms → 1 forward + 3 inverses = 4 rules
        assert len(rules) == 4

    def test_zero_forces_no_friction_returns_empty(self) -> None:
        rules = collinear_force_sum_rules(force_indices=(), start="p0", end="p1", body=1, has_friction=False)
        assert rules == ()

    def test_zero_forces_with_friction_emits_two_rules(self) -> None:
        rules = collinear_force_sum_rules(force_indices=(), start="p0", end="p1", body=1, has_friction=True)
        # fnx = fx_friction → 1 forward + 1 inverse = 2 rules
        assert len(rules) == 2

    def test_family_dynamics_collinear_force_sum(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        assert all(r.family == "dynamics.collinear_force_sum" for r in rules)

    def test_forward_includes_fx_friction_when_has_friction(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        forward = next(r for r in rules if r.produces.name == "fnx")
        needs_names = {ref.name for ref in forward.needs}
        assert needs_names == {"fx_friction", "fx1", "fx2"}

    def test_forward_excludes_fx_friction_when_no_friction(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False
        )
        forward = next(r for r in rules if r.produces.name == "fnx")
        needs_names = {ref.name for ref in forward.needs}
        assert needs_names == {"fx1", "fx2"}
        assert "fx_friction" not in needs_names

    def test_forward_compute_no_friction(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False
        )
        forward = next(r for r in rules if r.produces.name == "fnx")
        # fnx = fx1 + fx2 = 3 + 4 = 7
        result = forward.compute_fn(**{"fx1": 3.0, "fx2": 4.0})
        assert result == 7.0

    def test_forward_compute_with_friction(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        forward = next(r for r in rules if r.produces.name == "fnx")
        # fnx = fx_friction + fx1 + fx2 = -2 + 3 + 4 = 5
        result = forward.compute_fn(**{"fx_friction": -2.0, "fx1": 3.0, "fx2": 4.0})
        assert result == 5.0

    def test_inverse_solves_for_each_term(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False
        )
        produces = [r.produces.name for r in rules]
        # forward produces fnx; inverses produce fx1 and fx2
        assert "fnx" in produces
        assert "fx1" in produces
        assert "fx2" in produces

    def test_inverse_compute_solve_fx1(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False
        )
        r_fx1 = next(r for r in rules if r.produces.name == "fx1")
        # fx1 = fnx - fx2
        result = r_fx1.compute_fn(**{"fnx": 10.0, "fx2": 4.0})
        assert result == 6.0

    def test_inverse_compute_solve_fx_friction(self) -> None:
        rules = collinear_force_sum_rules(
            force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True
        )
        r = next(r for r in rules if r.produces.name == "fx_friction")
        result = r.compute_fn(**{"fnx": 5.0, "fx1": 3.0, "fx2": 4.0})
        assert result == pytest.approx(5.0 - 3.0 - 4.0)

    def test_zero_forces_with_friction_compute(self) -> None:
        rules = collinear_force_sum_rules(force_indices=(), start="p0", end="p1", body=1, has_friction=True)
        forward = next(r for r in rules if r.produces.name == "fnx")
        inverse = next(r for r in rules if r.produces.name == "fx_friction")
        # fnx = fx_friction
        assert forward.compute_fn(**{"fx_friction": -3.0}) == -3.0
        # fx_friction = fnx
        assert inverse.compute_fn(**{"fnx": -3.0}) == -3.0

    def test_variant_ids_encode_arity_and_friction(self) -> None:
        a = collinear_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=True)
        b = collinear_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1, has_friction=False)
        c = collinear_force_sum_rules(force_indices=(1,), start="p0", end="p1", body=1, has_friction=True)
        ids_a = {r.id for r in a}
        ids_b = {r.id for r in b}
        ids_c = {r.id for r in c}
        # Different friction flags → different ids
        assert ids_a.isdisjoint(ids_b)
        # Different arity → different ids
        assert ids_a.isdisjoint(ids_c)


# ======================================================================
# NEW v3 — flat_fy_force_sum_rules (vertical balance with weight + normal)
# ======================================================================
class TestFlatFyForceSumRules:
    def test_zero_forces_emits_three_rules(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        # fny = n - w → 2 terms → 3 rules total (fwd + 2 inverses)
        assert len(rules) == 3

    def test_two_forces_emits_five_rules(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1)
        # fny = n - w + fy1 + fy2 → 4 terms → 5 rules
        assert len(rules) == 5

    def test_family_flat_fy_force_sum(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(1,), start="p0", end="p1", body=1)
        assert all(r.family == "flat.fy_force_sum" for r in rules)

    def test_forward_compute_zero_external(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        forward = next(r for r in rules if r.produces.name == "fny")
        # fny = n - w
        assert forward.compute_fn(**{"n": 100.0, "w": 80.0}) == 20.0

    def test_forward_compute_with_two_external(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1)
        forward = next(r for r in rules if r.produces.name == "fny")
        # fny = n - w + fy1 + fy2
        result = forward.compute_fn(**{"n": 100.0, "w": 80.0, "fy1": 5.0, "fy2": -3.0})
        assert result == pytest.approx(100.0 - 80.0 + 5.0 + -3.0)

    def test_inverse_solves_n_zero_external(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "n")
        # n = fny + w
        assert r.compute_fn(**{"fny": 0.0, "w": 80.0}) == 80.0

    def test_inverse_solves_w_zero_external(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "w")
        # w = n - fny
        assert r.compute_fn(**{"fny": 0.0, "n": 80.0}) == 80.0

    def test_inverse_solves_fy1(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(1, 2), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fy1")
        # fy1 = fny - n + w - fy2
        result = r.compute_fn(**{"fny": 5.0, "n": 100.0, "w": 80.0, "fy2": -3.0})
        assert result == pytest.approx(5.0 - 100.0 + 80.0 - -3.0)

    def test_inverse_solves_n_with_external(self) -> None:
        rules = flat_fy_force_sum_rules(force_indices=(1,), start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "n")
        # n = fny + w - fy1
        result = r.compute_fn(**{"fny": 0.0, "w": 80.0, "fy1": 5.0})
        assert result == pytest.approx(75.0)


# ======================================================================
# NEW v3 — flat_fy_equilibrium_rules (zero-arg, fny = 0)
# ======================================================================
class TestFlatFyEquilibriumRules:
    def test_emits_one_zero_arg_rule(self) -> None:
        rules = flat_fy_equilibrium_rules(start="p0", end="p1", body=1)
        assert len(rules) == 1
        assert rules[0].needs == ()

    def test_family_flat_fy_equilibrium(self) -> None:
        rules = flat_fy_equilibrium_rules(start="p0", end="p1", body=1)
        assert rules[0].family == "flat.fy_equilibrium"

    def test_produces_fny(self) -> None:
        rules = flat_fy_equilibrium_rules(start="p0", end="p1", body=1)
        assert rules[0].produces.name == "fny"

    def test_compute_returns_zero(self) -> None:
        rules = flat_fy_equilibrium_rules(start="p0", end="p1", body=1)
        assert rules[0].compute_fn() == 0.0


# ======================================================================
# NEW v3 — flat_newton_y_rules (fny = m·ay, deferred-gated)
# ======================================================================
class TestFlatNewtonYRules:
    def test_emits_three_rules(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        assert len(rules) == 3

    def test_family_flat_newton_y(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        assert all(r.family == "flat.newton_y" for r in rules)

    def test_forward_compute_fny(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fny")
        assert r.compute_fn(m=2.0, ay=5.0) == 10.0

    def test_inverse_solve_ay(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "ay")
        assert r.compute_fn(fny=10.0, m=2.0) == 5.0

    def test_inverse_solve_m(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        assert r.compute_fn(fny=10.0, ay=5.0) == 2.0

    def test_inverse_solve_ay_zero_div(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "ay")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(fny=10.0, m=0.0)

    def test_inverse_solve_m_zero_div(self) -> None:
        rules = flat_newton_y_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(fny=10.0, ay=0.0)


# ======================================================================
# NEW v3 — flat_fx_friction_moving_right_rules
# ======================================================================
class TestFlatFxFrictionMovingRight:
    def test_emits_two_rules(self) -> None:
        rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        assert len(rules) == 2

    def test_family(self) -> None:
        rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        assert all(r.family == "flat.fx_friction_moving_right" for r in rules)

    def test_forward_fx_friction_negative(self) -> None:
        rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx_friction")
        # fx_friction = -f
        assert r.compute_fn(f=5.0) == -5.0

    def test_inverse_f_from_negative_fx_friction(self) -> None:
        rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        # f = -fx_friction (negative input → positive output)
        assert r.compute_fn(fx_friction=-5.0) == 5.0

    def test_inverse_f_zero_passes(self) -> None:
        rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fx_friction=0.0) == 0.0

    def test_inverse_f_positive_input_raises(self) -> None:
        rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        # fx_friction > 0 contradicts moving_right ⇒ guard raises
        with pytest.raises(ValueError, match="moving_right"):
            r.compute_fn(fx_friction=5.0)


# ======================================================================
# NEW v3 — flat_fx_friction_moving_left_rules
# ======================================================================
class TestFlatFxFrictionMovingLeft:
    def test_emits_two_rules(self) -> None:
        rules = flat_fx_friction_moving_left_rules(start="p0", end="p1", body=1)
        assert len(rules) == 2

    def test_family(self) -> None:
        rules = flat_fx_friction_moving_left_rules(start="p0", end="p1", body=1)
        assert all(r.family == "flat.fx_friction_moving_left" for r in rules)

    def test_forward_fx_friction_positive(self) -> None:
        rules = flat_fx_friction_moving_left_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx_friction")
        # fx_friction = +f
        assert r.compute_fn(f=5.0) == 5.0

    def test_inverse_f_from_positive_fx_friction(self) -> None:
        rules = flat_fx_friction_moving_left_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fx_friction=5.0) == 5.0

    def test_inverse_f_zero_passes(self) -> None:
        rules = flat_fx_friction_moving_left_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        assert r.compute_fn(fx_friction=0.0) == 0.0

    def test_inverse_f_negative_input_raises(self) -> None:
        rules = flat_fx_friction_moving_left_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "f")
        with pytest.raises(ValueError, match="moving_left"):
            r.compute_fn(fx_friction=-5.0)


# ======================================================================
# Family naming — every rule must use dynamics.* or flat.*
# ======================================================================
class TestFamilyNaming:
    def test_all_emitted_families_match_taxonomy(self) -> None:
        all_rules = (
            newton_axis_laws(("p0", "p1"), 1)
            + weight_magnitude_laws(("p0", "p1"), 1)
            + weight_y_laws(("p0", "p1"), 1)
            + friction_scalar_laws(("p0", "p1"), 1)
            + force_decomposition_rules(1, "p0", "p1", 1)
            + collinear_force_sum_rules((1, 2), "p0", "p1", 1, has_friction=True)
            + flat_fy_force_sum_rules((1,), "p0", "p1", 1)
            + flat_fy_equilibrium_rules("p0", "p1", 1)
            + flat_newton_y_rules("p0", "p1", 1)
            + flat_fx_friction_moving_right_rules("p0", "p1", 1)
            + flat_fx_friction_moving_left_rules("p0", "p1", 1)
        )
        for r in all_rules:
            assert r.family.startswith(("dynamics.", "flat.")), (
                f"Family {r.family} must use dynamics.* or flat.* taxonomy"
            )

    def test_no_v2_rough_surface_constraint_families(self) -> None:
        """Per RQ-4: v2's checkpoint_constraints families must NEVER be emitted."""
        all_rules = (
            newton_axis_laws(("p0", "p1"), 1)
            + weight_magnitude_laws(("p0", "p1"), 1)
            + weight_y_laws(("p0", "p1"), 1)
            + friction_scalar_laws(("p0", "p1"), 1)
            + force_decomposition_rules(1, "p0", "p1", 1)
            + collinear_force_sum_rules((1, 2), "p0", "p1", 1, has_friction=True)
            + flat_fy_force_sum_rules((1,), "p0", "p1", 1)
            + flat_fy_equilibrium_rules("p0", "p1", 1)
            + flat_newton_y_rules("p0", "p1", 1)
            + flat_fx_friction_moving_right_rules("p0", "p1", 1)
            + flat_fx_friction_moving_left_rules("p0", "p1", 1)
        )
        families = {r.family for r in all_rules}
        assert "rough_surface.constraint_normal_horizontal" not in families
        assert "rough_surface.constraint_horizontal_net_force" not in families


# ======================================================================
# Variant-id stability + determinism
# ======================================================================
class TestVariantIdStability:
    def test_force_decomposition_ids_stable(self) -> None:
        a = force_decomposition_rules(1, "p0", "p1", 1)
        b = force_decomposition_rules(1, "p0", "p1", 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_force_decomposition_ids_differ_per_index(self) -> None:
        a = force_decomposition_rules(1, "p0", "p1", 1)
        b = force_decomposition_rules(2, "p0", "p1", 1)
        ids_a = {r.id for r in a}
        ids_b = {r.id for r in b}
        assert ids_a.isdisjoint(ids_b)

    def test_force_decomposition_ids_differ_per_body(self) -> None:
        a = force_decomposition_rules(1, "p0", "p1", 1)
        b = force_decomposition_rules(1, "p0", "p1", 2)
        ids_a = {r.id for r in a}
        ids_b = {r.id for r in b}
        assert ids_a.isdisjoint(ids_b)

    def test_flat_fy_force_sum_ids_differ_per_arity(self) -> None:
        a = flat_fy_force_sum_rules((), "p0", "p1", 1)
        b = flat_fy_force_sum_rules((1,), "p0", "p1", 1)
        c = flat_fy_force_sum_rules((1, 2), "p0", "p1", 1)
        ids_a = {r.id for r in a}
        ids_b = {r.id for r in b}
        ids_c = {r.id for r in c}
        assert ids_a.isdisjoint(ids_b)
        assert ids_b.isdisjoint(ids_c)


# ======================================================================
# Smoke test — physical sanity of the flat-frame y-axis chain
# ======================================================================
class TestFlatYAxisPhysicalSanity:
    def test_n_equals_w_in_zero_external_zero_fny(self) -> None:
        """RQ-4 chain: with no external fy and fny=0, n must equal w."""
        rules = flat_fy_force_sum_rules(force_indices=(), start="p0", end="p1", body=1)
        n_rule = next(r for r in rules if r.produces.name == "n")
        # fny=0, w=80 → n = 0 + 80 = 80
        assert n_rule.compute_fn(**{"fny": 0.0, "w": 80.0}) == pytest.approx(80.0)

    def test_n_decreases_with_upward_external_force(self) -> None:
        """Vertical pull upward (fy1>0) reduces n: n = w - fy1."""
        rules = flat_fy_force_sum_rules(force_indices=(1,), start="p0", end="p1", body=1)
        n_rule = next(r for r in rules if r.produces.name == "n")
        # fny=0, w=80, fy1=20 → n = 0 + 80 - 20 = 60
        result = n_rule.compute_fn(**{"fny": 0.0, "w": 80.0, "fy1": 20.0})
        assert result == pytest.approx(60.0)

    def test_friction_negative_in_collinear_sum_when_moving_right(self) -> None:
        """Body moving +x: fx_friction is negative, fnx loses from friction."""
        right_rules = flat_fx_friction_moving_right_rules(start="p0", end="p1", body=1)
        sum_rules = collinear_force_sum_rules(
            force_indices=(1,), start="p0", end="p1", body=1, has_friction=True
        )
        # Manual chain: f=4 → fx_friction = -4, fx1=10 → fnx = -4 + 10 = 6
        fx_fric_rule = next(r for r in right_rules if r.produces.name == "fx_friction")
        forward = next(r for r in sum_rules if r.produces.name == "fnx")
        fx_friction = fx_fric_rule.compute_fn(f=4.0)
        assert fx_friction == -4.0
        result = forward.compute_fn(**{"fx_friction": fx_friction, "fx1": 10.0})
        assert result == pytest.approx(6.0)


# ======================================================================
# Determinism + idempotency
# ======================================================================
class TestDeterminism:
    @pytest.mark.parametrize(
        "generator",
        [
            lambda: newton_axis_laws(("p0", "p1"), 1),
            lambda: weight_magnitude_laws(("p0", "p1"), 1),
            lambda: weight_y_laws(("p0", "p1"), 1),
            lambda: friction_scalar_laws(("p0", "p1"), 1),
            lambda: force_decomposition_rules(1, "p0", "p1", 1),
            lambda: collinear_force_sum_rules((1, 2), "p0", "p1", 1, has_friction=True),
            lambda: flat_fy_force_sum_rules((1,), "p0", "p1", 1),
            lambda: flat_fy_equilibrium_rules("p0", "p1", 1),
            lambda: flat_newton_y_rules("p0", "p1", 1),
            lambda: flat_fx_friction_moving_right_rules("p0", "p1", 1),
            lambda: flat_fx_friction_moving_left_rules("p0", "p1", 1),
        ],
    )
    def test_generator_is_deterministic(self, generator) -> None:
        a = generator()
        b = generator()
        assert tuple(r.id for r in a) == tuple(r.id for r in b)


# ======================================================================
# Trig surfaces — guards must be reachable
# ======================================================================
class TestTrigSurfaceCoverage:
    def test_force_decomposition_works_at_60deg(self) -> None:
        rules = force_decomposition_rules(1, "p0", "p1", 1)
        fx_rule = next(r for r in rules if r.produces.name == "fx1")
        fy_rule = next(r for r in rules if r.produces.name == "fy1")
        assert fx_rule.compute_fn(F=10.0, th_F=60.0) == pytest.approx(10.0 * math.cos(math.radians(60)))
        assert fy_rule.compute_fn(F=10.0, th_F=60.0) == pytest.approx(10.0 * math.sin(math.radians(60)))
