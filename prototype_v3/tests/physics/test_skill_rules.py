"""Tests for `physics/domain/skill_rules.py` — orchestrator + helpers.

Per ARCHITECTURE.md §"skill_rules.py" + §IBD-2 + §RQ-9 + §RQ-10.

Two-level rule assembly:
  rules_for_body(exercise, body, segment_rule_families)
    → per-body physics + event constraints
  all_rules_for_exercise(exercise, segment_rule_families_per_body)
    → per_body + cross_body (encounter + N3 + composite)

Force-index helpers:
  _extract_force_indices(exercise, body)              — body-level union
  _segment_force_indices(exercise, body, start, end)  — segment-scoped

Utilities:
  _contiguous_true_runs(flags)
  infer_event_constraints(phase_events, body, phases)

PR-12 takes `segment_rule_families` as parametric arg per Path α —
`resolve_segment_rule_families` lives in PR-13's regime_rule_registry.

Tests use **semantic phase names** (e.g. "release", "impact", "contact_0")
to mirror v3 production conventions.
"""

from __future__ import annotations

import pytest

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    NewtonThirdLawPair,
    ParsedExercise,
    RelationSpec,
    SegmentRegime,
)
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    _all_quantity_keys,
    _contiguous_true_runs,
    _extract_force_indices,
    _segment_force_indices,
    all_physics_rules,
    all_rules_for_exercise,
    infer_event_constraints,
    rules_for_body,
)


# ----------------------------------------------------------------------
# Test fixtures
# ----------------------------------------------------------------------
def _flat_two_phase_exercise(
    *, body: int = 1, with_force: bool = False, extra_known: dict[str, float] | None = None
) -> ParsedExercise:
    """Minimal flat 2-phase body. With/without external force F1."""
    seg = SegmentRegime(
        from_phase="start",
        to_phase="end",
        tags=["contact", "no_friction", "constant_acceleration"],
    )
    known: dict[str, float] = {f"m|b{body}": 1.0}
    if with_force:
        known[f"F1|start|end|b{body}"] = 10.0
        known[f"th_F1|start|end|b{body}"] = 0.0
    if extra_known:
        known.update(extra_known)
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=body, phases=["start", "end"], phase_events={}, segment_regimes=[seg]),
        ],
        known=known,
        goals=[GoalSpec(id="alpha", label="ax", quantity=f"ax|start|end|b{body}", extra_known={})],
    )


def _free_fall_exercise() -> ParsedExercise:
    """Free-fall: drop from `release`, hit ground at `impact`."""
    seg = SegmentRegime(from_phase="release", to_phase="impact", tags=["free_flight"])
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=1,
                phases=["release", "impact"],
                phase_events={"impact": "ground_impact"},
                segment_regimes=[seg],
            ),
        ],
        known={"m|b1": 2.0, "g": 10.0, "y|release|b1": 30.0, "vy|release|b1": 0.0, "vx|release|b1": 0.0},
        goals=[GoalSpec(id="alpha", label="vy_impact", quantity="vy|impact|b1", extra_known={})],
    )


def _multi_segment_friction_exercise() -> ParsedExercise:
    """Rough segment 1 (moving_right) + smooth segment 2 (moving_right).
    Mirrors `multi_segment_friction` acceptance fixture structure."""
    seg1 = SegmentRegime(
        from_phase="start",
        to_phase="surface_change",
        tags=["contact", "rough_surface", "moving_right", "constant_acceleration"],
    )
    seg2 = SegmentRegime(
        from_phase="surface_change",
        to_phase="stop",
        tags=["contact", "no_friction", "moving_right", "constant_acceleration"],
    )
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=1,
                phases=["start", "surface_change", "stop"],
                phase_events={},
                segment_regimes=[seg1, seg2],
            ),
        ],
        known={"m|b1": 2.0, "g": 10.0, "mu|b1": 0.3, "vx|start|b1": 5.0},
        goals=[GoalSpec(id="alpha", label="vx_stop", quantity="vx|stop|b1", extra_known={})],
    )


