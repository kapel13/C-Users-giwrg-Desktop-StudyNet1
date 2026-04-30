"""Tests for `physics/domain/interaction_rules.py` — N3 + composite Newton.

Per ARCHITECTURE.md §"interaction_rules.py" + §CD-1 (deadlock analysis).

Two generators:
  newton_third_law_linking_rules — per-pair sign-flipped force linking
  composite_system_newton_rules  — connected-component Σ F_ext = (Σm)·a

Per Q3 research: N3 uses single-name `input_names=("f",)`; composite uses
empty `input_names=()` (multi-body, render-string fallback).

Per Q1 research: composite_system_newton_rules takes optional
`segment_force_indices` dict; falls back to internal regex parsing when None.
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import ConfigurationError
from prototype_v3.subject_modules.physics.domain.interaction_rules import (
    composite_system_newton_rules,
    newton_third_law_linking_rules,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    NewtonThirdLawPair,
    ParsedExercise,
    RelationSpec,
    SegmentRegime,
)

# ----------------------------------------------------------------------
# Test fixtures
# ----------------------------------------------------------------------
_FLAT_TAGS = ["contact", "no_friction", "constant_acceleration"]
_INCLINED_TAGS = ["inclined_plane", "no_friction", "constant_acceleration"]


def _two_body_flat_with_n3(*, with_same_ax: bool = True) -> ParsedExercise:
    """2-body flat: F1 on body 1, m1=3, m2=2; bodies linked by N3 + same_ax."""
    seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
    relations: list[RelationSpec] = []
    if with_same_ax:
        relations.append(
            RelationSpec(
                kind="same_ax",
                body_a=1,
                body_b=2,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            )
        )
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
        ],
        known={
            "F1|p0|p1|b1": 20.0,
            "th_F1|p0|p1|b1": 0.0,
            "m|b1": 3.0,
            "m|b2": 2.0,
        },
        goals=[GoalSpec(id="alpha", label="ax", quantity="ax|p0|p1|b1", extra_known={})],
        relations=relations,
        newton_third_law_pairs=[
            NewtonThirdLawPair(
                segment=("p0", "p1"),
                body_a=1,
                force_index_a=2,
                body_b=2,
                force_index_b=1,
            )
        ],
    )


def _three_body_chain() -> ParsedExercise:
    """3-body chain: F1 on body 1; bodies 1-2 and 2-3 linked by N3 + same_ax."""
    seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=b, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg])
            for b in (1, 2, 3)
        ],
        known={
            "F1|p0|p1|b1": 30.0,
            "th_F1|p0|p1|b1": 0.0,
            "m|b1": 2.0,
            "m|b2": 3.0,
            "m|b3": 5.0,
        },
        goals=[GoalSpec(id="alpha", label="ax", quantity="ax|p0|p1|b1", extra_known={})],
        relations=[
            RelationSpec(
                kind="same_ax",
                body_a=1,
                body_b=2,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            ),
            RelationSpec(
                kind="same_ax",
                body_a=2,
                body_b=3,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            ),
        ],
        newton_third_law_pairs=[
            NewtonThirdLawPair(segment=("p0", "p1"), body_a=1, force_index_a=2, body_b=2, force_index_b=1),
            NewtonThirdLawPair(segment=("p0", "p1"), body_a=2, force_index_a=2, body_b=3, force_index_b=1),
        ],
    )


def _four_body_two_components() -> ParsedExercise:
    """4-body, two disjoint components: (1↔2) + (3↔4)."""
    seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=b, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg])
            for b in (1, 2, 3, 4)
        ],
        known={
            "F1|p0|p1|b1": 10.0,
            "th_F1|p0|p1|b1": 0.0,
            "F1|p0|p1|b3": 18.0,
            "th_F1|p0|p1|b3": 0.0,
            "m|b1": 1.0,
            "m|b2": 1.0,
            "m|b3": 2.0,
            "m|b4": 1.0,
        },
        goals=[GoalSpec(id="alpha", label="ax", quantity="ax|p0|p1|b1", extra_known={})],
        relations=[
            RelationSpec(
                kind="same_ax",
                body_a=1,
                body_b=2,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            ),
            RelationSpec(
                kind="same_ax",
                body_a=3,
                body_b=4,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            ),
        ],
        newton_third_law_pairs=[
            NewtonThirdLawPair(segment=("p0", "p1"), body_a=1, force_index_a=2, body_b=2, force_index_b=1),
            NewtonThirdLawPair(segment=("p0", "p1"), body_a=3, force_index_a=2, body_b=4, force_index_b=1),
        ],
    )


def _cross_frame_pair() -> ParsedExercise:
    """Body 1 on flat, body 2 on inclined — N3 between them is invalid."""
    flat = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
    inc = SegmentRegime(from_phase="p0", to_phase="p1", tags=_INCLINED_TAGS)
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[flat]),
            BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[inc]),
        ],
        known={"m|b1": 1.0, "m|b2": 1.0},
        goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
        newton_third_law_pairs=[
            NewtonThirdLawPair(
                segment=("p0", "p1"),
                body_a=1,
                force_index_a=1,
                body_b=2,
                force_index_b=1,
            )
        ],
    )


# ======================================================================
# newton_third_law_linking_rules — flat frame
# ======================================================================
class TestN3FlatFrame:
    def test_emits_four_rules_per_pair(self) -> None:
        """2 axes (x, y) × 2 directions (forward + reverse) = 4 rules."""
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        assert len(rules) == 4

    def test_family(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        assert all(r.family == "cross_body.newton_third_law" for r in rules)

    def test_compute_fn_negates(self) -> None:
        """N3 sign discipline: compute_fn returns -v."""
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        for r in rules:
            assert r.compute_fn(f=5.0) == -5.0
            assert r.compute_fn(f=-3.0) == 3.0

    def test_input_names_single_f(self) -> None:
        """Per Q3 research: N3 uses input_names=('f',), NOT empty."""
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        for r in rules:
            assert r.input_names == ("f",)

    def test_emits_x_and_y_axes(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        produced_names = {r.produces.name for r in rules}
        # N3 pair body_a=1/idx_a=2, body_b=2/idx_b=1: produced are fx2|b1, fx1|b2, fy2|b1, fy1|b2
        assert produced_names == {"fx2", "fx1", "fy2", "fy1"}

    def test_bidirectional(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        # Each pair → forward (a→b) AND reverse (b→a) per axis. Check both produced bodies.
        produced_bodies = {r.produces.body for r in rules}
        assert produced_bodies == {1, 2}


# ======================================================================
# newton_third_law_linking_rules — inclined frame
# ======================================================================
class TestN3InclinedFrame:
    def test_emits_four_rules_inclined(self) -> None:
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_INCLINED_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|p0|p1|b1", extra_known={})],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"),
                    body_a=1,
                    force_index_a=2,
                    body_b=2,
                    force_index_b=1,
                )
            ],
        )
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        # 2 axes (s, n) × 2 directions = 4 rules
        assert len(rules) == 4

    def test_uses_slope_axes(self) -> None:
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_INCLINED_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|p0|p1|b1", extra_known={})],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"),
                    body_a=1,
                    force_index_a=2,
                    body_b=2,
                    force_index_b=1,
                )
            ],
        )
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        produced_names = {r.produces.name for r in rules}
        assert produced_names == {"fs2", "fs1", "fn2", "fn1"}


# ======================================================================
# newton_third_law_linking_rules — cross-frame error
# ======================================================================
class TestN3CrossFrame:
    def test_cross_frame_raises(self) -> None:
        ex = _cross_frame_pair()
        with pytest.raises(ConfigurationError, match="cross-frame"):
            newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)


# ======================================================================
# newton_third_law_linking_rules — empty pairs list
# ======================================================================
class TestN3Empty:
    def test_empty_pairs_returns_empty(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules((), ex)
        assert rules == ()


# ======================================================================
# composite_system_newton_rules — 2-body case
# ======================================================================
class TestComposite2Body:
    def test_emits_rules(self) -> None:
        """2-body, 1 external force, axes=(x,y).
        Per axis: 1 forward + 1 inverse(F) + 2 inverses(m) = 4 rules.
        Total for 2 axes: 8 rules."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        assert len(rules) == 8

    def test_family(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        assert all(r.family == "cross_body.composite_system_newton" for r in rules)

    def test_input_names_empty(self) -> None:
        """Per Q3 research: composite uses input_names=() (multi-body fallback)."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        for r in rules:
            assert r.input_names == ()

    def test_x_axis_forward_compute(self) -> None:
        """ax = (Σ F_ext) / (Σ m). F1=20, m1=3, m2=2 → ax = 20/5 = 4."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        # forward x: produces ax for rep_body=min(component)=1
        forward = next(
            r
            for r in rules
            if r.produces.name == "ax"
            and r.produces.phase == "p0"
            and r.produces.end_phase == "p1"
            and r.produces.body == 1
        )
        # Compute via render-string keys
        kwargs = {
            "fx1|p0|p1|b1": 20.0,
            "m|b1": 3.0,
            "m|b2": 2.0,
        }
        assert forward.compute_fn(**kwargs) == pytest.approx(4.0)

    def test_inverse_solve_force(self) -> None:
        """fx1|b1 = (Σ m) · ax_1 - other_external (no others here, K=1)."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        # inverse: produces fx1|b1
        r = next(r for r in rules if r.produces.name == "fx1" and r.produces.body == 1)
        # fx1 = (m1+m2) * ax = 5*4 = 20
        kwargs = {
            "ax|p0|p1|b1": 4.0,
            "m|b1": 3.0,
            "m|b2": 2.0,
        }
        assert r.compute_fn(**kwargs) == pytest.approx(20.0)

    def test_inverse_solve_mass(self) -> None:
        """m|b1 = (Σ F_ext - sum(other_m)·a) / a (rearrange Σm = ΣF/a)."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        # inverse: produces m|b1
        r = next(r for r in rules if r.produces.name == "m" and r.produces.body == 1)
        # m1 = ΣF/a - m2 = 20/4 - 2 = 3
        kwargs = {
            "ax|p0|p1|b1": 4.0,
            "fx1|p0|p1|b1": 20.0,
            "m|b2": 2.0,
        }
        assert r.compute_fn(**kwargs) == pytest.approx(3.0)


# ======================================================================
# composite_system_newton_rules — 3-body chain (CD-5)
# ======================================================================
class TestComposite3BodyChain:
    def test_single_component_for_chain(self) -> None:
        """3-body chain: bodies 1↔2 and 2↔3 linked → single component {1,2,3}."""
        ex = _three_body_chain()
        rules = composite_system_newton_rules(ex)
        # 3-body, 1 external force, axes=(x,y).
        # Per axis: 1 forward + 1 inverse(F) + 3 inverses(m) = 5 rules.
        # Total for 2 axes: 10 rules.
        assert len(rules) == 10

    def test_full_mass_sum(self) -> None:
        """ax = F / (m1+m2+m3) = 30 / 10 = 3."""
        ex = _three_body_chain()
        rules = composite_system_newton_rules(ex)
        forward = next(r for r in rules if r.produces.name == "ax" and r.produces.body == 1)
        kwargs = {
            "fx1|p0|p1|b1": 30.0,
            "m|b1": 2.0,
            "m|b2": 3.0,
            "m|b3": 5.0,
        }
        assert forward.compute_fn(**kwargs) == pytest.approx(3.0)


# ======================================================================
# composite_system_newton_rules — 4-body two disjoint components
# ======================================================================
class TestComposite4BodyTwoComponents:
    def test_two_components_emit_separately(self) -> None:
        """Two disjoint components (1,2) and (3,4) → two separate forward rules per axis."""
        ex = _four_body_two_components()
        rules = composite_system_newton_rules(ex)
        # Each component is 2-body, 1 external, axes=(x,y) → 4 rules per axis = 4·2 = 8 per component
        # Two components → 16 rules total
        assert len(rules) == 16

    def test_components_use_correct_rep_body(self) -> None:
        """rep_body = min(component); component (1,2) → rep=1; (3,4) → rep=3."""
        ex = _four_body_two_components()
        rules = composite_system_newton_rules(ex)
        # Forward x rules: should be one for rep=1 and one for rep=3
        forwards_x = [r for r in rules if r.produces.name == "ax" and r.produces.end_phase == "p1"]
        rep_bodies = {r.produces.body for r in forwards_x}
        assert rep_bodies == {1, 3}


# ======================================================================
# composite_system_newton_rules — N3 without same_ax → no composite
# ======================================================================
class TestCompositeRequiresSharedAccel:
    def test_n3_without_same_ax_skips(self) -> None:
        """Two bodies linked by N3 but no same_ax: composite must NOT emit."""
        ex = _two_body_flat_with_n3(with_same_ax=False)
        rules = composite_system_newton_rules(ex)
        assert rules == ()


# ======================================================================
# composite_system_newton_rules — mixed-frame component skipped
# ======================================================================
class TestCompositeMixedFrame:
    def test_mixed_frame_skipped(self) -> None:
        """Body 1 on flat + body 2 on inclined linked by N3 + same_ax → skip silently."""
        flat = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        inc = SegmentRegime(from_phase="p0", to_phase="p1", tags=_INCLINED_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[flat]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[inc]),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            relations=[
                RelationSpec(
                    kind="same_ax",
                    body_a=1,
                    body_b=2,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="p1",
                    end_phase_b="p1",
                )
            ],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"),
                    body_a=1,
                    force_index_a=1,
                    body_b=2,
                    force_index_b=1,
                )
            ],
        )
        rules = composite_system_newton_rules(ex)
        # Mixed-frame component → skipped; no composite rules emitted
        assert rules == ()


