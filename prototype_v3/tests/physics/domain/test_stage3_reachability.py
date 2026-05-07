"""PR-B1: Stage 3 reachability wiring (closes finding 1.3 of post-implementation
review 2026-05-04).

Pins the contract that `check_solve_preconditions` actually runs a rule-frontier
closure walk per goal — replacing the pre-PR-B1 stub that hard-coded every goal
to `"ready"`.

Strategy A (root-blocker backward chain) is the spec'd reporting strategy: when
a goal is unreachable, `blocking_fields[goal.id]` returns render strings of
*root* prereqs (givens that are missing AND cannot be derived), not proximate
producer prereqs. See unified implementation plan §5 PR-B1.
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    ParsedExercise,
    SegmentRegime,
    check_solve_preconditions,
)


def _make_exercise(
    *,
    known: dict[str, float],
    goals: list[GoalSpec],
    body_timelines: list[BodyTimeline] | None = None,
) -> ParsedExercise:
    """Convenience factory for synthetic exercises in this file."""
    if body_timelines is None:
        body_timelines = [
            BodyTimeline(
                body=1,
                phases=["drop_0", "impact_1"],
                phase_events={"impact_1": "ground_impact"},
                segment_regimes=[
                    SegmentRegime(from_phase="drop_0", to_phase="impact_1", tags=["free_flight"])
                ],
            )
        ]
    return ParsedExercise(
        body_timelines=body_timelines,
        known=known,
        goals=goals,
        interactions=[],
    )


# ----------------------------------------------------------------------
# Reachable goal — basic green path
# ----------------------------------------------------------------------
class TestReachableGoal:
    def test_reachable_goal_marked_ready(self) -> None:
        # Free-fall fixture pattern: drop from y=20 with vy0=0, find vy at impact.
        # All givens present → goal `vy|impact_1|b1` is reachable via the
        # kinematic chain.
        ex = _make_exercise(
            known={
                "g": 9.81,
                "m|b1": 1.0,
                "y|drop_0|b1": 20.0,
                "y|impact_1|b1": 0.0,
                "vx|drop_0|b1": 0.0,
                "vy|drop_0|b1": 0.0,
            },
            goals=[GoalSpec(id="alpha", label="vy at impact", quantity="vy|impact_1|b1")],
        )
        report = check_solve_preconditions(ex)
        assert report.per_goal_outcome["alpha"] == "ready"
        assert report.blocking_fields["alpha"] == ()
        assert report.ok is True


# ----------------------------------------------------------------------
# Unreachable goal — root blocker reporting
# ----------------------------------------------------------------------
class TestUnreachableGoal:
    def test_unreachable_goal_marked_fallback_with_blockers(self) -> None:
        # Same as above but missing `g` (and the regime preloader's
        # gravitational-constant resolution gracefully skips).
        # `vy|impact_1|b1` cannot be derived without `g` → fallback.
        ex = _make_exercise(
            known={
                "m|b1": 1.0,
                "y|drop_0|b1": 20.0,
                "vx|drop_0|b1": 0.0,
                "vy|drop_0|b1": 0.0,
                # `g` deliberately missing
                # `y|impact_1|b1` deliberately missing
            },
            goals=[GoalSpec(id="alpha", label="vy at impact", quantity="vy|impact_1|b1")],
        )
        report = check_solve_preconditions(ex)
        assert report.per_goal_outcome["alpha"] == "fallback"
        # blocking_fields must be a non-empty tuple of render strings
        assert report.blocking_fields["alpha"] != ()
        assert report.ok is False
        # Aggregate summary should be "fallback" (unreachability dominates).
        assert report.summary == "fallback"


# ----------------------------------------------------------------------
# Per-goal granularity (mixed outcomes)
# ----------------------------------------------------------------------
class TestPerGoalGranularity:
    def test_mixed_goals_have_per_goal_outcome(self) -> None:
        # Two goals: one with reachable target, one without.
        # `vy|impact_1|b1` is reachable; `extra_orphan_quantity|b1` is not.
        ex = _make_exercise(
            known={
                "g": 9.81,
                "m|b1": 1.0,
                "y|drop_0|b1": 20.0,
                "y|impact_1|b1": 0.0,
                "vx|drop_0|b1": 0.0,
                "vy|drop_0|b1": 0.0,
            },
            goals=[
                GoalSpec(id="alpha", label="vy", quantity="vy|impact_1|b1"),
                GoalSpec(id="beta", label="phantom", quantity="phantom_qty|b1"),
            ],
        )
        report = check_solve_preconditions(ex)
        assert report.per_goal_outcome["alpha"] == "ready"
        assert report.per_goal_outcome["beta"] == "fallback"
        assert report.blocking_fields["alpha"] == ()
        # phantom_qty has no producer rule → it itself is the root blocker.
        assert "phantom_qty|b1" in report.blocking_fields["beta"]


# ----------------------------------------------------------------------
# Per-goal extra_known semantics
# ----------------------------------------------------------------------
class TestExtraKnownPromotion:
    def test_extra_known_promotes_unreachable_goal_to_ready(self) -> None:
        # Without extra_known, the goal is unreachable. With extra_known
        # adding the goal target itself, Stage 3 sees it as already known
        # and marks "ready". Pins the per-goal walk semantic (each goal's
        # walk runs with its own `extra_known` layered onto `exercise.known`).
        target = "phantom_qty|b1"
        ex = _make_exercise(
            known={"m|b1": 1.0},
            goals=[
                GoalSpec(id="alpha", label="phantom", quantity=target),
                GoalSpec(
                    id="beta",
                    label="phantom-given",
                    quantity=target,
                    extra_known={target: 42.0},
                ),
            ],
        )
        report = check_solve_preconditions(ex)
        # alpha: no extra_known → fallback
        assert report.per_goal_outcome["alpha"] == "fallback"
        # beta: extra_known supplies target directly → ready
        assert report.per_goal_outcome["beta"] == "ready"


# ----------------------------------------------------------------------
# Goal already in `exercise.known` — degenerate trivial-reachable case
# ----------------------------------------------------------------------
class TestGoalAlreadyKnown:
    def test_zero_blockers_when_goal_already_in_known(self) -> None:
        # If goal target is directly present in `exercise.known`, no rule
        # firing is needed — Stage 3 should mark "ready" with empty blockers.
        ex = _make_exercise(
            known={"m|b1": 1.0, "phantom_qty|b1": 42.0},
            goals=[GoalSpec(id="alpha", label="phantom", quantity="phantom_qty|b1")],
        )
        report = check_solve_preconditions(ex)
        assert report.per_goal_outcome["alpha"] == "ready"
        assert report.blocking_fields["alpha"] == ()


# ----------------------------------------------------------------------
# Defensive — malformed goal.quantity
# ----------------------------------------------------------------------
class TestDefensiveParse:
    def test_unparseable_goal_quantity_yields_fallback(self) -> None:
        # Bypass Pydantic validation via model_construct to plant a
        # malformed `goal.quantity`. Stage 3 must not crash; it returns
        # "fallback" with a parse-error blocker.
        ex = ParsedExercise.model_construct(
            body_timelines=[
                BodyTimeline.model_construct(
                    body=1,
                    phases=["p0", "p1"],
                    phase_events={},
                    segment_regimes=[
                        SegmentRegime(from_phase="p0", to_phase="p1", tags=["free_flight"])
                    ],
                )
            ],
            known={},
            goals=[GoalSpec.model_construct(id="alpha", label="x", quantity="malformed||name")],
            interactions=[],
            relations=[],
            newton_third_law_pairs=[],
        )
        report = check_solve_preconditions(ex)
        assert report.per_goal_outcome["alpha"] == "fallback"
        # Defensive blocker mentions the raw string for diagnostic purposes.
        blockers = report.blocking_fields["alpha"]
        assert blockers != ()
        assert any("malformed||name" in b for b in blockers)


# ----------------------------------------------------------------------
# Backward chaining — root blockers (not proximate)
# ----------------------------------------------------------------------
class TestRootBlockerBackwardChain:
    def test_blockers_are_root_causes_not_proximate(self) -> None:
        # Synthetic exercise where the goal is unreachable due to a missing
        # ROOT given (not a missing intermediate quantity). The blocker
        # report should surface the root, not whatever proximate prereq
        # of the direct producer rule is missing.
        #
        # Free-fall pattern with NO givens at all → goal `vy|impact_1|b1`
        # is unreachable. Root blockers should be the missing givens
        # (e.g. `g`, `vx|drop_0|b1`, `vy|drop_0|b1`, ...) — render strings
        # of quantities with no producer rule.
        ex = _make_exercise(
            known={"m|b1": 1.0},  # almost nothing known
            goals=[GoalSpec(id="alpha", label="vy", quantity="vy|impact_1|b1")],
        )
        report = check_solve_preconditions(ex)
        assert report.per_goal_outcome["alpha"] == "fallback"
        blockers = report.blocking_fields["alpha"]
        # All blockers are render strings (sanity).
        assert all(isinstance(b, str) for b in blockers)
        # Root-vs-proximate property — the spec'd contract:
        #   1. A concrete leaf-given (no producer rule) is reported.
        #      `vx|drop_0|b1` is the only missing leaf the kinematic
        #      chain demands once free_flight preloads g, ay, etc. and
        #      events.ground_impact derives the rest.
        assert "vx|drop_0|b1" in blockers, (
            f"Expected leaf-given `vx|drop_0|b1` in blockers; got "
            f"{sorted(blockers)!r}. Algorithm regressed to proximate-only "
            "reporting, OR rule library evolved (update the expected leaf)."
        )
        #   2. The goal target itself MUST NOT leak in as its own blocker
        #      — that only happens for pure-cycle graphs (fallback path),
        #      and this exercise has leaves so the fallback shouldn't fire.
        assert "vy|impact_1|b1" not in blockers, (
            f"Goal target leaked into blockers as proximate; got "
            f"{sorted(blockers)!r}. Algorithm regressed: surfacing the "
            "goal as its own blocker means the leaf walk failed."
        )
        #   3. Sanity bound — shouldn't surface 30+ proximate intermediates.
        assert 1 <= len(blockers) <= 6, (
            f"Blocker count {len(blockers)} outside sanity range; got "
            f"{sorted(blockers)!r}. Algorithm regressed to over-reporting."
        )