def _two_body_contact_flat_exercise() -> ParsedExercise:
    """2-body push: F on body 1, both bodies linked by N3 + same_ax."""
    seg = SegmentRegime(
        from_phase="contact_0",
        to_phase="release_1",
        tags=["contact", "no_friction", "constant_acceleration"],
    )
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(body=1, phases=["contact_0", "release_1"], phase_events={}, segment_regimes=[seg]),
            BodyTimeline(body=2, phases=["contact_0", "release_1"], phase_events={}, segment_regimes=[seg]),
        ],
        known={
            "F1|contact_0|release_1|b1": 20.0,
            "th_F1|contact_0|release_1|b1": 0.0,
            "m|b1": 3.0,
            "m|b2": 2.0,
        },
        goals=[GoalSpec(id="alpha", label="ax", quantity="ax|contact_0|release_1|b1", extra_known={})],
        relations=[
            RelationSpec(
                kind="same_ax",
                body_a=1,
                body_b=2,
                phase_a="contact_0",
                phase_b="contact_0",
                end_phase_a="release_1",
                end_phase_b="release_1",
            )
        ],
        newton_third_law_pairs=[
            NewtonThirdLawPair(
                segment=("contact_0", "release_1"),
                body_a=1,
                force_index_a=2,
                body_b=2,
                force_index_b=1,
            )
        ],
    )


# ======================================================================
# _all_quantity_keys — union of known + goal.quantity + extra_known
# ======================================================================
class TestAllQuantityKeys:
    def test_includes_known_keys(self) -> None:
        ex = _flat_two_phase_exercise(with_force=True)
        keys = _all_quantity_keys(ex)
        assert "F1|start|end|b1" in keys
        assert "m|b1" in keys

    def test_includes_goal_quantity(self) -> None:
        ex = _flat_two_phase_exercise()
        keys = _all_quantity_keys(ex)
        assert "ax|start|end|b1" in keys

    def test_includes_extra_known(self) -> None:
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])],
                )
            ],
            known={"m|b1": 1.0},
            goals=[
                GoalSpec(
                    id="alpha",
                    label="x",
                    quantity="ax|a|b|b1",
                    extra_known={"F1|a|b|b1": 5.0},
                )
            ],
        )
        keys = _all_quantity_keys(ex)
        assert "F1|a|b|b1" in keys


# ======================================================================
# _extract_force_indices — body-level union
# ======================================================================
class TestExtractForceIndices:
    def test_single_force_in_known(self) -> None:
        ex = _flat_two_phase_exercise(with_force=True)
        assert _extract_force_indices(ex, body=1) == frozenset({1})

    def test_force_in_goal_quantity(self) -> None:
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="F2|a|b|b1", extra_known={})],
        )
        assert _extract_force_indices(ex, body=1) == frozenset({2})

    def test_union_across_known_and_goal(self) -> None:
        """Spec acceptance: returns {1, 2} when known has fx1 and goal asks F2."""
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])],
                )
            ],
            known={"fx1|a|b|b1": 5.0, "m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="F2|a|b|b1", extra_known={})],
        )
        assert _extract_force_indices(ex, body=1) == frozenset({1, 2})

    def test_filters_by_body(self) -> None:
        """Forces on body 2 not returned when querying body 1."""
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])],
                ),
                BodyTimeline(
                    body=2,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])],
                ),
            ],
            known={"fx1|a|b|b1": 5.0, "fx2|a|b|b2": 7.0, "m|b1": 1.0, "m|b2": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|a|b|b1", extra_known={})],
        )
        assert _extract_force_indices(ex, body=1) == frozenset({1})
        assert _extract_force_indices(ex, body=2) == frozenset({2})

    def test_friction_tokens_excluded(self) -> None:
        """`fx_friction`, `f`, `fs_friction` must NOT appear in force indices."""
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[
                        SegmentRegime(from_phase="a", to_phase="b", tags=["contact", "rough_surface"])
                    ],
                )
            ],
            known={"fx_friction|a|b|b1": -3.0, "f|a|b|b1": 3.0, "m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|a|b|b1", extra_known={})],
        )
        assert _extract_force_indices(ex, body=1) == frozenset()

    def test_inclined_force_indices_via_fs_fn(self) -> None:
        """fs1, fn1 (slope-frame indexed) ARE force tokens in v3 (per Q1 research)."""
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[SegmentRegime(from_phase="a", to_phase="b", tags=["inclined_plane"])],
                )
            ],
            known={"fs1|a|b|b1": 5.0, "m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|a|b|b1", extra_known={})],
        )
        # fs1 IS an indexed force component (slope frame) → should appear
        assert 1 in _extract_force_indices(ex, body=1)


