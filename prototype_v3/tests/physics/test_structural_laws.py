"""Tests for `physics/domain/structural_laws.py` — within-body composition.

Per ARCHITECTURE.md §"structural_laws.py":
  - structural_x_composition_rules(start, end, body) — 3 variants per pair
  - structural_y_composition_rules(start, end, body) — 3 variants per pair
  - structural_segment_composition_rules(phase_ids, body, segment_rule_families)
      — multi-segment additive (dt, dx, dy, ds) with ds gated per-span
  - constant_segment_quantity_linking_rules(qty_name, family_name, segments, body)
      — generic bidirectional linker

Tests stay parametric on phase names — the module is structural-identity
only; no physics gating logic lives here.
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.structural_laws import (
    constant_segment_quantity_linking_rules,
    structural_segment_composition_rules,
    structural_x_composition_rules,
    structural_y_composition_rules,
)


# ======================================================================
# structural_x_composition_rules — 3 variants per (start, end) pair
# ======================================================================
class TestStructuralXComposition:
    def test_emits_three_variants(self) -> None:
        rules = structural_x_composition_rules(start="p0", end="p1", body=1)
        # forward dx, inverse end-coord, inverse start-coord
        assert len(rules) == 3

    def test_all_three_phases_emit_nine_total(self) -> None:
        """Acceptance: 3 phases ⇒ 3 ordered pairs × 3 variants = 9 rules total."""
        phases = ("p0", "p1", "p2")
        all_rules = ()
        for i in range(len(phases)):
            for j in range(i + 1, len(phases)):
                all_rules += structural_x_composition_rules(phases[i], phases[j], 1)
        assert len(all_rules) == 9

    def test_family_structural_x_composition(self) -> None:
        rules = structural_x_composition_rules(start="p0", end="p1", body=1)
        assert all(r.family == "structural.x_composition" for r in rules)

    def test_forward_solves_dx(self) -> None:
        rules = structural_x_composition_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "dx" and r.produces.is_segment)
        # dx = x_end - x_start
        assert r.compute_fn(**{"x_start": 2.0, "x_end": 7.0}) == 5.0

    def test_inverse_solves_x_end(self) -> None:
        rules = structural_x_composition_rules(start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "x" and r.produces.phase == "p1" and r.produces.end_phase is None
        )
        # x_end = x_start + dx
        assert r.compute_fn(**{"x_start": 2.0, "dx": 5.0}) == 7.0

    def test_inverse_solves_x_start(self) -> None:
        rules = structural_x_composition_rules(start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "x" and r.produces.phase == "p0" and r.produces.end_phase is None
        )
        # x_start = x_end - dx
        assert r.compute_fn(**{"x_end": 7.0, "dx": 5.0}) == 2.0

    def test_works_with_semantic_phase_names(self) -> None:
        rules = structural_x_composition_rules(start="contact_0", end="release_1", body=1)
        forward = next(r for r in rules if r.produces.name == "dx")
        assert forward.produces.phase == "contact_0"
        assert forward.produces.end_phase == "release_1"

    def test_different_body_yields_different_ids(self) -> None:
        a = structural_x_composition_rules("p0", "p1", 1)
        b = structural_x_composition_rules("p0", "p1", 2)
        assert {r.id for r in a}.isdisjoint({r.id for r in b})


# ======================================================================
# structural_y_composition_rules — symmetric to x
# ======================================================================
class TestStructuralYComposition:
    def test_emits_three_variants(self) -> None:
        rules = structural_y_composition_rules(start="p0", end="p1", body=1)
        assert len(rules) == 3

    def test_family_structural_y_composition(self) -> None:
        rules = structural_y_composition_rules(start="p0", end="p1", body=1)
        assert all(r.family == "structural.y_composition" for r in rules)

    def test_forward_solves_dy(self) -> None:
        rules = structural_y_composition_rules(start="p0", end="p1", body=1)
        r = next(r for r in rules if r.produces.name == "dy" and r.produces.is_segment)
        assert r.compute_fn(**{"y_start": 1.0, "y_end": 4.0}) == 3.0

    def test_inverse_solves_y_end(self) -> None:
        rules = structural_y_composition_rules(start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "y" and r.produces.phase == "p1" and r.produces.end_phase is None
        )
        assert r.compute_fn(**{"y_start": 1.0, "dy": 3.0}) == 4.0

    def test_inverse_solves_y_start(self) -> None:
        rules = structural_y_composition_rules(start="p0", end="p1", body=1)
        r = next(
            r
            for r in rules
            if r.produces.name == "y" and r.produces.phase == "p0" and r.produces.end_phase is None
        )
        assert r.compute_fn(**{"y_end": 4.0, "dy": 3.0}) == 1.0


# ======================================================================
# structural_segment_composition_rules — multi-segment additive
# ======================================================================
class TestStructuralSegmentComposition:
    def test_two_phases_emits_no_spanning_rules(self) -> None:
        """j > i+1 means span >= 2 sub-segments; 2 phases means no such span exists."""
        rules = structural_segment_composition_rules(phase_ids=("p0", "p1"), body=1, segment_rule_families={})
        assert rules == ()

    def test_three_phases_no_inclined_emits_kinematic_plus_work_axes(self) -> None:
        """3 phases → 1 spanning pair (p0,p2). Ungated axes after PR-α
        (2026-05-10) = {dt, dx, dy, W_friction, W_gravity, W_net, W_applied} = 7.
        Each axis emits 1 forward + 2 inverses = 3 rules. Total = 7 × 3 = 21.
        ds is excluded (no inclined_plane tag in any segment)."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        assert len(rules) == 21

    def test_three_phases_all_inclined_emits_all_axes(self) -> None:
        """All segments inclined → ds spanning emitted alongside the 7
        ungated axes. 8 axes × 3 rules each = 24."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={
                ("p0", "p1"): {"inclined_plane"},
                ("p1", "p2"): {"inclined_plane"},
            },
        )
        assert len(rules) == 24

    def test_three_phases_mixed_skips_ds_for_mixed_span(self) -> None:
        """Mixed flat/inclined → ds spanning skipped (one segment lacks inclined_plane).
        7 ungated axes × 3 rules = 21."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={
                ("p0", "p1"): {"inclined_plane"},
                ("p1", "p2"): set(),  # flat
            },
        )
        assert len(rules) == 21
        # No ds rule produced
        assert all(r.produces.name != "ds" for r in rules)

    def test_family_structural_segment_composition(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"), body=1, segment_rule_families={}
        )
        assert all(r.family == "structural.segment_composition" for r in rules)

    def test_forward_dt_sums_two_subsegments(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"), body=1, segment_rule_families={}
        )
        # forward dt for span (p0,p2)
        forward = next(
            r
            for r in rules
            if r.produces.name == "dt" and r.produces.phase == "p0" and r.produces.end_phase == "p2"
        )
        result = forward.compute_fn(**{"term_0": 1.0, "term_1": 2.0})
        assert result == 3.0

    def test_inverse_solves_first_subsegment(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"), body=1, segment_rule_families={}
        )
        # inverse: produces dt|p0|p1|b1
        inverse = next(
            r
            for r in rules
            if r.produces.name == "dt" and r.produces.phase == "p0" and r.produces.end_phase == "p1"
        )
        # term_0 = whole - term_1 = 5 - 2 = 3
        result = inverse.compute_fn(**{"whole": 5.0, "term_1": 2.0})
        assert result == 3.0

    def test_inverse_solves_second_subsegment(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"), body=1, segment_rule_families={}
        )
        inverse = next(
            r
            for r in rules
            if r.produces.name == "dt" and r.produces.phase == "p1" and r.produces.end_phase == "p2"
        )
        result = inverse.compute_fn(**{"whole": 5.0, "term_0": 3.0})
        assert result == 2.0

    def test_four_phases_emits_all_pair_spans(self) -> None:
        """4 phases → spanning pairs with j>i+1 are: (p0,p2), (p0,p3), (p1,p3) = 3 pairs.
        Per ungated axis: pair (p0,p2) span=2 → 3 rules; (p0,p3) span=3 → 4 rules;
        (p1,p3) span=2 → 3 rules. Per axis = 3+4+3 = 10.
        Post-PR-α (2026-05-10): 7 ungated axes × 10 = 70."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2", "p3"),
            body=1,
            segment_rule_families={
                ("p0", "p1"): set(),
                ("p1", "p2"): set(),
                ("p2", "p3"): set(),
            },
        )
        assert len(rules) == 70

    def test_four_phases_three_segment_span_forward_sums_three_terms(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2", "p3"),
            body=1,
            segment_rule_families={
                ("p0", "p1"): set(),
                ("p1", "p2"): set(),
                ("p2", "p3"): set(),
            },
        )
        forward = next(
            r
            for r in rules
            if r.produces.name == "dx"
            and r.produces.phase == "p0"
            and r.produces.end_phase == "p3"
            and len(r.needs) == 3
        )
        result = forward.compute_fn(**{"term_0": 1.0, "term_1": 2.0, "term_2": 4.0})
        assert result == 7.0

    def test_partial_inclined_span_in_four_phases(self) -> None:
        """4 phases: (p0,p1) and (p1,p2) inclined, (p2,p3) flat.
        ds emitted only for span (p0,p2), NOT for (p0,p3) or (p1,p3)."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2", "p3"),
            body=1,
            segment_rule_families={
                ("p0", "p1"): {"inclined_plane"},
                ("p1", "p2"): {"inclined_plane"},
                ("p2", "p3"): set(),
            },
        )
        ds_rules = [r for r in rules if r.produces.name == "ds"]
        # Only one span valid: (p0, p2) → 3 rules (1 forward + 2 inverses for span=2)
        assert len(ds_rules) == 3
        # All ds rules must reference exactly the (p0,p2) span
        for r in ds_rules:
            if r.produces.end_phase is not None:
                assert (r.produces.phase, r.produces.end_phase) in {("p0", "p2"), ("p0", "p1"), ("p1", "p2")}


