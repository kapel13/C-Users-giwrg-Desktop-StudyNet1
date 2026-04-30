"""Stage 3 tests — PreconditionReport + _classify_outcome decision rules.

Per ARCHITECTURE.md §"Stage 3 — Solve-time precondition check".

PR-05 ships:
  - PreconditionReport dataclass (full structure)
  - check_solve_preconditions(parsed_exercise) -> PreconditionReport
    - Given consistency: parse all render strings (real)
    - Out-of-scope interactions: collision warning (real)
    - Per-goal reachability: STUB returns "ready" for every goal
      (full check requires all_rules_for_exercise from PR-12)
  - _classify_outcome(report) -> str (full implementation)

Stage 3 STUB note: the per-goal reachability check is intentionally a
stub in PR-05 because it requires the rule library from PR-12. The
framework, dataclass, and outcome-classifier are all production-ready;
only the reachability-walk is a placeholder.
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    InteractionSpec,
    ParsedExercise,
    PreconditionReport,
    SegmentRegime,
    _classify_outcome,
    check_solve_preconditions,
)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _clean_exercise() -> ParsedExercise:
    return ParsedExercise(
        body_timelines=[
            BodyTimeline(
                body=1,
                phases=["p0", "p1"],
                phase_events={"p1": "ground_impact"},
                segment_regimes=[
                    SegmentRegime(
                        from_phase="p0", to_phase="p1", tags=["free_flight", "constant_acceleration"]
                    )
                ],
            )
        ],
        known={"m|b1": 2.0, "g": 9.81, "vy|p0|b1": 0.0, "y|p0|b1": 30.0},
        goals=[GoalSpec(id="alpha", label="x", quantity="vy|p1|b1")],
    )


def _exercise_with_collision() -> ParsedExercise:
    base = _clean_exercise()
    return base.model_copy(
        update={
            "interactions": [
                InteractionSpec(
                    type="collision",
                    body_phases={1: "p1"},
                    axes=["x"],
                )
            ]
        }
    )


# ----------------------------------------------------------------------
# PreconditionReport structure
# ----------------------------------------------------------------------
class TestPreconditionReportStructure:
    def test_clean_exercise_returns_report_with_all_goals_ready(self) -> None:
        report = check_solve_preconditions(_clean_exercise())
        assert isinstance(report, PreconditionReport)
        assert report.ok is True
        assert report.warning_codes == ()
        assert report.per_goal_outcome == {"alpha": "ready"}
        assert report.blocking_fields == {"alpha": ()}

    def test_collision_interaction_emits_warning(self) -> None:
        report = check_solve_preconditions(_exercise_with_collision())
        assert "collision_out_of_scope_v3" in report.warning_codes
        # Aggregate ok=False because warnings present
        assert report.ok is False

    def test_report_per_goal_outcome_keyed_by_goal_id(self) -> None:
        # Multi-goal exercise → per_goal_outcome has 3 keys
        ex = _clean_exercise().model_copy(
            update={
                "goals": [
                    GoalSpec(id="alpha", label="x", quantity="vy|p1|b1"),
                    GoalSpec(id="beta", label="y", quantity="y|p0|b1"),
                    GoalSpec(id="gamma", label="m", quantity="m|b1"),
                ]
            }
        )
        report = check_solve_preconditions(ex)
        assert set(report.per_goal_outcome.keys()) == {"alpha", "beta", "gamma"}


# ----------------------------------------------------------------------
# _classify_outcome — decision rules
# ----------------------------------------------------------------------
class TestClassifyOutcomeReady:
    def test_all_goals_ready_no_warnings_returns_ready(self) -> None:
        report = PreconditionReport(
            ok=True,
            summary="",
            blocking_fields={"alpha": ()},
            warning_codes=(),
            issues=(),
            per_goal_outcome={"alpha": "ready"},
        )
        assert _classify_outcome(report) == "ready"


class TestClassifyOutcomeNeedsReview:
    def test_all_goals_ready_with_warnings_returns_needs_review(self) -> None:
        report = PreconditionReport(
            ok=False,
            summary="",
            blocking_fields={"alpha": ()},
            warning_codes=("collision_out_of_scope_v3",),
            issues=(),
            per_goal_outcome={"alpha": "ready"},
        )
        assert _classify_outcome(report) == "needs_review"

    def test_empty_rule_set_warning_returns_needs_review(self) -> None:
        report = PreconditionReport(
            ok=False,
            summary="",
            blocking_fields={"alpha": ()},
            warning_codes=("empty_rule_set",),
            issues=(),
            per_goal_outcome={"alpha": "ready"},
        )
        assert _classify_outcome(report) == "needs_review"


class TestClassifyOutcomeFallback:
    def test_one_goal_unreachable_returns_fallback(self) -> None:
        report = PreconditionReport(
            ok=False,
            summary="",
            blocking_fields={"alpha": (), "beta": ("missing_quantity",)},
            warning_codes=(),
            issues=(),
            per_goal_outcome={"alpha": "ready", "beta": "fallback"},
        )
        assert _classify_outcome(report) == "fallback"

    def test_all_goals_unreachable_returns_fallback(self) -> None:
        report = PreconditionReport(
            ok=False,
            summary="",
            blocking_fields={"alpha": ("a",), "beta": ("b",)},
            warning_codes=(),
            issues=(),
            per_goal_outcome={"alpha": "fallback", "beta": "fallback"},
        )
        assert _classify_outcome(report) == "fallback"

    def test_unreachable_goal_dominates_warnings(self) -> None:
        # Per spec: any_goal_unreachable check happens FIRST
        report = PreconditionReport(
            ok=False,
            summary="",
            blocking_fields={"alpha": (), "beta": ("missing",)},
            warning_codes=("collision_out_of_scope_v3",),
            issues=(),
            per_goal_outcome={"alpha": "ready", "beta": "fallback"},
        )
        # Even with warnings present, if a goal is unreachable, we report fallback
        assert _classify_outcome(report) == "fallback"


# ----------------------------------------------------------------------
# Stub reachability — PR-12 will replace this
# ----------------------------------------------------------------------
class TestStubReachability:
    def test_per_goal_outcome_stubs_to_ready(self) -> None:
        # Until PR-12 wires all_rules_for_exercise, every goal is "ready"
        # in the absence of warnings or stray-quantity bugs.
        ex = _clean_exercise().model_copy(
            update={
                "goals": [
                    GoalSpec(id="alpha", label="x", quantity="vy|p1|b1"),
                    GoalSpec(id="beta", label="y", quantity="y|p0|b1"),
                ]
            }
        )
        report = check_solve_preconditions(ex)
        assert all(v == "ready" for v in report.per_goal_outcome.values())