# ======================================================================
# _segment_force_indices — segment-scoped
# ======================================================================
class TestSegmentForceIndices:
    def test_only_includes_segment_specific_forces(self) -> None:
        """Acceptance: returns {1} for (start,surface_change) and set() for
        (surface_change,stop) when only fx1|start|surface_change|b1 is in known."""
        seg1 = SegmentRegime(
            from_phase="start",
            to_phase="surface_change",
            tags=["contact", "rough_surface"],
        )
        seg2 = SegmentRegime(
            from_phase="surface_change",
            to_phase="stop",
            tags=["contact", "no_friction"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["start", "surface_change", "stop"],
                    phase_events={},
                    segment_regimes=[seg1, seg2],
                )
            ],
            known={"fx1|start|surface_change|b1": 5.0, "m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="vx|stop|b1", extra_known={})],
        )
        assert _segment_force_indices(ex, body=1, start="start", end="surface_change") == frozenset({1})
        assert _segment_force_indices(ex, body=1, start="surface_change", end="stop") == frozenset()

    def test_friction_tokens_excluded(self) -> None:
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[
                        SegmentRegime(from_phase="a", to_phase="b", tags=["contact", "rough_surface"])
                    ],
                )
            ],
            known={"fx_friction|a|b|b1": -3.0, "f|a|b|b1": 3.0, "m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|a|b|b1", extra_known={})],
        )
        assert _segment_force_indices(ex, body=1, start="a", end="b") == frozenset()


# ======================================================================
# _contiguous_true_runs
# ======================================================================
class TestContiguousTrueRuns:
    def test_empty(self) -> None:
        assert _contiguous_true_runs([]) == []

    def test_all_false(self) -> None:
        assert _contiguous_true_runs([False, False, False]) == []

    def test_all_true(self) -> None:
        assert _contiguous_true_runs([True, True, True]) == [[0, 1, 2]]

    def test_single_run_at_start(self) -> None:
        assert _contiguous_true_runs([True, True, False]) == [[0, 1]]

    def test_single_run_at_end(self) -> None:
        assert _contiguous_true_runs([False, True, True]) == [[1, 2]]

    def test_two_separate_runs(self) -> None:
        # Spec example
        result = _contiguous_true_runs([True, True, False, True, True, True])
        assert result == [[0, 1], [3, 4, 5]]

    def test_alternating(self) -> None:
        assert _contiguous_true_runs([True, False, True, False, True]) == [[0], [2], [4]]


# ======================================================================
# infer_event_constraints — RQ-10 simple loop
# ======================================================================
class TestInferEventConstraints:
    def test_empty_phase_events_returns_empty(self) -> None:
        rules = infer_event_constraints({}, body=1, phases=["release", "impact"])
        assert rules == ()

    def test_single_event_emits_constraints(self) -> None:
        rules = infer_event_constraints({"impact": "ground_impact"}, body=1, phases=["release", "impact"])
        # PR-26: ground_impact's `y=0` was moved to implied given (preloader).
        # Only the signed-vy fallback remains as a BFS rule (it's a derivation).
        assert len(rules) == 1
        assert all(r.family.startswith("events.ground_impact") for r in rules)
        assert rules[0].produces.name == "vy"

    def test_multiple_events(self) -> None:
        rules = infer_event_constraints(
            {"apex": "apex", "impact": "ground_impact"},
            body=1,
            phases=["launch_0", "apex", "impact"],
        )
        # PR-13e: apex no longer emits a rule (vy=0 preloaded as implied given).
        # PR-26: ground_impact's y=0 also moved to implied given; only the
        # signed-vy fallback remains as a rule.
        assert len(rules) == 1

    def test_unknown_event_raises(self) -> None:
        """RQ-10: unknown event names raise ValueError (fail fast)."""
        with pytest.raises(ValueError):
            infer_event_constraints({"impact": "not_a_real_event"}, body=1, phases=["release", "impact"])


# ======================================================================
# all_physics_rules — IBD-2 Case 1 (single-phase reference body)
# ======================================================================
class TestSinglePhaseBody:
    def test_returns_empty_tuple(self) -> None:
        """IBD-2 Case 1: single-phase body (anchor/reference) → no rules."""
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["origin"],
                    phase_events={},
                    segment_regimes=[],
                )
            ],
            known={"m|b1": 0.0, "x|origin|b1": 0.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="x|origin|b1", extra_known={})],
        )
        rules = all_physics_rules(ex, ["origin"], body=1, segment_rule_families={})
        assert rules == ()


