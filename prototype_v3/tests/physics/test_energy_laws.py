"""Tests for `physics/domain/energy_laws.py` — energy + work + conservation.

Per ARCHITECTURE.md §"energy_laws.py" + §RQ-5 (atomic decomposition,
no shortcuts) + §PS-1 (cross-checks vs RQ-4 / OD-3).

12 generators, 12 rule families. All generators are pure functions of
their arguments — gating logic (conservation runs, dynamic force-index
emission) lives in `skill_rules.py` (PR-12). PR-10 emits unconditionally
when called.
"""

from __future__ import annotations

import pytest

from prototype_v3.subject_modules.physics.domain.energy_laws import (
    energy_gravitational_pe_definition_rules,
    energy_kinetic_definition_rules,
    energy_mechanical_conservation_rules,
    energy_mechanical_definition_rules,
    energy_work_applied_sum_rules,
    energy_work_energy_theorem_rules,
    energy_work_external_force_flat_rules,
    energy_work_external_force_inclined_rules,
    energy_work_friction_flat_rules,
    energy_work_friction_inclined_rules,
    energy_work_gravity_rules,
    energy_work_net_sum_rules,
)


# ======================================================================
# energy_kinetic_definition_rules — 3 variants (Ek = ½·m·vm²)
# ======================================================================
class TestEnergyKineticDefinition:
    def test_three_variants(self) -> None:
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        assert all(r.family == "energy.kinetic_definition" for r in rules)

    def test_forward_compute(self) -> None:
        # Ek = ½·m·vm²
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "Ek")
        assert r.compute_fn(m=2.0, vm=10.0) == pytest.approx(100.0)

    def test_inverse_solve_vm(self) -> None:
        # vm = sqrt(2·Ek/m)
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "vm")
        assert r.compute_fn(Ek=100.0, m=2.0) == pytest.approx(10.0)

    def test_inverse_solve_vm_zero_mass_raises(self) -> None:
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "vm")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(Ek=100.0, m=0.0)

    def test_inverse_solve_vm_negative_ek_raises(self) -> None:
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "vm")
        with pytest.raises(ValueError, match="Ek"):
            r.compute_fn(Ek=-10.0, m=2.0)

    def test_inverse_solve_m(self) -> None:
        # m = 2·Ek/vm²
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        assert r.compute_fn(Ek=100.0, vm=10.0) == pytest.approx(2.0)

    def test_inverse_solve_m_zero_vm_raises(self) -> None:
        rules = energy_kinetic_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(Ek=100.0, vm=0.0)


# ======================================================================
# energy_gravitational_pe_definition_rules — 4 variants (Ug = m·g·y)
# ======================================================================
class TestEnergyGravitationalPEDefinition:
    def test_four_variants(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        assert len(rules) == 4

    def test_family(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        assert all(r.family == "energy.gravitational_pe_definition" for r in rules)

    def test_forward_compute(self) -> None:
        # Ug = m·g·y
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "Ug")
        assert r.compute_fn(m=2.0, g=10.0, y=5.0) == pytest.approx(100.0)

    def test_inverse_solve_m(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        # m = Ug/(g·y); Ug=100, g=10, y=5 → m = 2
        assert r.compute_fn(Ug=100.0, g=10.0, y=5.0) == pytest.approx(2.0)

    def test_inverse_solve_m_zero_gy_raises(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "m")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(Ug=100.0, g=0.0, y=5.0)

    def test_inverse_solve_g(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "g")
        assert r.compute_fn(Ug=100.0, m=2.0, y=5.0) == pytest.approx(10.0)

    def test_inverse_solve_g_zero_my_raises(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "g")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(Ug=100.0, m=0.0, y=5.0)

    def test_inverse_solve_y(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "y")
        assert r.compute_fn(Ug=100.0, m=2.0, g=10.0) == pytest.approx(5.0)

    def test_inverse_solve_y_zero_mg_raises(self) -> None:
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "y")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(Ug=100.0, m=2.0, g=0.0)

    def test_signed_y_negative_origin(self) -> None:
        # Ug can be negative when y is below origin
        rules = energy_gravitational_pe_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "Ug")
        assert r.compute_fn(m=2.0, g=10.0, y=-3.0) == pytest.approx(-60.0)


