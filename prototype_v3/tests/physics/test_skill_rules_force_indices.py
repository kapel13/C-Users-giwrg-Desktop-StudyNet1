"""TDD tests for PR-γ — segment-aware force-index dispatch on flat segments.

Per `findings/2026-05-10-rule-library-completeness-plan.md` §4.

Pre-flight read (2026-05-11) confirmed:
- The inclined dispatcher ALREADY consumes `seg_force_indices`.
- The flat dispatcher consumes `body_force_indices` (body-level union).
- Bug per LT-4: when F<i> is declared in only some segments, the flat
  dispatcher emits force_decomposition / flat_fy_force_sum / collinear_force_sum
  rules in every segment, creating dead-end chains that block BFS goals.

Fix: swap line 453 of `skill_rules.py` from `body_force_indices` to
`seg_force_indices` so the flat dispatcher matches the inclined dispatcher.

Tests below characterize the body-level path (must stay green pre/post
refactor) and pin the new per-segment behaviour (RED pre-fix, GREEN post-fix).
"""

from __future__ import annotations

from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
    generate_path_trees,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    ParsedExercise,
    SegmentRegime,
)
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)


# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------
def _flat_three_phase_F1_only_in_first_segment(body: int = 1) -> ParsedExercise:
    """3-phase flat exercise — F1 applied only during segment p0→p1."""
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
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=body,
                phases=["p0", "p1", "p2"],
                phase_events={},
                segment_regimes=[seg_with_F, seg_no_F],
            ),
        ],
        known={
            f"m|b{body}": 1.0,
            f"F1|p0|p1|b{body}": 10.0,
            f"th_F1|p0|p1|b{body}": 0.0,
        },
        goals=[GoalSpec(id="alpha", label="ax", quantity=f"ax|p1|p2|b{body}", extra_known={})],
    )


def _flat_three_phase_F1_in_both_segments(body: int = 1) -> ParsedExercise:
    """Characterization fixture: F1 applied in BOTH segments."""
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
        goals=[GoalSpec(id="alpha", label="ax", quantity=f"ax|p1|p2|b{body}", extra_known={})],
    )


def _rules_in_family_for_segment(rules, family, start, end, body=1):
    """Filter rules by family + segment suffix in id."""
    suffix = f"::{start}::{end}::b{body}"
    return [r for r in rules if r.family == family and suffix in r.id]


# ----------------------------------------------------------------------
# Characterization — must stay green pre/post PR-γ refactor
# ----------------------------------------------------------------------
class TestCharacterizationBodyLevelForceUnchanged:
    """Locks body-level path: when F1 is in BOTH segments, both segments
    must emit force-related rules. PR-γ must not regress this."""

    def test_force_decomposition_emitted_for_both_segments(self) -> None:
        ex = _flat_three_phase_F1_in_both_segments()
        rules = all_rules_for_exercise_resolved(ex)
        seg1_decomp = _rules_in_family_for_segment(rules, "dynamics.force_decomposition", "p0", "p1")
        seg2_decomp = _rules_in_family_for_segment(rules, "dynamics.force_decomposition", "p1", "p2")
        assert seg1_decomp, "F1 force_decomposition rules expected for segment p0→p1"
        assert seg2_decomp, "F1 force_decomposition rules expected for segment p1→p2 (F1 in both)"

    def test_flat_fy_force_sum_includes_fy1_for_both_segments(self) -> None:
        ex = _flat_three_phase_F1_in_both_segments()
        rules = all_rules_for_exercise_resolved(ex)
        for start, end in [("p0", "p1"), ("p1", "p2")]:
            seg_rules = _rules_in_family_for_segment(rules, "flat.fy_force_sum", start, end)
            assert seg_rules, f"flat.fy_force_sum rules expected for segment {start}→{end}"
            # At least one rule in this family must reference fy1
            fy1_seen = any("fy1" in [ref.name for ref in r.needs] for r in seg_rules)
            assert fy1_seen, f"Expected fy1 in flat.fy_force_sum needs for segment {start}→{end}"