# ======================================================================
# all_physics_rules — flat segment dispatch
# ======================================================================
class TestFlatSegmentDispatch:
    def test_emits_kinematics_const_accel(self) -> None:
        ex = _flat_two_phase_exercise()
        seg_families = {("start", "end"): frozenset({"contact", "no_friction", "kinematics.const_accel"})}
        rules = all_physics_rules(ex, ["start", "end"], 1, seg_families)
        families = {r.family for r in rules}
        assert "kinematics.const_accel" in families

    def test_emits_newton_axis_carried_over(self) -> None:
        ex = _flat_two_phase_exercise()
        seg_families = {("start", "end"): frozenset({"contact", "no_friction"})}
        rules = all_physics_rules(ex, ["start", "end"], 1, seg_families)
        families = {r.family for r in rules}
        assert "dynamics.newton_x" in families
        assert "dynamics.newton_y" in families

    def test_emits_force_decomposition_per_force(self) -> None:
        ex = _flat_two_phase_exercise(with_force=True)
        seg_families = {("start", "end"): frozenset({"contact", "no_friction"})}
        rules = all_physics_rules(ex, ["start", "end"], 1, seg_families)
        families = {r.family for r in rules}
        assert "dynamics.force_decomposition" in families

    def test_does_not_emit_inclined_families(self) -> None:
        ex = _flat_two_phase_exercise()
        seg_families = {("start", "end"): frozenset({"contact", "no_friction"})}
        rules = all_physics_rules(ex, ["start", "end"], 1, seg_families)
        families = {r.family for r in rules}
        assert "inclined_plane.gravity_decomposition" not in families
        assert "inclined_plane.newton_slope" not in families