# ======================================================================
# energy_mechanical_definition_rules — 3 variants (Em = Ek + Ug)
# ======================================================================
class TestEnergyMechanicalDefinition:
    def test_three_variants(self) -> None:
        rules = energy_mechanical_definition_rules(phase="p0", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_mechanical_definition_rules(phase="p0", body=1)
        assert all(r.family == "energy.mechanical_definition" for r in rules)

    def test_forward_compute(self) -> None:
        rules = energy_mechanical_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "Em")
        assert r.compute_fn(Ek=100.0, Ug=200.0) == pytest.approx(300.0)

    def test_inverse_solve_ek(self) -> None:
        rules = energy_mechanical_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "Ek")
        assert r.compute_fn(Em=300.0, Ug=200.0) == pytest.approx(100.0)

    def test_inverse_solve_ug(self) -> None:
        rules = energy_mechanical_definition_rules(phase="p0", body=1)
        r = next(r for r in rules if r.produces.name == "Ug")
        assert r.compute_fn(Em=300.0, Ek=100.0) == pytest.approx(200.0)


# ======================================================================
# energy_mechanical_conservation_rules — all-pairs × 2 variants
# ======================================================================
class TestEnergyMechanicalConservation:
    def test_two_phases_two_rules(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1"), body=1)
        # 1 pair × 2 directions = 2 rules
        assert len(rules) == 2

    def test_three_phases_six_rules(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1", "p2"), body=1)
        # C(3,2) = 3 pairs × 2 = 6 rules
        assert len(rules) == 6

    def test_four_phases_twelve_rules(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1", "p2", "p3"), body=1)
        # C(4,2) = 6 pairs × 2 = 12 rules
        assert len(rules) == 12

    def test_one_phase_emits_no_rules(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0",), body=1)
        assert rules == ()

    def test_empty_phases_emits_no_rules(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=(), body=1)
        assert rules == ()

    def test_family(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1"), body=1)
        assert all(r.family == "energy.mechanical_conservation" for r in rules)

    def test_forward_compute_passes_value(self) -> None:
        # Em_end = Em_start
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.phase == "p1" and r.produces.name == "Em")
        assert r.compute_fn(Em=300.0) == 300.0

    def test_reverse_compute_passes_value(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1"), body=1)
        r = next(r for r in rules if r.produces.phase == "p0" and r.produces.name == "Em")
        assert r.compute_fn(Em=300.0) == 300.0

    def test_three_phases_emits_all_pairs(self) -> None:
        rules = energy_mechanical_conservation_rules(phases=("p0", "p1", "p2"), body=1)
        produced_pairs: set[tuple[str | None, str | None]] = set()
        for r in rules:
            # each rule has one need (source Em) and produces (dest Em)
            src_phase = r.needs[0].phase
            dst_phase = r.produces.phase
            produced_pairs.add((src_phase, dst_phase))
        # expect both directions for each unordered pair
        assert produced_pairs == {
            ("p0", "p1"),
            ("p1", "p0"),
            ("p0", "p2"),
            ("p2", "p0"),
            ("p1", "p2"),
            ("p2", "p1"),
        }


# ======================================================================
# energy_work_energy_theorem_rules — 3 variants (W_net = ΔEk)
# ======================================================================
class TestEnergyWorkEnergyTheorem:
    def test_three_variants(self) -> None:
        rules = energy_work_energy_theorem_rules("p0", "p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_work_energy_theorem_rules("p0", "p1", body=1)
        assert all(r.family == "energy.work_energy_theorem" for r in rules)

    def test_forward_solve_ek_end(self) -> None:
        # Ek_end = Ek_start + W_net
        rules = energy_work_energy_theorem_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "Ek" and r.produces.phase == "p1")
        assert r.compute_fn(Ek_start=100.0, W_net=50.0) == 150.0

    def test_inverse_solve_ek_start(self) -> None:
        rules = energy_work_energy_theorem_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "Ek" and r.produces.phase == "p0")
        assert r.compute_fn(Ek_end=150.0, W_net=50.0) == 100.0

    def test_inverse_solve_w_net(self) -> None:
        rules = energy_work_energy_theorem_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_net")
        assert r.compute_fn(Ek_start=100.0, Ek_end=150.0) == 50.0


# ======================================================================
# energy_work_gravity_rules — 9 variants (5 absolute + 4 dy-direct)
# ======================================================================
class TestEnergyWorkGravity:
    def test_nine_variants(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        assert len(rules) == 9

    def test_family(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        assert all(r.family == "energy.work_gravity" for r in rules)

    # ---- Absolute form (5 variants: forward + 4 inverses) ----
    def test_forward_absolute(self) -> None:
        # W_gravity = m·g·(y_start − y_end). Body falls 10m, m=2, g=10 → +200J
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "W_gravity" and {ref.name for ref in r.needs} == {"m", "g", "y"}
        )
        # y_start=10, y_end=0 → W = 2·10·(10-0) = 200
        result = r.compute_fn(m=2.0, g=10.0, y_start=10.0, y_end=0.0)
        assert result == pytest.approx(200.0)

    def test_inverse_absolute_solve_m(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        # 4 absolute inverses; pick the one solving for m with all 4 inputs
        r = next(
            r
            for r in rules
            if r.produces.name == "m" and {ref.name for ref in r.needs} == {"W_gravity", "g", "y"}
        )
        # W_gravity=200, g=10, y_start=10, y_end=0 → m = 200/(10·10) = 2
        result = r.compute_fn(W_gravity=200.0, g=10.0, y_start=10.0, y_end=0.0)
        assert result == pytest.approx(2.0)

    def test_inverse_absolute_solve_m_zero_height_diff_raises(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "m" and {ref.name for ref in r.needs} == {"W_gravity", "g", "y"}
        )
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(W_gravity=200.0, g=10.0, y_start=5.0, y_end=5.0)

    def test_inverse_absolute_solve_y_start(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "y"
            and r.produces.phase == "p0"
            and {ref.name for ref in r.needs} == {"W_gravity", "m", "g", "y"}
        )
        # y_start = W_gravity/(m·g) + y_end = 200/(2·10) + 0 = 10
        result = r.compute_fn(W_gravity=200.0, m=2.0, g=10.0, y_end=0.0)
        assert result == pytest.approx(10.0)

    def test_inverse_absolute_solve_y_end(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "y"
            and r.produces.phase == "p1"
            and {ref.name for ref in r.needs} == {"W_gravity", "m", "g", "y"}
        )
        # y_end = y_start - W_gravity/(m·g) = 10 - 200/20 = 0
        result = r.compute_fn(W_gravity=200.0, m=2.0, g=10.0, y_start=10.0)
        assert result == pytest.approx(0.0)

    # ---- dy-direct form (4 variants: forward + 3 inverses) ----
    def test_forward_dy_direct(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        # W_gravity = -m·g·dy. dy=-10 (falling), m=2, g=10 → +200
        r = next(
            r
            for r in rules
            if r.produces.name == "W_gravity" and {ref.name for ref in r.needs} == {"m", "g", "dy"}
        )
        assert r.compute_fn(m=2.0, g=10.0, dy=-10.0) == pytest.approx(200.0)

    def test_dy_direct_negative_for_ascending(self) -> None:
        # body rises ⇒ dy > 0 ⇒ W_gravity < 0
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "W_gravity" and {ref.name for ref in r.needs} == {"m", "g", "dy"}
        )
        assert r.compute_fn(m=2.0, g=10.0, dy=+5.0) == pytest.approx(-100.0)

    def test_inverse_dy_solve_m(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "m" and {ref.name for ref in r.needs} == {"W_gravity", "g", "dy"}
        )
        # m = -W_gravity/(g·dy); W=200, g=10, dy=-10 → m = -200/(10·-10) = 2
        result = r.compute_fn(W_gravity=200.0, g=10.0, dy=-10.0)
        assert result == pytest.approx(2.0)

    def test_inverse_dy_solve_m_zero_dy_raises(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "m" and {ref.name for ref in r.needs} == {"W_gravity", "g", "dy"}
        )
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(W_gravity=200.0, g=10.0, dy=0.0)

    def test_inverse_dy_solve_g(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "g" and {ref.name for ref in r.needs} == {"W_gravity", "m", "dy"}
        )
        # g = -W_gravity/(m·dy)
        result = r.compute_fn(W_gravity=200.0, m=2.0, dy=-10.0)
        assert result == pytest.approx(10.0)

    def test_inverse_dy_solve_dy(self) -> None:
        rules = energy_work_gravity_rules("p0", "p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "dy" and {ref.name for ref in r.needs} == {"W_gravity", "m", "g"}
        )
        # dy = -W_gravity/(m·g) = -200/20 = -10
        result = r.compute_fn(W_gravity=200.0, m=2.0, g=10.0)
        assert result == pytest.approx(-10.0)


# ======================================================================
# energy_work_friction_flat_rules — 3 variants (W_friction = fx_friction·dx)
# ======================================================================
class TestEnergyWorkFrictionFlat:
    def test_three_variants(self) -> None:
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        assert all(r.family == "energy.work_friction_flat" for r in rules)

    def test_forward_moving_right(self) -> None:
        # moving_right: fx_friction=-f, dx>0 ⇒ W_friction<0 (dissipative)
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_friction")
        assert r.compute_fn(fx_friction=-3.0, dx=10.0) == pytest.approx(-30.0)

    def test_forward_moving_left(self) -> None:
        # moving_left: fx_friction=+f, dx<0 ⇒ W_friction<0 (dissipative)
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_friction")
        assert r.compute_fn(fx_friction=+3.0, dx=-10.0) == pytest.approx(-30.0)

    def test_inverse_solve_dx(self) -> None:
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "dx")
        # dx = W_friction/fx_friction
        assert r.compute_fn(W_friction=-30.0, fx_friction=-3.0) == pytest.approx(10.0)

    def test_inverse_solve_dx_zero_fx_friction_raises(self) -> None:
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "dx")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(W_friction=-30.0, fx_friction=0.0)

    def test_inverse_solve_fx_friction(self) -> None:
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx_friction")
        assert r.compute_fn(W_friction=-30.0, dx=10.0) == pytest.approx(-3.0)

    def test_inverse_solve_fx_friction_zero_dx_raises(self) -> None:
        rules = energy_work_friction_flat_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx_friction")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(W_friction=-30.0, dx=0.0)


# ======================================================================
# energy_work_friction_inclined_rules — 3 variants (W_friction = fs_friction·ds)
# ======================================================================
class TestEnergyWorkFrictionInclined:
    def test_three_variants(self) -> None:
        rules = energy_work_friction_inclined_rules("p0", "p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_work_friction_inclined_rules("p0", "p1", body=1)
        assert all(r.family == "energy.work_friction_inclined" for r in rules)

    def test_forward_sliding_down(self) -> None:
        # OD-2 sliding_down: fs_friction=-f, ds>0 ⇒ W_friction<0
        rules = energy_work_friction_inclined_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_friction")
        assert r.compute_fn(fs_friction=-3.0, ds=10.0) == pytest.approx(-30.0)

    def test_forward_sliding_up(self) -> None:
        # OD-2 sliding_up: fs_friction=+f, ds<0 ⇒ W_friction<0
        rules = energy_work_friction_inclined_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_friction")
        assert r.compute_fn(fs_friction=+3.0, ds=-10.0) == pytest.approx(-30.0)

    def test_inverse_solve_ds(self) -> None:
        rules = energy_work_friction_inclined_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "ds")
        assert r.compute_fn(W_friction=-30.0, fs_friction=-3.0) == pytest.approx(10.0)

    def test_inverse_solve_fs_friction(self) -> None:
        rules = energy_work_friction_inclined_rules("p0", "p1", body=1)
        r = next(r for r in rules if r.produces.name == "fs_friction")
        assert r.compute_fn(W_friction=-30.0, ds=10.0) == pytest.approx(-3.0)


# ======================================================================
# energy_work_external_force_flat_rules — 3 variants per index
# ======================================================================
class TestEnergyWorkExternalForceFlat:
    def test_three_variants(self) -> None:
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        assert all(r.family == "energy.work_external_force_flat" for r in rules)

    def test_forward(self) -> None:
        # W_F1 = fx1 · dx
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_F1")
        assert r.compute_fn(fx=5.0, dx=10.0) == pytest.approx(50.0)

    def test_inverse_solve_dx(self) -> None:
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "dx")
        assert r.compute_fn(W_F=50.0, fx=5.0) == pytest.approx(10.0)

    def test_inverse_solve_dx_zero_fx_raises(self) -> None:
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "dx")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(W_F=50.0, fx=0.0)

    def test_inverse_solve_fx(self) -> None:
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx1")
        assert r.compute_fn(W_F=50.0, dx=10.0) == pytest.approx(5.0)

    def test_inverse_solve_fx_zero_dx_raises(self) -> None:
        rules = energy_work_external_force_flat_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "fx1")
        with pytest.raises(ValueError, match="division"):
            r.compute_fn(W_F=50.0, dx=0.0)

    def test_higher_index(self) -> None:
        rules = energy_work_external_force_flat_rules(i=3, start="p0", end="p1", body=1)
        produced = {r.produces.name for r in rules}
        assert produced == {"W_F3", "fx3", "dx"}


# ======================================================================
# energy_work_external_force_inclined_rules — 3 variants per index, slope frame
# ======================================================================
class TestEnergyWorkExternalForceInclined:
    def test_three_variants(self) -> None:
        rules = energy_work_external_force_inclined_rules(i=1, start="p0", end="p1", body=1)
        assert len(rules) == 3

    def test_family(self) -> None:
        rules = energy_work_external_force_inclined_rules(i=1, start="p0", end="p1", body=1)
        assert all(r.family == "energy.work_external_force_inclined" for r in rules)

    def test_forward(self) -> None:
        # W_F1 = fs1 · ds
        rules = energy_work_external_force_inclined_rules(i=1, start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "W_F1")
        assert r.compute_fn(fs=5.0, ds=10.0) == pytest.approx(50.0)

    def test_uses_slope_frame_quantities(self) -> None:
        rules = energy_work_external_force_inclined_rules(i=1, start="p0", end="p1", body=1)
        produced = {r.produces.name for r in rules}
        # Slope frame: produces ds (not dx) and fs1 (not fx1)
        assert "fs1" in produced
        assert "ds" in produced
        assert "fx1" not in produced
        assert "dx" not in produced

    def test_higher_index(self) -> None:
        rules = energy_work_external_force_inclined_rules(i=2, start="p0", end="p1", body=1)
        produced = {r.produces.name for r in rules}
        assert produced == {"W_F2", "fs2", "ds"}


# ======================================================================
# energy_work_applied_sum_rules — variable arity (W_applied = Σ W_Fi)
# ======================================================================
class TestEnergyWorkAppliedSum:
    def test_zero_forces_returns_empty(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=())
        assert rules == ()

    def test_one_force_emits_two_rules(self) -> None:
        # K=1 → identity W_applied = W_F1 + reverse
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1,))
        assert len(rules) == 2

    def test_two_forces_emits_three_rules(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1, 2))
        # 1 forward + 2 inverses = 3
        assert len(rules) == 3

    def test_three_forces_emits_four_rules(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1, 2, 3))
        # 1 forward + 3 inverses = 4
        assert len(rules) == 4

    def test_family(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1, 2))
        assert all(r.family == "energy.work_applied_sum" for r in rules)

    def test_one_force_forward_identity(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1,))
        forward = next(r for r in rules if r.produces.name == "W_applied")
        assert forward.compute_fn(**{"W_F1": 50.0}) == 50.0

    def test_one_force_reverse_identity(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1,))
        reverse = next(r for r in rules if r.produces.name == "W_F1")
        assert reverse.compute_fn(W_applied=50.0) == 50.0

    def test_two_forces_forward_sum(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1, 2))
        forward = next(r for r in rules if r.produces.name == "W_applied")
        assert forward.compute_fn(**{"W_F1": 30.0, "W_F2": 20.0}) == 50.0

    def test_two_forces_inverse_solves_w_f1(self) -> None:
        rules = energy_work_applied_sum_rules("p0", "p1", body=1, force_indices=(1, 2))
        r = next(r for r in rules if r.produces.name == "W_F1")
        assert r.compute_fn(W_applied=50.0, **{"W_F2": 20.0}) == 30.0