# ======================================================================
# constant_segment_quantity_linking_rules — generic bidirectional linker
# ======================================================================
class TestConstantSegmentQuantityLinkingRules:
    def test_two_segments_emits_two_rules(self) -> None:
        """2 segments → 2 directed pairs (a→b, b→a) = 2 rules."""
        rules = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="kinematics.constant_acceleration_link_x",
            segments=(("p0", "p1"), ("p1", "p2")),
            body=1,
        )
        assert len(rules) == 2

    def test_three_segments_emits_six_rules(self) -> None:
        """3 segments → C(3,2)=3 unordered pairs × 2 directions = 6 rules."""
        rules = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="kinematics.constant_acceleration_link_x",
            segments=(("p0", "p1"), ("p1", "p2"), ("p2", "p3")),
            body=1,
        )
        assert len(rules) == 6

    def test_one_segment_emits_no_rules(self) -> None:
        rules = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="kinematics.constant_acceleration_link_x",
            segments=(("p0", "p1"),),
            body=1,
        )
        assert rules == ()

    def test_zero_segments_emits_no_rules(self) -> None:
        rules = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="kinematics.constant_acceleration_link_x",
            segments=(),
            body=1,
        )
        assert rules == ()

    def test_family_passes_through(self) -> None:
        rules = constant_segment_quantity_linking_rules(
            qty_name="as",
            family_name="kinematics.constant_acceleration_link_s",
            segments=(("p0", "p1"), ("p1", "p2")),
            body=1,
        )
        assert all(r.family == "kinematics.constant_acceleration_link_s" for r in rules)

    def test_compute_fn_passes_value_through(self) -> None:
        rules = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="kinematics.constant_acceleration_link_x",
            segments=(("p0", "p1"), ("p1", "p2")),
            body=1,
        )
        for r in rules:
            assert r.compute_fn(source_val=2.5) == 2.5

    def test_links_only_within_supplied_list(self) -> None:
        """Spec line 3391: 'Segments outside the list are never linked.'"""
        rules = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="kinematics.constant_acceleration_link_x",
            segments=(("p0", "p1"), ("p2", "p3")),  # non-adjacent segments
            body=1,
        )
        # 2 directed pairs only (no extra rules for the gap p1-p2)
        assert len(rules) == 2
        produced_segments = {(r.produces.phase, r.produces.end_phase) for r in rules}
        assert produced_segments == {("p0", "p1"), ("p2", "p3")}

    def test_quantity_name_passes_through(self) -> None:
        rules_ax = constant_segment_quantity_linking_rules(
            qty_name="ax",
            family_name="fam.x",
            segments=(("p0", "p1"), ("p1", "p2")),
            body=1,
        )
        rules_as = constant_segment_quantity_linking_rules(
            qty_name="as",
            family_name="fam.s",
            segments=(("p0", "p1"), ("p1", "p2")),
            body=1,
        )
        for r in rules_ax:
            assert r.produces.name == "ax"
        for r in rules_as:
            assert r.produces.name == "as"