# ======================================================================
# all_physics_rules — friction motion-direction dispatch
# ======================================================================
class TestFrictionDispatch:
    def test_moving_right_emits_fx_friction_family(self) -> None:
        ex = _multi_segment_friction_exercise()
        seg_families = {
            ("start", "surface_change"): frozenset(
                {
                    "contact",
                    "rough_surface",
                    "moving_right",
                    "flat.fx_friction_moving_right",
                    "energy.work_friction_flat",
                    "kinematics.const_accel",
                }
            ),
            ("surface_change", "stop"): frozenset({"contact", "no_friction", "kinematics.const_accel"}),
        }
        rules = all_physics_rules(ex, ["start", "surface_change", "stop"], 1, seg_families)
        families = {r.family for r in rules}
        assert "flat.fx_friction_moving_right" in families
        assert "energy.work_friction_flat" in families

    def test_moving_left_emits_fx_friction_left(self) -> None:
        seg = SegmentRegime(
            from_phase="start",
            to_phase="stop",
            tags=["contact", "rough_surface", "moving_left", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["start", "stop"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 1.0, "mu|b1": 0.3},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|start|stop|b1", extra_known={})],
        )
        seg_families = {("start", "stop"): frozenset({"flat.fx_friction_moving_left"})}
        rules = all_physics_rules(ex, ["start", "stop"], 1, seg_families)
        families = {r.family for r in rules}
        assert "flat.fx_friction_moving_left" in families


# ======================================================================
# all_physics_rules — inclined-plane dispatch
# ======================================================================
class TestInclinedDispatch:
    def test_emits_gravity_decomposition(self) -> None:
        seg = SegmentRegime(
            from_phase="release",
            to_phase="bottom",
            tags=["inclined_plane", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["release", "bottom"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 2.0, "g": 10.0, "phi|release|bottom|b1": 30.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|release|bottom|b1", extra_known={})],
        )
        seg_families = {
            ("release", "bottom"): frozenset(
                {
                    "inclined_plane",
                    "no_friction",
                    "inclined_plane.kinematics_const_accel",
                }
            )
        }
        rules = all_physics_rules(ex, ["release", "bottom"], 1, seg_families)
        families = {r.family for r in rules}
        assert "inclined_plane.gravity_decomposition" in families
        assert "inclined_plane.newton_slope" in families
        assert "inclined_plane.kinematics_const_accel" in families

    def test_does_not_emit_flat_kinematics_on_inclined(self) -> None:
        seg = SegmentRegime(
            from_phase="release",
            to_phase="bottom",
            tags=["inclined_plane", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["release", "bottom"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 2.0, "g": 10.0, "phi|release|bottom|b1": 30.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|release|bottom|b1", extra_known={})],
        )
        # Tag set has inclined_plane but NOT "kinematics.const_accel"
        seg_families = {("release", "bottom"): frozenset({"inclined_plane", "no_friction"})}
        rules = all_physics_rules(ex, ["release", "bottom"], 1, seg_families)
        families = {r.family for r in rules}
        assert "kinematics.const_accel" not in families
        assert "kinematics.uniform" not in families


# ======================================================================
# all_physics_rules — free flight
# ======================================================================
class TestFreeFlightDispatch:
    def test_emits_projectile_motion(self) -> None:
        ex = _free_fall_exercise()
        seg_families = {("release", "impact"): frozenset({"free_flight"})}
        rules = all_physics_rules(ex, ["release", "impact"], 1, seg_families)
        families = {r.family for r in rules}
        assert "projectile.velocity_update_y" in families
        assert "projectile.displacement_update_y" in families

    def test_launch_decomposition_only_first_segment(self) -> None:
        seg1 = SegmentRegime(
            from_phase="launch_0",
            to_phase="apex_1",
            tags=["free_flight"],
        )
        seg2 = SegmentRegime(
            from_phase="apex_1",
            to_phase="impact_2",
            tags=["free_flight"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["launch_0", "apex_1", "impact_2"],
                    phase_events={"apex_1": "apex", "impact_2": "ground_impact"},
                    segment_regimes=[seg1, seg2],
                )
            ],
            known={"m|b1": 1.0, "g": 10.0, "vm|launch_0|b1": 20.0, "th|launch_0|b1": 30.0},
            goals=[
                GoalSpec(
                    id="alpha",
                    label="x",
                    quantity="vy|impact_2|b1",
                    extra_known={},
                )
            ],
        )
        # Only the first segment carries the launch decomposition flag
        seg_families = {
            ("launch_0", "apex_1"): frozenset(
                {
                    "free_flight",
                    "kinematics.projectile_launch_decomposition",
                }
            ),
            ("apex_1", "impact_2"): frozenset({"free_flight"}),
        }
        rules = all_physics_rules(ex, ["launch_0", "apex_1", "impact_2"], 1, seg_families)
        # Decomposition rules should be emitted (gated on first segment)
        decomposition_rules = [
            r
            for r in rules
            if r.family.startswith("projectile.decomposition")
            or r.family.startswith("projectile.inverse_magnitude")
            or r.family.startswith("projectile.angle_from")
        ]
        assert len(decomposition_rules) > 0


# ======================================================================
# all_physics_rules — IBD-2 Case 3: shared-acceleration partitioning
# ======================================================================
class TestIBD2Case3:
    def test_two_flat_shared_segments_emit_linking(self) -> None:
        """Two consecutive flat segments tagged constant_acceleration_shared
        → emit ax linking rules."""
        seg1 = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["contact", "no_friction", "constant_acceleration", "constant_acceleration_shared"],
        )
        seg2 = SegmentRegime(
            from_phase="p1",
            to_phase="p2",
            tags=["contact", "no_friction", "constant_acceleration", "constant_acceleration_shared"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1", "p2"],
                    phase_events={},
                    segment_regimes=[seg1, seg2],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
        )
        seg_families = {
            ("p0", "p1"): frozenset({"constant_acceleration_shared", "kinematics.const_accel"}),
            ("p1", "p2"): frozenset({"constant_acceleration_shared", "kinematics.const_accel"}),
        }
        rules = all_physics_rules(ex, ["p0", "p1", "p2"], 1, seg_families)
        families = {r.family for r in rules}
        assert "kinematics.constant_acceleration_link_x" in families

    def test_single_shared_segment_no_op(self) -> None:
        """Single segment with constant_acceleration_shared → no linking
        (need ≥ 2 segments)."""
        seg = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["contact", "no_friction", "constant_acceleration", "constant_acceleration_shared"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
        )
        seg_families = {("p0", "p1"): frozenset({"constant_acceleration_shared", "kinematics.const_accel"})}
        rules = all_physics_rules(ex, ["p0", "p1"], 1, seg_families)
        families = {r.family for r in rules}
        # Single-segment shared tag → no-op
        assert "kinematics.constant_acceleration_link_x" not in families
        assert "kinematics.constant_acceleration_link_s" not in families

    def test_partition_no_cross_frame_linking(self) -> None:
        """Spec acceptance: 3-segment timeline `[shared, shared, shared]` with
        inclined_plane on segment 2 only. Partition: flat={seg1, seg3} (not
        contiguous), inclined={seg2}. NO linking rules emitted (flat group is
        non-contiguous, inclined group is single-element, never cross-frame)."""
        seg1 = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["contact", "constant_acceleration_shared", "constant_acceleration"],
        )
        seg2 = SegmentRegime(
            from_phase="p1",
            to_phase="p2",
            tags=["inclined_plane", "constant_acceleration_shared", "constant_acceleration"],
        )
        seg3 = SegmentRegime(
            from_phase="p2",
            to_phase="p3",
            tags=["contact", "constant_acceleration_shared", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1", "p2", "p3"],
                    phase_events={},
                    segment_regimes=[seg1, seg2, seg3],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|p0|p1|b1", extra_known={})],
        )
        seg_families = {
            ("p0", "p1"): frozenset({"constant_acceleration_shared", "kinematics.const_accel"}),
            ("p1", "p2"): frozenset(
                {"constant_acceleration_shared", "inclined_plane", "inclined_plane.kinematics_const_accel"}
            ),
            ("p2", "p3"): frozenset({"constant_acceleration_shared", "kinematics.const_accel"}),
        }
        rules = all_physics_rules(ex, ["p0", "p1", "p2", "p3"], 1, seg_families)
        families = {r.family for r in rules}
        # Inclined group has 1 segment → no linking
        assert "kinematics.constant_acceleration_link_s" not in families


# ======================================================================
# all_physics_rules — energy mechanical conservation runs
# ======================================================================
class TestEnergyConservationRuns:
    def test_two_conservative_segments_emit_conservation(self) -> None:
        """Two no_friction segments without external forces → contiguous
        conservative run → emit Em conservation across all 3 phases."""
        seg1 = SegmentRegime(from_phase="release", to_phase="apex", tags=["free_flight"])
        seg2 = SegmentRegime(from_phase="apex", to_phase="impact", tags=["free_flight"])
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["release", "apex", "impact"],
                    phase_events={"apex": "apex", "impact": "ground_impact"},
                    segment_regimes=[seg1, seg2],
                )
            ],
            known={"m|b1": 1.0, "g": 10.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="vm|impact|b1", extra_known={})],
        )
        seg_families = {
            ("release", "apex"): frozenset({"free_flight"}),
            ("apex", "impact"): frozenset({"free_flight"}),
        }
        rules = all_physics_rules(ex, ["release", "apex", "impact"], 1, seg_families)
        families = {r.family for r in rules}
        assert "energy.mechanical_conservation" in families

    def test_friction_segment_blocks_conservation(self) -> None:
        """rough_surface segment blocks Em conservation across it. The
        no_friction (smooth) segment is its own conservative run → emits
        conservation only between its 2 endpoints (surface_change, stop)."""
        ex = _multi_segment_friction_exercise()
        seg_families = {
            ("start", "surface_change"): frozenset(
                {
                    "contact",
                    "rough_surface",
                    "moving_right",
                    "flat.fx_friction_moving_right",
                    "energy.work_friction_flat",
                    "kinematics.const_accel",
                }
            ),
            ("surface_change", "stop"): frozenset({"contact", "no_friction", "kinematics.const_accel"}),
        }
        rules = all_physics_rules(ex, ["start", "surface_change", "stop"], 1, seg_families)
        cons_rules = [r for r in rules if r.family == "energy.mechanical_conservation"]
        # Only segment 2 is conservative → conservation between its endpoints only
        produced_phases = {(r.needs[0].phase, r.produces.phase) for r in cons_rules}
        # Must NOT span across the rough segment (no rules involving "start")
        assert all("start" not in pair for pair in produced_phases)
        # Must emit the 2 within-run rules (surface_change → stop, stop → surface_change)
        assert produced_phases == {("surface_change", "stop"), ("stop", "surface_change")}

    def test_external_force_blocks_conservation(self) -> None:
        """no_friction segment WITH external force → not conservative."""
        ex = _flat_two_phase_exercise(with_force=True)
        seg_families = {("start", "end"): frozenset({"contact", "no_friction", "kinematics.const_accel"})}
        rules = all_physics_rules(ex, ["start", "end"], 1, seg_families)
        cons_rules = [r for r in rules if r.family == "energy.mechanical_conservation"]
        # External force F1 is in known → segment not conservative → no conservation
        assert cons_rules == []