# ======================================================================
# composite_system_newton_rules — empty exercise (no N3 pairs)
# ======================================================================
class TestCompositeEmpty:
    def test_no_n3_pairs_no_composite(self) -> None:
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
        )
        rules = composite_system_newton_rules(ex)
        assert rules == ()


# ======================================================================
# composite — internal force classification (3-body chain)
# ======================================================================
class TestCompositeInternalExternal:
    def test_internal_forces_excluded_from_sum(self) -> None:
        """In 3-body chain, contact forces 1↔2 and 2↔3 are internal.
        Only F1 on body 1 is external."""
        ex = _three_body_chain()
        rules = composite_system_newton_rules(ex)
        forward = next(r for r in rules if r.produces.name == "ax" and r.produces.body == 1)
        # forward needs only the external force fx1|b1 + masses, NOT internal contacts
        need_renders = {ref.render() for ref in forward.needs}
        assert "fx1|p0|p1|b1" in need_renders
        # Internal forces (contact pairs from N3) must NOT appear
        assert "fx2|p0|p1|b1" not in need_renders
        assert "fx1|p0|p1|b2" not in need_renders
        assert "fx2|p0|p1|b2" not in need_renders


# ======================================================================
# composite — segment_force_indices injection (Q1 parametric pattern)
# ======================================================================
class TestCompositeForceIndicesInjection:
    def test_explicit_force_indices_dict_works(self) -> None:
        """Caller can pre-compute force indices and pass them in."""
        ex = _two_body_flat_with_n3()
        # Body 1 has force index {1, 2} (F1 from known, fx2 from N3 internal)
        # Body 2 has force index {1} (fx1 from N3 internal)
        force_idx = {
            (1, ("p0", "p1")): frozenset({1, 2}),
            (2, ("p0", "p1")): frozenset({1}),
        }
        rules = composite_system_newton_rules(ex, segment_force_indices=force_idx)
        assert len(rules) == 8

    def test_default_fallback_regex(self) -> None:
        """When None, the helper falls back to internal regex parsing."""
        ex = _two_body_flat_with_n3()
        rules_explicit = composite_system_newton_rules(ex, segment_force_indices=None)
        rules_default = composite_system_newton_rules(ex)
        assert len(rules_explicit) == len(rules_default) == 8