# ======================================================================
# energy_work_net_sum_rules — variable arity (W_net = W_gravity + … + Σ W_Fi)
# ======================================================================
class TestEnergyWorkNetSum:
    def test_no_friction_no_external_emits_two_rules(self) -> None:
        # W_net = W_gravity → identity (1 forward + 1 reverse)
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=False, force_indices=())
        assert len(rules) == 2

    def test_with_friction_no_external_emits_three_rules(self) -> None:
        # W_net = W_gravity + W_friction (2 terms → 3 rules)
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=())
        assert len(rules) == 3

    def test_no_friction_two_external_emits_four_rules(self) -> None:
        # W_net = W_gravity + W_F1 + W_F2 (3 terms → 4 rules)
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=False, force_indices=(1, 2))
        assert len(rules) == 4

    def test_with_friction_two_external_emits_five_rules(self) -> None:
        # W_net = W_gravity + W_friction + W_F1 + W_F2 (4 terms → 5 rules)
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=(1, 2))
        assert len(rules) == 5

    def test_family(self) -> None:
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=(1,))
        assert all(r.family == "energy.work_net_sum" for r in rules)

    def test_forward_compute_full_terms(self) -> None:
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=(1, 2))
        forward = next(r for r in rules if r.produces.name == "W_net")
        result = forward.compute_fn(**{"W_gravity": 200.0, "W_friction": -30.0, "W_F1": 50.0, "W_F2": 10.0})
        assert result == pytest.approx(230.0)

    def test_w_gravity_always_present(self) -> None:
        # Even with no friction and no external forces, W_gravity is in the term list
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=False, force_indices=())
        forward = next(r for r in rules if r.produces.name == "W_net")
        needs_names = {ref.name for ref in forward.needs}
        assert needs_names == {"W_gravity"}

    def test_inverse_solve_w_gravity(self) -> None:
        rules = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=(1,))
        r = next(r for r in rules if r.produces.name == "W_gravity")
        # W_gravity = W_net - W_friction - W_F1
        result = r.compute_fn(**{"W_net": 200.0, "W_friction": -30.0, "W_F1": 50.0})
        assert result == pytest.approx(180.0)

    def test_variant_ids_differ_per_arity_friction_combo(self) -> None:
        a = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=(1, 2))
        b = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=False, force_indices=(1, 2))
        c = energy_work_net_sum_rules("p0", "p1", body=1, has_friction=True, force_indices=(1,))
        assert {r.id for r in a}.isdisjoint({r.id for r in b})
        assert {r.id for r in a}.isdisjoint({r.id for r in c})