# ======================================================================
# all_physics_rules — multi-segment friction (segment-specific scopes)
# ======================================================================
class TestMultiSegmentFrictionScoping:
    def test_segment1_friction_does_not_pollute_segment2(self) -> None:
        """Acceptance: rules emitted per segment have segment-specific scopes;
        segment 1's friction rule does NOT pollute segment 2."""
        ex = _multi_segment_friction_exercise()
        seg_families = {
            ("start", "surface_change"): frozenset(
                {
                    "contact",
                    "rough_surface",
                    "moving_right",
                    "flat.fx_friction_moving_right",
                    "kinematics.const_accel",
                }
            ),
            ("surface_change", "stop"): frozenset({"contact", "no_friction", "kinematics.const_accel"}),
        }
        rules = all_physics_rules(ex, ["start", "surface_change", "stop"], 1, seg_families)
        # All friction rules should be scoped to segment 1
        friction_rules = [r for r in rules if r.family == "flat.fx_friction_moving_right"]
        for r in friction_rules:
            assert r.produces.phase == "start"
            assert r.produces.end_phase == "surface_change"


# ======================================================================
# rules_for_body — per-body physics + events
# ======================================================================
class TestRulesForBody:
    def test_concatenates_physics_and_events(self) -> None:
        ex = _free_fall_exercise()
        seg_families = {("release", "impact"): frozenset({"free_flight"})}
        rules = rules_for_body(ex, body=1, segment_rule_families=seg_families)
        # Should include both physics families and event constraint families
        families = {r.family for r in rules}
        assert any(f.startswith("projectile.") for f in families)
        assert any(f.startswith("events.") for f in families)