# ======================================================================
# Family naming + atomic decomposition
# ======================================================================
class TestStructuralLawsFamilyNaming:
    def test_all_emitted_structural_rules_use_structural_prefix(self) -> None:
        all_rules = (
            structural_x_composition_rules("p0", "p1", 1)
            + structural_y_composition_rules("p0", "p1", 1)
            + structural_segment_composition_rules(
                ("p0", "p1", "p2"), 1, {("p0", "p1"): set(), ("p1", "p2"): set()}
            )
        )
        for r in all_rules:
            assert r.family.startswith("structural."), f"Family {r.family} must use structural.* taxonomy"

    def test_atomic_decomposition_one_output_per_rule(self) -> None:
        """RQ-5: each rule produces exactly one quantity."""
        all_rules = (
            structural_x_composition_rules("p0", "p1", 1)
            + structural_y_composition_rules("p0", "p1", 1)
            + structural_segment_composition_rules(
                ("p0", "p1", "p2"),
                1,
                {("p0", "p1"): {"inclined_plane"}, ("p1", "p2"): {"inclined_plane"}},
            )
            + constant_segment_quantity_linking_rules("ax", "fam.x", (("p0", "p1"), ("p1", "p2")), 1)
        )
        from prototype_v3.shared_kernel.domain import QuantityRef

        for r in all_rules:
            assert isinstance(r.produces, QuantityRef)