# ======================================================================
# Family naming + atomic decomposition (RQ-5)
# ======================================================================
class TestFamilyNaming:
    def test_all_emitted_use_energy_prefix(self) -> None:
        all_rules = (
            energy_kinetic_definition_rules("p0", 1)
            + energy_gravitational_pe_definition_rules("p0", 1)
            + energy_mechanical_definition_rules("p0", 1)
            + energy_mechanical_conservation_rules(("p0", "p1"), 1)
            + energy_work_energy_theorem_rules("p0", "p1", 1)
            + energy_work_gravity_rules("p0", "p1", 1)
            + energy_work_friction_flat_rules("p0", "p1", 1)
            + energy_work_friction_inclined_rules("p0", "p1", 1)
            + energy_work_external_force_flat_rules(1, "p0", "p1", 1)
            + energy_work_external_force_inclined_rules(1, "p0", "p1", 1)
            + energy_work_applied_sum_rules("p0", "p1", 1, (1, 2))
            + energy_work_net_sum_rules("p0", "p1", 1, has_friction=True, force_indices=(1,))
        )
        for r in all_rules:
            assert r.family.startswith("energy."), f"Family {r.family} must use energy.* taxonomy"

    def test_no_v2_monolithic_family(self) -> None:
        """RQ-5: no monolithic `energy.gravity_conservation` family in v3."""
        all_rules = (
            energy_kinetic_definition_rules("p0", 1)
            + energy_gravitational_pe_definition_rules("p0", 1)
            + energy_mechanical_definition_rules("p0", 1)
            + energy_mechanical_conservation_rules(("p0", "p1"), 1)
            + energy_work_energy_theorem_rules("p0", "p1", 1)
            + energy_work_gravity_rules("p0", "p1", 1)
            + energy_work_net_sum_rules("p0", "p1", 1, has_friction=False, force_indices=())
        )
        families = {r.family for r in all_rules}
        # v2 family — must not appear
        assert "energy.gravity_conservation" not in families