# ======================================================================
# all_rules_for_exercise — top-level orchestrator
# ======================================================================
class TestAllRulesForExercise:
    def test_empty_relations_no_cross_body(self) -> None:
        """Empty relations + N3 → cross-body rule list is empty (no
        encounter / N3 / composite emissions)."""
        ex = _flat_two_phase_exercise()
        seg_families_per_body = {
            1: {("start", "end"): frozenset({"contact", "no_friction", "kinematics.const_accel"})},
        }
        rules = all_rules_for_exercise(ex, seg_families_per_body)
        families = {r.family for r in rules}
        assert not any(f.startswith("cross_body.") for f in families)

    def test_two_body_with_n3_emits_cross_body(self) -> None:
        ex = _two_body_contact_flat_exercise()
        seg_families_per_body = {
            1: {("contact_0", "release_1"): frozenset({"contact", "no_friction", "kinematics.const_accel"})},
            2: {("contact_0", "release_1"): frozenset({"contact", "no_friction", "kinematics.const_accel"})},
        }
        rules = all_rules_for_exercise(ex, seg_families_per_body)
        families = {r.family for r in rules}
        # N3 + composite + shared_acceleration should all appear
        assert "cross_body.newton_third_law" in families
        assert "cross_body.composite_system_newton" in families
        assert "cross_body.shared_acceleration" in families


