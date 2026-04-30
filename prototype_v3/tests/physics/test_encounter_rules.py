"""Tests for `physics/domain/encounter_rules.py` — cross-body equality rules.

Per ARCHITECTURE.md §"encounter_rules.py". 7 RelationSpec kinds dispatched
into 5 families. Each kind emits 2 RuleVariants (forward + reverse, both
with `compute_fn=lambda *, v: v` value-copy — N3 sign-flip lives in
interaction_rules.py).
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import ConfigurationError
from prototype_v3.subject_modules.physics.domain.encounter_rules import (
    encounter_linking_rules,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    ParsedExercise,
    RelationSpec,
    SegmentRegime,
)


# ----------------------------------------------------------------------
# Test fixtures — minimal ParsedExercise builders
# ----------------------------------------------------------------------
def _flat_two_body_exercise() -> ParsedExercise:
    """Two flat-frame bodies sharing phases p0, p1."""
    flat_regime = SegmentRegime(from_phase="p0", to_phase="p1", tags=["contact", "no_friction"])
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[flat_regime]),
            BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[flat_regime]),
        ],
        known={"m|b1": 1.0, "m|b2": 1.0},
        goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
    )


def _inclined_two_body_exercise() -> ParsedExercise:
    """Two inclined-frame bodies sharing phases p0, p1."""
    inc_regime = SegmentRegime(
        from_phase="p0", to_phase="p1", tags=["inclined_plane", "no_friction", "constant_acceleration"]
    )
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=1, phases=["p0", "p1"], phase_events={}, segment_regimes=[inc_regime]),
            BodyTimeline(body=2, phases=["p0", "p1"], phase_events={}, segment_regimes=[inc_regime]),
        ],
        known={"m|b1": 1.0, "m|b2": 1.0},
        goals=[GoalSpec(id="alpha", label="as", quantity="as|p0|p1|b1", extra_known={})],
    )


def _two_body_each_with_unique_inclined() -> ParsedExercise:
    """Each body has exactly 1 inclined segment, but different segments
    (body1: p0→p1, body2: q0→q1). Stage 2 enforces unique-incline; this
    fixture satisfies it."""
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=1,
                phases=["p0", "p1"],
                phase_events={},
                segment_regimes=[
                    SegmentRegime(
                        from_phase="p0", to_phase="p1", tags=["inclined_plane", "constant_acceleration"]
                    )
                ],
            ),
            BodyTimeline(
                body=2,
                phases=["q0", "q1"],
                phase_events={},
                segment_regimes=[
                    SegmentRegime(
                        from_phase="q0", to_phase="q1", tags=["inclined_plane", "constant_acceleration"]
                    )
                ],
            ),
        ],
        known={"m|b1": 1.0, "m|b2": 1.0},
        goals=[GoalSpec(id="alpha", label="phi", quantity="phi|p0|p1|b1", extra_known={})],
    )


# ======================================================================
# Empty input — no relations → no rules
# ======================================================================
class TestEmptyRelations:
    def test_empty_tuple_returns_empty(self) -> None:
        rules = encounter_linking_rules((), _flat_two_body_exercise())
        assert rules == ()


# ======================================================================
# same_x — state-scoped x-coordinate equality
# ======================================================================
class TestSameX:
    def test_emits_two_rules(self) -> None:
        rel = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert len(rules) == 2

    def test_family(self) -> None:
        rel = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert all(r.family == "cross_body.encounter_linking" for r in rules)

    def test_forward_and_reverse_x_quantities(self) -> None:
        rel = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p1")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        produced = [(r.produces.body, r.produces.phase, r.produces.name) for r in rules]
        assert (2, "p1", "x") in produced
        assert (1, "p0", "x") in produced

    def test_value_copy_compute(self) -> None:
        rel = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        for r in rules:
            assert r.compute_fn(v=42.0) == 42.0


# ======================================================================
# same_y — state-scoped y-coordinate equality
# ======================================================================
class TestSameY:
    def test_emits_two_rules(self) -> None:
        rel = RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert len(rules) == 2

    def test_family(self) -> None:
        rel = RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert all(r.family == "cross_body.encounter_linking" for r in rules)

    def test_produces_y_quantities(self) -> None:
        rel = RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="p0", phase_b="p1")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        produced_names = {r.produces.name for r in rules}
        assert produced_names == {"y"}


# ======================================================================
# same_dt — segment-scoped time-delta equality
# ======================================================================
class TestSameDt:
    def test_emits_two_rules(self) -> None:
        rel = RelationSpec(
            kind="same_dt",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert len(rules) == 2

    def test_family(self) -> None:
        rel = RelationSpec(
            kind="same_dt",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert all(r.family == "cross_body.encounter_linking" for r in rules)

    def test_segment_scoped(self) -> None:
        rel = RelationSpec(
            kind="same_dt",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        for r in rules:
            assert r.produces.is_segment
            assert r.produces.name == "dt"


# ======================================================================
# same_ax / same_as — shared acceleration (different families)
# ======================================================================
class TestSameAx:
    def test_emits_two_rules(self) -> None:
        rel = RelationSpec(
            kind="same_ax",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert len(rules) == 2

    def test_family_shared_acceleration(self) -> None:
        rel = RelationSpec(
            kind="same_ax",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert all(r.family == "cross_body.shared_acceleration" for r in rules)

    def test_produces_ax(self) -> None:
        rel = RelationSpec(
            kind="same_ax",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        for r in rules:
            assert r.produces.name == "ax"


class TestSameAs:
    def test_emits_two_rules(self) -> None:
        rel = RelationSpec(
            kind="same_as",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _inclined_two_body_exercise())
        assert len(rules) == 2

    def test_family_shared_acceleration(self) -> None:
        rel = RelationSpec(
            kind="same_as",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _inclined_two_body_exercise())
        assert all(r.family == "cross_body.shared_acceleration" for r in rules)

    def test_produces_as(self) -> None:
        rel = RelationSpec(
            kind="same_as",
            body_a=1,
            body_b=2,
            phase_a="p0",
            phase_b="p0",
            end_phase_a="p1",
            end_phase_b="p1",
        )
        rules = encounter_linking_rules((rel,), _inclined_two_body_exercise())
        for r in rules:
            assert r.produces.name == "as"


# ======================================================================
# same_vm — shared speed magnitude (different family)
# ======================================================================
class TestSameVm:
    def test_emits_two_rules(self) -> None:
        rel = RelationSpec(kind="same_vm", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert len(rules) == 2

    def test_family_shared_speed(self) -> None:
        rel = RelationSpec(kind="same_vm", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert all(r.family == "cross_body.shared_speed" for r in rules)

    def test_produces_vm_state(self) -> None:
        rel = RelationSpec(kind="same_vm", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        for r in rules:
            assert r.produces.name == "vm"
            assert r.produces.is_state


# ======================================================================
# same_phi — shared incline angle (segment-scoped, lookup via BodyTimeline)
# ======================================================================
class TestSamePhi:
    def test_emits_two_rules(self) -> None:
        # phase_a/end_phase_a/phase_b/end_phase_b ARE IGNORED for same_phi.
        # The generator looks up each body's unique inclined segment.
        # Use minimal but valid phase fields (non-empty for Pydantic).
        rel = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="ignored_a",
            phase_b="ignored_b",
        )
        rules = encounter_linking_rules((rel,), _two_body_each_with_unique_inclined())
        assert len(rules) == 2

    def test_family_shared_incline(self) -> None:
        rel = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="ignored_a",
            phase_b="ignored_b",
        )
        rules = encounter_linking_rules((rel,), _two_body_each_with_unique_inclined())
        assert all(r.family == "cross_body.shared_incline" for r in rules)

    def test_segment_resolved_from_body_timeline(self) -> None:
        """Body 1's inclined segment is (p0,p1); body 2's is (q0,q1)."""
        rel = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="ignored_a",
            phase_b="ignored_b",
        )
        rules = encounter_linking_rules((rel,), _two_body_each_with_unique_inclined())
        # Each rule produces phi for one of the two bodies' inclined segment
        produced = {(r.produces.body, r.produces.phase, r.produces.end_phase) for r in rules}
        assert (1, "p0", "p1") in produced
        assert (2, "q0", "q1") in produced

    def test_produces_phi(self) -> None:
        rel = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="ignored_a",
            phase_b="ignored_b",
        )
        rules = encounter_linking_rules((rel,), _two_body_each_with_unique_inclined())
        for r in rules:
            assert r.produces.name == "phi"
            assert r.produces.is_segment

    def test_missing_inclined_segment_raises(self) -> None:
        """Stage 2 should catch this, but encounter_linking is defensive."""
        # Build an exercise where body 1 has no inclined segment
        bad_exercise = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1"],
                    phase_events={},
                    segment_regimes=[
                        SegmentRegime(
                            from_phase="p0",
                            to_phase="p1",
                            tags=["contact", "no_friction"],  # NOT inclined
                        )
                    ],
                ),
                BodyTimeline(
                    body=2,
                    phases=["p0", "p1"],
                    phase_events={},
                    segment_regimes=[
                        SegmentRegime(
                            from_phase="p0",
                            to_phase="p1",
                            tags=["inclined_plane", "constant_acceleration"],
                        )
                    ],
                ),
            ],
            known={"m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="phi|p0|p1|b2", extra_known={})],
        )
        rel = RelationSpec(
            kind="same_phi",
            body_a=1,
            body_b=2,
            phase_a="ignored_a",
            phase_b="ignored_b",
        )
        with pytest.raises(ConfigurationError, match="inclined"):
            encounter_linking_rules((rel,), bad_exercise)


# ======================================================================
# Compute_fn discipline — value-copy, NEVER negation (N3 sign lives elsewhere)
# ======================================================================
class TestComputeFnValueCopy:
    @pytest.mark.parametrize(
        ("kind", "phase_a", "phase_b", "end_a", "end_b"),
        [
            ("same_x", "p0", "p0", "", ""),
            ("same_y", "p0", "p0", "", ""),
            ("same_dt", "p0", "p0", "p1", "p1"),
            ("same_ax", "p0", "p0", "p1", "p1"),
            ("same_vm", "p0", "p0", "", ""),
        ],
    )
    def test_value_copy_no_negation(
        self, kind: str, phase_a: str, phase_b: str, end_a: str, end_b: str
    ) -> None:
        rel = RelationSpec(
            kind=kind,
            body_a=1,
            body_b=2,
            phase_a=phase_a,
            phase_b=phase_b,
            end_phase_a=end_a,
            end_phase_b=end_b,
        )
        rules = encounter_linking_rules((rel,), _flat_two_body_exercise())
        for r in rules:
            assert r.compute_fn(v=7.5) == 7.5
            assert r.compute_fn(v=-3.0) == -3.0  # NOT +3.0


# ======================================================================
# Multiple relations in one call
# ======================================================================
class TestMultipleRelations:
    def test_concatenates_all_relation_rules(self) -> None:
        rel1 = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rel2 = RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="p1", phase_b="p1")
        rules = encounter_linking_rules((rel1, rel2), _flat_two_body_exercise())
        # 2 + 2 = 4 rules
        assert len(rules) == 4


# ======================================================================
# Family naming + variant id stability
# ======================================================================
class TestFamilyNaming:
    def test_all_families_use_cross_body_prefix(self) -> None:
        relations = (
            RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0"),
            RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="p0", phase_b="p0"),
            RelationSpec(
                kind="same_dt",
                body_a=1,
                body_b=2,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            ),
            RelationSpec(
                kind="same_ax",
                body_a=1,
                body_b=2,
                phase_a="p0",
                phase_b="p0",
                end_phase_a="p1",
                end_phase_b="p1",
            ),
            RelationSpec(kind="same_vm", body_a=1, body_b=2, phase_a="p0", phase_b="p0"),
        )
        rules = encounter_linking_rules(relations, _flat_two_body_exercise())
        for r in rules:
            assert r.family.startswith("cross_body.")


class TestVariantIdStability:
    def test_ids_stable_across_calls(self) -> None:
        rel = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        a = encounter_linking_rules((rel,), _flat_two_body_exercise())
        b = encounter_linking_rules((rel,), _flat_two_body_exercise())
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_ids_differ_per_kind(self) -> None:
        rel_x = RelationSpec(kind="same_x", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        rel_y = RelationSpec(kind="same_y", body_a=1, body_b=2, phase_a="p0", phase_b="p0")
        a = encounter_linking_rules((rel_x,), _flat_two_body_exercise())
        b = encounter_linking_rules((rel_y,), _flat_two_body_exercise())
        assert {r.id for r in a}.isdisjoint({r.id for r in b})
