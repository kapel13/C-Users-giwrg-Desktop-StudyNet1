"""TDD tests for PR-β — dynamic per-force W_F<i> multi-segment composition.

Per `findings/2026-05-10-rule-library-completeness-plan.md` §5.

Pre-flight grep (2026-05-11) confirmed library naming is `W_F<i>`
(e.g. `W_F1`, `W_F2`) — `quantities.py:100`:
    return segment(f"W_F{i}", start, end, body)

Pre-condition: PR-γ merged (commit de42010, 2026-05-11) — verified in `git log`.

Design:
- Extend `structural_segment_composition_rules` with optional `additive_names`
  parameter (None ⇒ falls back to module constant; preserves backward compat).
- Skill_rules.py call site injects per-force `W_F<i>` entries for forces
  present in EVERY segment (per-segment intersection across the body's
  phase chain).

Why intersection, not union:
- The naive union approach (emit W_F<i> composition for any force ever
  appearing in the body) is semantically wrong AND blew up acceptance
  runtime 34× (8h 53m vs 15:41 baseline). When F<i> is absent in a
  sub-segment, post-PR-γ no `force_decomposition` rule emits there, so
  `W_F<i>|<absent-seg>` has no producer chain ⇒ the multi-segment
  composition rule's premise is unsatisfiable. BFS still explored these
  dead ends extensively.
- Intersection-based gating: W_F<i> composition emits only for forces
  present in every segment of the body's phase chain. Premises are then
  satisfiable, BFS doesn't waste time on dead ends.
- Partial-segment forces (F<i> in some segments only) are not addressable
  by structural composition — that's a separate concern (potential PR-δ
  scope: zero-emission `W_F<i> = 0` rule for absent segments).
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    ParsedExercise,
    SegmentRegime,
)
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)
from prototype_v3.subject_modules.physics.domain.structural_laws import (
    structural_segment_composition_rules,
)


def _three_phase_F1_in_both_segments(body: int = 1) -> ParsedExercise:
    """F1 active in BOTH segments — body-level force_indices = {1}."""
    seg1 = SegmentRegime(
        from_phase="p0",
        to_phase="p1",
        tags=["contact", "no_friction", "constant_acceleration"],
    )
    seg2 = SegmentRegime(
        from_phase="p1",
        to_phase="p2",
        tags=["contact", "no_friction", "constant_acceleration"],
    )
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=body,
                phases=["p0", "p1", "p2"],
                phase_events={},
                segment_regimes=[seg1, seg2],
            ),
        ],
        known={
            f"m|b{body}": 1.0,
            f"F1|p0|p1|b{body}": 10.0,
            f"th_F1|p0|p1|b{body}": 0.0,
            f"F1|p1|p2|b{body}": 10.0,
            f"th_F1|p1|p2|b{body}": 0.0,
        },
        goals=[GoalSpec(id="alpha", label="W_F1_total", quantity=f"W_F1|p0|p2|b{body}", extra_known={})],
    )


# ----------------------------------------------------------------------
# §1. structural_segment_composition_rules — additive_names parameter
# ----------------------------------------------------------------------
class TestAdditiveNamesParameter:
    def test_default_none_preserves_backward_compat(self) -> None:
        """additive_names=None ⇒ uses module ADDITIVE_SEGMENT_NAMES.
        Must match the no-arg behaviour (post-PR-α: 7 ungated axes ⇒ 21 rules)."""
        from_default = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        from_none = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
            additive_names=None,
        )
        assert len(from_default) == len(from_none) == 21

    def test_explicit_names_emits_composition_for_each(self) -> None:
        """additive_names=("W_F1",) ⇒ 1 axis × 3 rules = 3 rules total."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
            additive_names=("W_F1",),
        )
        assert len(rules) == 3
        produces_names = {r.produces.name for r in rules}
        assert produces_names == {"W_F1"}

    def test_empty_names_emits_nothing(self) -> None:
        """additive_names=() ⇒ zero composition rules."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
            additive_names=(),
        )
        assert rules == ()


# ----------------------------------------------------------------------
# §2. Per-force composition via skill_rules.py orchestrator
# ----------------------------------------------------------------------
class TestPerForceCompositionEmittedViaOrchestrator:
    def test_W_F1_composition_emitted_when_F1_present_in_body(self) -> None:
        """End-to-end: 3-phase body with F1 ⇒ W_F1|p0|p2 forward composition
        rule emitted by skill_rules.py orchestrator."""
        ex = _three_phase_F1_in_both_segments()
        rules = all_rules_for_exercise_resolved(ex)
        composition = [
            r
            for r in rules
            if r.family == "structural.segment_composition"
            and r.produces.name == "W_F1"
            and r.produces.phase == "p0"
            and r.produces.end_phase == "p2"
        ]
        assert len(composition) == 1, (
            f"Expected exactly 1 W_F1|p0|p2 forward composition rule; got {len(composition)}"
        )

    def test_W_F1_composition_inverse_solves_first_subsegment(self) -> None:
        """Inverse: W_F1|p0|p1 = W_F1|p0|p2 - W_F1|p1|p2."""
        ex = _three_phase_F1_in_both_segments()
        rules = all_rules_for_exercise_resolved(ex)
        inverse = next(
            r
            for r in rules
            if r.family == "structural.segment_composition"
            and r.produces.name == "W_F1"
            and r.produces.phase == "p0"
            and r.produces.end_phase == "p1"
        )
        result = inverse.compute_fn(**{"whole": 10.0, "term_1": 4.0})
        assert result == 6.0

    def test_no_W_F_composition_when_body_has_no_forces(self) -> None:
        """Body with zero indexed forces ⇒ no per-force composition rules."""
        seg = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["free_flight"],
        )
        seg2 = SegmentRegime(
            from_phase="p1",
            to_phase="p2",
            tags=["free_flight"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1", "p2"],
                    phase_events={},
                    segment_regimes=[seg, seg2],
                ),
            ],
            known={"m|b1": 1.0, "g": 10.0},
            goals=[GoalSpec(id="alpha", label="vy_end", quantity="vy|p2|b1", extra_known={})],
        )
        rules = all_rules_for_exercise_resolved(ex)
        wf_rules = [
            r
            for r in rules
            if r.family == "structural.segment_composition"
            and r.produces.name.startswith("W_F")
        ]
        assert not wf_rules, (
            f"Expected no W_F<i> composition rules for force-free body; got {[r.id for r in wf_rules]}"
        )

    def test_W_F1_AND_W_F2_composition_when_BOTH_in_all_segments(self) -> None:
        """Multi-force body: F1 + F2 in BOTH segments ⇒ both W_F1 and W_F2
        composition rules emitted (intersection across segments = {1, 2})."""
        seg = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["contact", "no_friction", "constant_acceleration"],
        )
        seg2 = SegmentRegime(
            from_phase="p1",
            to_phase="p2",
            tags=["contact", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1", "p2"],
                    phase_events={},
                    segment_regimes=[seg, seg2],
                ),
            ],
            known={
                "m|b1": 1.0,
                # F1 in both segments
                "F1|p0|p1|b1": 5.0,
                "th_F1|p0|p1|b1": 0.0,
                "F1|p1|p2|b1": 5.0,
                "th_F1|p1|p2|b1": 0.0,
                # F2 in both segments
                "F2|p0|p1|b1": 3.0,
                "th_F2|p0|p1|b1": 0.0,
                "F2|p1|p2|b1": 3.0,
                "th_F2|p1|p2|b1": 0.0,
            },
            goals=[GoalSpec(id="alpha", label="ax", quantity="ax|p0|p1|b1", extra_known={})],
        )
        rules = all_rules_for_exercise_resolved(ex)
        composition_targets = {
            r.produces.name
            for r in rules
            if r.family == "structural.segment_composition"
        }
        assert "W_F1" in composition_targets, "W_F1 composition expected"
        assert "W_F2" in composition_targets, "W_F2 composition expected"

    def test_no_W_F1_composition_when_F1_only_in_one_segment(self) -> None:
        """Intersection semantics: F1 in p0→p1 only ⇒ NO W_F1 composition.
        Rationale: W_F1|p1|p2 has no producer chain (PR-γ — no
        force_decomposition for absent forces). Emitting composition would
        create BFS dead ends. This is the perf-correct semantic."""
        seg_with_F = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["contact", "no_friction", "constant_acceleration"],
        )
        seg_no_F = SegmentRegime(
            from_phase="p1",
            to_phase="p2",
            tags=["contact", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1", "p2"],
                    phase_events={},
                    segment_regimes=[seg_with_F, seg_no_F],
                ),
            ],
            known={
                "m|b1": 1.0,
                "F1|p0|p1|b1": 10.0,
                "th_F1|p0|p1|b1": 0.0,
            },
            goals=[GoalSpec(id="alpha", label="ax", quantity="ax|p0|p1|b1", extra_known={})],
        )
        rules = all_rules_for_exercise_resolved(ex)
        wf1_rules = [
            r
            for r in rules
            if r.family == "structural.segment_composition" and r.produces.name == "W_F1"
        ]
        assert not wf1_rules, (
            f"Intersection semantics: F1 absent in p1→p2 ⇒ no W_F1 composition expected. "
            f"Got {[r.id for r in wf1_rules]}"
        )