# ======================================================================
# Targeted dispatcher coverage — gated families
# ======================================================================
class TestGatedFamilyCoverage:
    def test_kinematics_uniform_dispatched(self) -> None:
        """flat segment with kinematics.uniform tag → emits uniform laws."""
        seg = SegmentRegime(
            from_phase="a",
            to_phase="b",
            tags=["contact", "no_friction", "uniform_velocity"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="vx|b|b1", extra_known={})],
        )
        seg_families = {("a", "b"): frozenset({"contact", "no_friction", "kinematics.uniform"})}
        rules = all_physics_rules(ex, ["a", "b"], 1, seg_families)
        families = {r.family for r in rules}
        assert "kinematics.uniform" in families

    def test_flat_fy_equilibrium_dispatched(self) -> None:
        seg = SegmentRegime(
            from_phase="a",
            to_phase="b",
            tags=["contact", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ax|a|b|b1", extra_known={})],
        )
        seg_families = {("a", "b"): frozenset({"flat.fy_equilibrium"})}
        rules = all_physics_rules(ex, ["a", "b"], 1, seg_families)
        families = {r.family for r in rules}
        assert "flat.fy_equilibrium" in families

    def test_flat_newton_y_dispatched(self) -> None:
        seg = SegmentRegime(
            from_phase="a",
            to_phase="b",
            tags=["contact", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 1.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="ay|a|b|b1", extra_known={})],
        )
        seg_families = {("a", "b"): frozenset({"flat.newton_y"})}
        rules = all_physics_rules(ex, ["a", "b"], 1, seg_families)
        families = {r.family for r in rules}
        assert "flat.newton_y" in families

    def test_inclined_fs_friction_down_dispatched(self) -> None:
        seg = SegmentRegime(
            from_phase="release",
            to_phase="bottom",
            tags=["inclined_plane", "rough_surface", "sliding_down", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["release", "bottom"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 2.0, "g": 10.0, "mu|b1": 0.3, "phi|release|bottom|b1": 30.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|release|bottom|b1", extra_known={})],
        )
        seg_families = {
            ("release", "bottom"): frozenset(
                {
                    "inclined_plane",
                    "inclined_plane.fs_friction_down",
                    "inclined_plane.kinematics_const_accel",
                    "inclined_plane.velocity_sign_down",
                    "energy.work_friction_inclined",
                }
            )
        }
        rules = all_physics_rules(ex, ["release", "bottom"], 1, seg_families)
        families = {r.family for r in rules}
        assert "inclined_plane.fs_friction_down" in families
        assert "inclined_plane.velocity_sign_down" in families
        assert "energy.work_friction_inclined" in families

    def test_inclined_fs_friction_up_dispatched(self) -> None:
        seg = SegmentRegime(
            from_phase="bottom",
            to_phase="top",
            tags=["inclined_plane", "rough_surface", "sliding_up", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["bottom", "top"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 2.0, "g": 10.0, "mu|b1": 0.3, "phi|bottom|top|b1": 30.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|bottom|top|b1", extra_known={})],
        )
        seg_families = {
            ("bottom", "top"): frozenset(
                {
                    "inclined_plane",
                    "inclined_plane.fs_friction_up",
                    "inclined_plane.kinematics_const_accel",
                    "inclined_plane.velocity_sign_up",
                }
            )
        }
        rules = all_physics_rules(ex, ["bottom", "top"], 1, seg_families)
        families = {r.family for r in rules}
        assert "inclined_plane.fs_friction_up" in families
        assert "inclined_plane.velocity_sign_up" in families

    def test_inclined_frame_force_decomposition_per_index(self) -> None:
        """Inclined segment with external force F1 → emits inclined-frame
        force decomposition rules per index."""
        seg = SegmentRegime(
            from_phase="a",
            to_phase="b",
            tags=["inclined_plane", "no_friction", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={
                "m|b1": 2.0,
                "g": 10.0,
                "phi|a|b|b1": 30.0,
                "F1|a|b|b1": 5.0,
                "th_F1|a|b|b1": 0.0,
            },
            goals=[GoalSpec(id="alpha", label="x", quantity="as|a|b|b1", extra_known={})],
        )
        seg_families = {
            ("a", "b"): frozenset(
                {
                    "inclined_plane",
                    "inclined_plane.kinematics_const_accel",
                }
            )
        }
        rules = all_physics_rules(ex, ["a", "b"], 1, seg_families)
        families = {r.family for r in rules}
        assert "inclined_plane.slope_force_decomposition" in families
        # Energy work_external_force_inclined also fires (per-segment force index)
        assert "energy.work_external_force_inclined" in families

    def test_inclined_kinematics_uniform_dispatched(self) -> None:
        seg = SegmentRegime(
            from_phase="a",
            to_phase="b",
            tags=["inclined_plane", "no_friction", "uniform_velocity"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["a", "b"],
                    phase_events={},
                    segment_regimes=[seg],
                )
            ],
            known={"m|b1": 1.0, "phi|a|b|b1": 30.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="vs|b|b1", extra_known={})],
        )
        seg_families = {
            ("a", "b"): frozenset(
                {
                    "inclined_plane",
                    "inclined_plane.kinematics_uniform",
                }
            )
        }
        rules = all_physics_rules(ex, ["a", "b"], 1, seg_families)
        families = {r.family for r in rules}
        assert "inclined_plane.kinematics_uniform" in families

    def test_inclined_shared_linking_two_segments(self) -> None:
        """Two consecutive inclined segments tagged constant_acceleration_shared
        → emit `as` linking rules."""
        seg1 = SegmentRegime(
            from_phase="p0",
            to_phase="p1",
            tags=["inclined_plane", "constant_acceleration_shared", "constant_acceleration"],
        )
        seg2 = SegmentRegime(
            from_phase="p1",
            to_phase="p2",
            tags=["inclined_plane", "constant_acceleration_shared", "constant_acceleration"],
        )
        ex = ParsedExercise(
            body_timelines=[
                BodyTimeline(
                    body=1,
                    phases=["p0", "p1", "p2"],
                    phase_events={},
                    segment_regimes=[seg1, seg2],
                )
            ],
            known={"m|b1": 1.0, "phi|p0|p1|b1": 30.0, "phi|p1|p2|b1": 30.0},
            goals=[GoalSpec(id="alpha", label="x", quantity="as|p0|p1|b1", extra_known={})],
        )
        seg_families = {
            ("p0", "p1"): frozenset(
                {"inclined_plane", "constant_acceleration_shared", "inclined_plane.kinematics_const_accel"}
            ),
            ("p1", "p2"): frozenset(
                {"inclined_plane", "constant_acceleration_shared", "inclined_plane.kinematics_const_accel"}
            ),
        }
        rules = all_physics_rules(ex, ["p0", "p1", "p2"], 1, seg_families)
        families = {r.family for r in rules}
        assert "kinematics.constant_acceleration_link_s" in families


# ======================================================================
# Determinism
# ======================================================================
class TestDeterminism:
    def test_all_physics_rules_deterministic(self) -> None:
        ex = _free_fall_exercise()
        seg_families = {("release", "impact"): frozenset({"free_flight"})}
        a = all_physics_rules(ex, ["release", "impact"], 1, seg_families)
        b = all_physics_rules(ex, ["release", "impact"], 1, seg_families)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)

    def test_all_rules_for_exercise_deterministic(self) -> None:
        ex = _two_body_contact_flat_exercise()
        seg_families_per_body = {
            1: {("contact_0", "release_1"): frozenset({"contact", "no_friction", "kinematics.const_accel"})},
            2: {("contact_0", "release_1"): frozenset({"contact", "no_friction", "kinematics.const_accel"})},
        }
        a = all_rules_for_exercise(ex, seg_families_per_body)
        b = all_rules_for_exercise(ex, seg_families_per_body)
        assert tuple(r.id for r in a) == tuple(r.id for r in b)