# ======================================================================
# Determinism
# ======================================================================
class TestDeterminism:
    def test_x_composition_ids_stable(self) -> None:
        a = structural_x_composition_rules("p0", "p1", 1)
        b = structural_x_composition_rules("p0", "p1", 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_segment_composition_ids_stable(self) -> None:
        a = structural_segment_composition_rules(
            ("p0", "p1", "p2"), 1, {("p0", "p1"): set(), ("p1", "p2"): set()}
        )
        b = structural_segment_composition_rules(
            ("p0", "p1", "p2"), 1, {("p0", "p1"): set(), ("p1", "p2"): set()}
        )
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_linking_ids_stable(self) -> None:
        a = constant_segment_quantity_linking_rules("ax", "fam.x", (("p0", "p1"), ("p1", "p2")), 1)
        b = constant_segment_quantity_linking_rules("ax", "fam.x", (("p0", "p1"), ("p1", "p2")), 1)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)


# ======================================================================
# Smoke test — composition chain on 3-phase trajectory
# ======================================================================
class TestStructuralCompositionSmoke:
    def test_dx_through_state_endpoints(self) -> None:
        """Student-natural derivation: dx_AC = x_C − x_A directly from endpoints."""
        rules = structural_x_composition_rules("p0", "p2", 1)
        forward = next(r for r in rules if r.produces.name == "dx")
        assert forward.compute_fn(**{"x_start": 0.0, "x_end": 12.0}) == 12.0

    def test_multi_segment_dt_chain(self) -> None:
        """dt|p0|p2 = dt|p0|p1 + dt|p1|p2 — composition through subsegments."""
        rules = structural_segment_composition_rules(
            ("p0", "p1", "p2"), 1, {("p0", "p1"): set(), ("p1", "p2"): set()}
        )
        forward = next(
            r
            for r in rules
            if r.produces.name == "dt" and r.produces.phase == "p0" and r.produces.end_phase == "p2"
        )
        # term_0 = dt|p0|p1, term_1 = dt|p1|p2
        assert forward.compute_fn(**{"term_0": 1.0, "term_1": 2.0}) == 3.0