class TestAtomicDecompositionRQ5:
    """Pin the atomic-decomposition principle (RQ-5)."""

    def test_no_ek_from_vy_shortcut(self) -> None:
        """`Ek = ½·m·vy²` must NOT be a rule. Ek goes through `vm` only."""
        rules = energy_kinetic_definition_rules("p0", 1)
        for r in rules:
            need_names = {ref.name for ref in r.needs}
            # No rule should take vy directly; Ek-from-velocity goes through vm
            assert "vy" not in need_names
            assert "vx" not in need_names

    def test_no_ek_directly_from_em_y(self) -> None:
        """No shortcut `Ek = Em - m·g·y`. Em → Ek goes through Ug definition."""
        rules = energy_mechanical_definition_rules("p0", 1)
        for r in rules:
            need_names = {ref.name for ref in r.needs}
            # Mechanical decomposition uses Em, Ek, Ug only — no y, m, g
            assert need_names <= {"Em", "Ek", "Ug"}


# ======================================================================
# Variant id stability + determinism
# ======================================================================
class TestVariantIdStability:
    def test_kinetic_definition_ids_stable(self) -> None:
        a = energy_kinetic_definition_rules("p0", 1)
        b = energy_kinetic_definition_rules("p0", 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_kinetic_definition_ids_differ_per_phase(self) -> None:
        a = energy_kinetic_definition_rules("p0", 1)
        b = energy_kinetic_definition_rules("p1", 1)
        assert {r.id for r in a}.isdisjoint({r.id for r in b})

    def test_kinetic_definition_ids_differ_per_body(self) -> None:
        a = energy_kinetic_definition_rules("p0", 1)
        b = energy_kinetic_definition_rules("p0", 2)
        assert {r.id for r in a}.isdisjoint({r.id for r in b})

    def test_work_applied_ids_differ_per_arity(self) -> None:
        a = energy_work_applied_sum_rules("p0", "p1", 1, (1,))
        b = energy_work_applied_sum_rules("p0", "p1", 1, (1, 2))
        c = energy_work_applied_sum_rules("p0", "p1", 1, (1, 2, 3))
        assert {r.id for r in a}.isdisjoint({r.id for r in b})
        assert {r.id for r in b}.isdisjoint({r.id for r in c})


# ======================================================================
# Smoke — energy chain compute_fn integration
# ======================================================================
class TestEnergySmoke:
    def test_free_fall_energy_chain(self) -> None:
        """Δοκιμή compute_fn chain για free-fall: μάζα 2kg, ύψος 30m, g=10.
        Em(top) = Ug(top) = 600; conservation → Em(bottom) = 600;
        Ug(bottom) = 0; Ek(bottom) = 600; vm(bottom) = sqrt(2·600/2) = sqrt(600)."""
        # Ug at top
        ug_rules = energy_gravitational_pe_definition_rules("top", 1)
        ug_fn = next(r for r in ug_rules if r.produces.name == "Ug")
        ug_top = ug_fn.compute_fn(m=2.0, g=10.0, y=30.0)
        assert ug_top == 600.0

        # Em at top = Ek + Ug; Ek_top = 0 (released from rest)
        em_rules = energy_mechanical_definition_rules("top", 1)
        em_forward = next(r for r in em_rules if r.produces.name == "Em")
        em_top = em_forward.compute_fn(Ek=0.0, Ug=ug_top)
        assert em_top == 600.0

        # Conservation: Em_bottom = Em_top
        cons_rules = energy_mechanical_conservation_rules(("top", "bottom"), 1)
        cons = next(r for r in cons_rules if r.produces.phase == "bottom")
        em_bottom = cons.compute_fn(Em=em_top)
        assert em_bottom == 600.0

        # Ek_bottom = Em_bottom - Ug_bottom = 600 - 0 = 600
        em_solve_ek = next(r for r in em_rules if r.produces.name == "Ek")
        ek_bottom = em_solve_ek.compute_fn(Em=em_bottom, Ug=0.0)
        assert ek_bottom == 600.0

        # vm_bottom = sqrt(2·Ek/m)
        ek_rules = energy_kinetic_definition_rules("bottom", 1)
        vm_solve = next(r for r in ek_rules if r.produces.name == "vm")
        vm_bottom = vm_solve.compute_fn(Ek=ek_bottom, m=2.0)
        assert vm_bottom == pytest.approx((600.0) ** 0.5)


# ======================================================================
# Determinism
# ======================================================================
class TestDeterminism:
    @pytest.mark.parametrize(
        "generator",
        [
            lambda: energy_kinetic_definition_rules("p0", 1),
            lambda: energy_gravitational_pe_definition_rules("p0", 1),
            lambda: energy_mechanical_definition_rules("p0", 1),
            lambda: energy_mechanical_conservation_rules(("p0", "p1", "p2"), 1),
            lambda: energy_work_energy_theorem_rules("p0", "p1", 1),
            lambda: energy_work_gravity_rules("p0", "p1", 1),
            lambda: energy_work_friction_flat_rules("p0", "p1", 1),
            lambda: energy_work_friction_inclined_rules("p0", "p1", 1),
            lambda: energy_work_external_force_flat_rules(1, "p0", "p1", 1),
            lambda: energy_work_external_force_inclined_rules(1, "p0", "p1", 1),
            lambda: energy_work_applied_sum_rules("p0", "p1", 1, (1, 2)),
            lambda: energy_work_net_sum_rules("p0", "p1", 1, has_friction=True, force_indices=(1, 2)),
        ],
    )
    def test_generator_deterministic(self, generator) -> None:
        a = generator()
        b = generator()
        assert tuple(r.id for r in a) == tuple(r.id for r in b)