# ----------------------------------------------------------------------
# New behaviour — RED pre-fix, GREEN post-fix
# ----------------------------------------------------------------------
class TestSegmentAwareForceDispatch:
    """LT-4 fix: F1 absent in a segment must not generate force rules there."""

    def test_F1_inactive_in_second_segment_no_force_decomposition_emitted(self) -> None:
        """F1 declared only in p0→p1 → no force_decomposition for p1→p2."""
        ex = _flat_three_phase_F1_only_in_first_segment()
        rules = all_rules_for_exercise_resolved(ex)
        seg2_decomp = _rules_in_family_for_segment(
            rules, "dynamics.force_decomposition", "p1", "p2"
        )
        assert not seg2_decomp, (
            f"PR-γ: F1 absent in p1→p2 should emit no force_decomposition rules; "
            f"got {[r.id for r in seg2_decomp]}"
        )

    def test_F1_inactive_in_second_segment_flat_fy_force_sum_omits_fy1(self) -> None:
        """F1 absent in p1→p2 → flat_fy_force_sum rules for that segment
        must not include fy1 in any rule's needs."""
        ex = _flat_three_phase_F1_only_in_first_segment()
        rules = all_rules_for_exercise_resolved(ex)
        seg2_fy = _rules_in_family_for_segment(rules, "flat.fy_force_sum", "p1", "p2")
        assert seg2_fy, "flat.fy_force_sum is always emitted (K=0 case); expected at least 1 rule"
        for r in seg2_fy:
            needs_names = [ref.name for ref in r.needs]
            assert "fy1" not in needs_names, (
                f"PR-γ: F1 absent in p1→p2 — rule {r.id} should not need fy1; "
                f"got needs {needs_names}"
            )

    def test_F1_inactive_in_second_segment_collinear_force_sum_not_emitted(self) -> None:
        """F1 absent + no friction in p1→p2 → collinear_force_sum should emit
        nothing for that segment (vacuous equation: empty `force_indices` +
        no friction → returns `()`)."""
        ex = _flat_three_phase_F1_only_in_first_segment()
        rules = all_rules_for_exercise_resolved(ex)
        seg2_csum = _rules_in_family_for_segment(
            rules, "dynamics.collinear_force_sum", "p1", "p2"
        )
        assert not seg2_csum, (
            f"PR-γ: F1 absent + no friction in p1→p2 → collinear_force_sum should emit "
            f"nothing; got {[r.id for r in seg2_csum]}"
        )

    def test_F1_active_first_segment_still_emits_force_decomposition(self) -> None:
        """Sanity: segment p0→p1 (where F1 IS active) must still emit
        force_decomposition. This is the inverse check of the new behaviour
        — confirms the fix is per-segment, not blanket disable."""
        ex = _flat_three_phase_F1_only_in_first_segment()
        rules = all_rules_for_exercise_resolved(ex)
        seg1_decomp = _rules_in_family_for_segment(
            rules, "dynamics.force_decomposition", "p0", "p1"
        )
        assert seg1_decomp, (
            "Sanity: F1 IS in p0→p1 — force_decomposition must still emit"
        )


# ----------------------------------------------------------------------
# BFS reachability — plan §4.5 acceptance criterion
# ----------------------------------------------------------------------
def _block_on_floor_three_phase(body: int = 1) -> ParsedExercise:
    """LT-4 block-on-floor pattern: F applied in p0→p1, removed in p1→p2,
    block decelerates via friction in p1→p2. Goal: derive `ax` in p1→p2
    (purely kinematic chain — does NOT need any F<i> term).
    """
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
            f"m|b{body}": 2.0,
            "g": 10.0,
            f"F1|p0|p1|b{body}": 10.0,
            f"th_F1|p0|p1|b{body}": 0.0,
            # Kinematic data in p1→p2 (force-independent derivation of ax):
            f"vx|p1|b{body}": 5.0,
            f"vx|p2|b{body}": 1.0,
            f"dt|p1|p2|b{body}": 2.0,
        },
        goals=[GoalSpec(id="alpha", label="ax_p1p2", quantity=f"ax|p1|p2|b{body}", extra_known={})],
    )


class TestBFSReachabilityAbsentForceSegment:
    """Plan §4.5: pin BFS reachability for a goal in the absent-force segment.

    Pre-PR-γ: BFS would emit phantom force_decomposition / fy1 / fx1 rules
    in p1→p2 with no upstream value chain (dead ends). The kinematic
    fallback still resolved `ax`, so BFS reached `ready` — but cores
    inflated and `blocking_fields` could include phantom requirements.

    Post-PR-γ: phantom rules are not emitted; the kinematic chain reaches
    `ax` directly. Test asserts BFS finds at least one path."""

    def test_ax_in_absent_force_segment_reaches_ready(self) -> None:
        ex = _block_on_floor_three_phase()
        trees = generate_path_trees(ex, config=DiscoveryConfig(max_paths=2000))
        tree = trees.get("alpha")
        assert tree is not None, "Expected goal `alpha` (ax|p1|p2|b1) in trees"
        assert tree.paths, (
            f"PR-γ regression: BFS found 0 paths for ax|p1|p2|b1. "
            f"unique_cores={tree.unique_cores_count}, saturated={tree.paths_saturated}"
        )
        assert not tree.paths_saturated, (
            "PR-γ: BFS saturated for ax|p1|p2|b1 — unexpected"
        )