# ======================================================================
# Family naming + variant id stability
# ======================================================================
class TestFamilyNaming:
    def test_n3_family(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        for r in rules:
            assert r.family == "cross_body.newton_third_law"

    def test_composite_family(self) -> None:
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        for r in rules:
            assert r.family == "cross_body.composite_system_newton"


class TestVariantIdStability:
    def test_n3_ids_stable(self) -> None:
        ex = _two_body_flat_with_n3()
        a = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        b = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_composite_ids_stable(self) -> None:
        ex = _two_body_flat_with_n3()
        a = composite_system_newton_rules(ex)
        b = composite_system_newton_rules(ex)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_composite_ids_differ_per_component(self) -> None:
        a = composite_system_newton_rules(_two_body_flat_with_n3())
        b = composite_system_newton_rules(_three_body_chain())
        assert {r.id for r in a}.isdisjoint({r.id for r in b})


# ======================================================================
# Defensive paths — for 100% coverage of internal helpers
# ======================================================================
class TestDefensivePaths:
    def test_n3_body_not_in_timelines_raises(self) -> None:
        """N3 pair references body not declared in body_timelines (Stage 2 should catch
        this; PR-11 generator is defensive). Triggers `timeline is None` branch."""
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            # body_b=99 doesn't exist in body_timelines — Stage 1 lets this through
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"),
                    body_a=1,
                    force_index_a=1,
                    body_b=99,
                    force_index_b=1,
                )
            ],
        )
        with pytest.raises(ConfigurationError):
            newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)

    def test_n3_unresolvable_segment_raises(self) -> None:
        """N3 pair on segment that doesn't exist in body's timeline → ConfigurationError."""
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("nonexistent_start", "nonexistent_end"),
                    body_a=1,
                    force_index_a=1,
                    body_b=2,
                    force_index_b=1,
                )
            ],
        )
        with pytest.raises(ConfigurationError, match="cannot resolve axes"):
            newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)

    def test_relations_with_other_kinds_skipped(self) -> None:
        """Composite scan ignores relations whose kind is not same_ax/same_as."""
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"F1|p0|p1|b1": 20.0, "th_F1|p0|p1|b1": 0.0, "m|b1": 3.0, "m|b2": 2.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            relations=[
                # Decoy: same_x is not a shared-acceleration kind — must be skipped
                RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0"),
                # The actual same_ax that matters
                RelationSpec(
                    kind="same_ax",
                    body_a=1,
                    body_b=2,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="p1",
                    end_phase_b="p1",
                ),
            ],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"),
                    body_a=1,
                    force_index_a=2,
                    body_b=2,
                    force_index_b=1,
                )
            ],
        )
        rules = composite_system_newton_rules(ex)
        # Should still emit the 2-body composite (the decoy same_x doesn't break it)
        assert len(rules) == 8

    def test_relation_matches_via_phase_a_start(self) -> None:
        """has_shared_accel matches when phase_a/phase_b == start (not just end_phase)."""
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
                BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg]),
            ],
            known={"F1|p0|p1|b1": 20.0, "th_F1|p0|p1|b1": 0.0, "m|b1": 3.0, "m|b2": 2.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            # Relation with end_phase_* != end so first check fails;
            # but phase_a==start so second check succeeds.
            relations=[
                RelationSpec(
                    kind="same_ax",
                    body_a=1,
                    body_b=2,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="other_end",
                    end_phase_b="other_end",
                )
            ],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"),
                    body_a=1,
                    force_index_a=2,
                    body_b=2,
                    force_index_b=1,
                )
            ],
        )
        rules = composite_system_newton_rules(ex)
        # Edge formed via phase_a start match → composite emitted
        assert len(rules) == 8

    def test_dfs_handles_redundant_edges(self) -> None:
        """3-body chain with redundant edge 1↔3 (triangle) — DFS visits each node once."""
        seg = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(body=b, phases=["p0", "p1"], phase_events={}, segment_regimes=[seg])
                for b in (1, 2, 3)
            ],
            known={"F1|p0|p1|b1": 30.0, "th_F1|p0|p1|b1": 0.0, "m|b1": 2.0, "m|b2": 3.0, "m|b3": 5.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            relations=[
                RelationSpec(
                    kind="same_ax",
                    body_a=1,
                    body_b=2,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="p1",
                    end_phase_b="p1",
                ),
                RelationSpec(
                    kind="same_ax",
                    body_a=2,
                    body_b=3,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="p1",
                    end_phase_b="p1",
                ),
                RelationSpec(
                    kind="same_ax",
                    body_a=1,
                    body_b=3,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="p1",
                    end_phase_b="p1",
                ),
            ],
            newton_third_law_pairs=[
                NewtonThirdLawPair(
                    segment=("p0", "p1"), body_a=1, force_index_a=2, body_b=2, force_index_b=1
                ),
                NewtonThirdLawPair(
                    segment=("p0", "p1"), body_a=2, force_index_a=2, body_b=3, force_index_b=1
                ),
                NewtonThirdLawPair(
                    segment=("p0", "p1"), body_a=1, force_index_a=3, body_b=3, force_index_b=2
                ),
            ],
        )
        rules = composite_system_newton_rules(ex)
        # Single component {1,2,3}, axes (x,y), 3-body, internal forces excluded
        # The exact count depends on external-force enumeration, just verify it's a single component
        rep_bodies_in_forwards = {r.produces.body for r in rules if r.produces.name in ("ax", "ay")}
        # rep_body=1 for both x and y axes
        assert rep_bodies_in_forwards == {1}

    def test_n3_pairs_on_different_segments(self) -> None:
        """Multiple N3 pairs across different segments — internal-force filter respects segment."""
        seg_a = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        seg_b = SegmentRegime(from_phase="p1", to_phase="p2", tags=_FLAT_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1, phases=["p0", "p1", "p2"], phase_events={}, segment_regimes=[seg_a, seg_b]
                ),
                BodyTimeline(
                    body=2, phases=["p0", "p1", "p2"], phase_events={}, segment_regimes=[seg_a, seg_b]
                ),
            ],
            known={"F1|p0|p1|b1": 20.0, "th_F1|p0|p1|b1": 0.0, "m|b1": 3.0, "m|b2": 2.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
            relations=[
                RelationSpec(
                    kind="same_ax",
                    body_a=1,
                    body_b=2,
                    phase_a="p0",
                    phase_b="p0",
                    end_phase_a="p1",
                    end_phase_b="p1",
                ),
            ],
            newton_third_law_pairs=[
                # Pair on (p0,p1) — should produce composite
                NewtonThirdLawPair(
                    segment=("p0", "p1"), body_a=1, force_index_a=2, body_b=2, force_index_b=1
                ),
                # Pair on (p1,p2) — different segment, no same_ax → no composite
                NewtonThirdLawPair(
                    segment=("p1", "p2"), body_a=1, force_index_a=3, body_b=2, force_index_b=2
                ),
            ],
        )
        rules = composite_system_newton_rules(ex)
        # Only (p0,p1) component fires → 8 rules. (p1,p2) has no shared_accel → skipped
        forwards_only = [r for r in rules if r.produces.name in ("ax", "ay") and r.produces.phase == "p0"]
        assert len(forwards_only) == 2  # one ax-forward, one ay-forward

    def test_two_segment_timeline_segment_lookup(self) -> None:
        """Body with multiple segments: lookup must scan all."""
        seg_a = SegmentRegime(from_phase="p0", to_phase="p1", tags=_FLAT_TAGS)
        seg_b = SegmentRegime(from_phase="p1", to_phase="p2", tags=_INCLINED_TAGS)
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1, phases=["p0", "p1", "p2"], phase_events={}, segment_regimes=[seg_a, seg_b]
                ),
                BodyTimeline(
                    body=2, phases=["p0", "p1", "p2"], phase_events={}, segment_regimes=[seg_a, seg_b]
                ),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|p1|p2|b1", extra_known={})],
            newton_third_law_pairs=[
                # N3 on second segment (inclined) — must find it via timeline scan
                NewtonThirdLawPair(
                    segment=("p1", "p2"), body_a=1, force_index_a=1, body_b=2, force_index_b=1
                ),
            ],
        )
        # This exercises the loop in _segment_regime_for that iterates past the first segment
        rules = newton_third_law_linking_rules(tuple(ex.newton_third_law_pairs), ex)
        # Inclined frame → axes (s, n) → 4 rules
        assert len(rules) == 4

    def test_composite_forward_zero_total_mass_raises(self) -> None:
        """Forward compute_fn raises when Σm ≈ 0 (defensive)."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        forward = next(r for r in rules if r.produces.name == "ax" and r.produces.body == 1)
        with pytest.raises(ValueError, match="total mass"):
            forward.compute_fn(
                **{
                    "fx1|p0|p1|b1": 20.0,
                    "m|b1": 0.0,
                    "m|b2": 0.0,
                }
            )

    def test_composite_inverse_mass_zero_a_raises(self) -> None:
        """Inverse-mass compute_fn raises when a ≈ 0 (defensive)."""
        ex = _two_body_flat_with_n3()
        rules = composite_system_newton_rules(ex)
        r = next(r for r in rules if r.produces.name == "m" and r.produces.body == 1)
        with pytest.raises(ValueError, match="a"):
            r.compute_fn(
                **{
                    "ax|p0|p1|b1": 0.0,
                    "fx1|p0|p1|b1": 20.0,
                    "m|b2": 2.0,
                }
            )
