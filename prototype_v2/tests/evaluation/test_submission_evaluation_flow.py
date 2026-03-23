"""End-to-end application flow tests for evaluate_submission.

Contract note for maintainers
-----------------------------
These tests intentionally lock the current application-facing evaluation
contract, not just parser success.

In particular, the current `prefix` behavior is intentional and should remain
stable unless the contract version changes:
- `horizontal_launch` relation forms such as `vy0 = 0` + `gt = v0 - v`
  are currently accepted as `matched=True`, `match_kind="prefix"`,
  `outcome_code="correct_incomplete"`. They do not yet prove the
  ground-impact `y` checkpoint plus `y_link -> dt` teacher steps.
- `oblique_lower_landing` relation forms such as
  `vy0 = v*sin(theta)` + `gt = vy0 - vy` are also intentionally treated as
  valid partial progress with the same `prefix` contract shape for the same
  reason: they stop before the lower-landing `y` ground/link steps that
  actually produce `dt`.

These tests also distinguish the stable contract fields from incidental wording:
- stable: `contract_version`, `matched`, `match_kind`, `outcome_code`,
  line-level statuses/outcome codes, and trace-block kind/outcome semantics
- less stable: exact Greek wording of summaries/messages unless a specific test
  is explicitly checking that wording
"""

from __future__ import annotations

from prototype_v2.exercise.fixtures import get_fixture_exercise
from prototype_v2.path_discovery.application.use_cases.generate_path_tree import (
    generate_path_tree,
)
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)


def _evaluate_fixture_submission(exercise_id: str, submission_text: str):
    exercise = get_fixture_exercise(exercise_id)
    path_tree = generate_path_tree(exercise)
    context = ExerciseContext(
        scenario_id=exercise.scenario_id,
        body_count=exercise.scenario.body_count,
        phase_count=exercise.scenario.phase_count,
    )
    return evaluate_submission(submission_text, context, path_tree)


def test_evaluate_submission_flow_accepts_oblique_at_time_symbolic_component_and_composed_displacement():
    feedback = _evaluate_fixture_submission(
        "oblique_at_time_find_dy",
        "vy0 = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_direct",
        "correct_composed",
    )
    assert tuple(block.kind for block in feedback.trace_blocks) == ("direct", "composed")
    assert feedback.trace_blocks[0].family == "projectile.decomposition_vertical_launch"
    assert feedback.trace_blocks[1].family == "projectile.displacement_update_y"
    assert feedback.trace_blocks[1].effective_produces == "dy_p0_p1_b1"


def test_evaluate_submission_flow_accepts_vertical_throw_top_relation_form_exactly():
    feedback = _evaluate_fixture_submission(
        "vertical_throw_to_top_find_dt",
        "vy = 0\ngt = vy0 - vy",
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_direct",
        "correct_equivalent",
    )
    assert tuple(block.kind for block in feedback.trace_blocks) == ("direct", "relation")
    assert feedback.trace_blocks[0].effective_produces == "vy_p1_b1"
    assert feedback.trace_blocks[1].effective_produces == "dt_p0_p1_b1"
    assert feedback.trace_blocks[1].summary


def test_evaluate_submission_flow_keeps_horizontal_launch_symbolic_relation_as_supported_prefix():
    feedback = _evaluate_fixture_submission(
        "horizontal_launch_find_dt",
        "vy0 = 0\ngt = v0 - v",
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "prefix"
    assert feedback.outcome_code == "correct_incomplete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_direct",
        "correct_equivalent",
    )
    assert tuple(block.kind for block in feedback.trace_blocks) == ("direct", "relation")
    assert feedback.trace_blocks[0].family == "projectile.constraint_horizontal_launch"
    assert feedback.trace_blocks[1].family == "projectile.velocity_update_y"
    assert feedback.trace_blocks[1].effective_produces == "ay_p0_p1_b1"


def test_evaluate_submission_flow_accepts_kinematics_scalar_alias_for_velocity_goal():
    feedback = _evaluate_fixture_submission(
        "simple_velocity_find_vx",
        "v = v0 + a*t",
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched",)
    assert tuple(item.outcome_code for item in feedback.line_feedback) == ("correct_direct",)
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].kind == "direct"
    assert feedback.trace_blocks[0].family == "kinematics.velocity_x"
    assert feedback.trace_blocks[0].effective_produces == "vx_p1_b1"


def test_evaluate_submission_flow_tracks_kinematics_solve_trail_and_numeric_result_lines():
    feedback = _evaluate_fixture_submission(
        "find_acceleration_from_velocity_change",
        "vx = vx0 + ax*t\n30 = 10 + a*5\na = 4",
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert tuple(item.status for item in feedback.line_feedback) == (
        "matched",
        "supporting",
        "supporting",
    )
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_retargeted",
        "supporting_solve_trail",
        "supporting_result_numeric",
    )
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].kind == "target_shift"
    assert feedback.trace_blocks[0].outcome_code == "correct_retargeted"
    assert feedback.trace_blocks[0].effective_produces == "ax_p0_p1_b1"
    assert tuple(
        (line.index, line.role, line.outcome_code)
        for line in feedback.trace_blocks[0].supporting_lines
    ) == (
        (2, "solve_trail", "supporting_solve_trail"),
        (3, "result_numeric", "supporting_result_numeric"),
    )
    assert feedback.trace_blocks[0].result_line is not None
    assert feedback.trace_blocks[0].result_line.index == 3
    assert feedback.trace_blocks[0].result_line.role == "result_numeric"


def test_evaluate_submission_flow_keeps_oblique_lower_landing_relation_form_as_supported_prefix():
    feedback = _evaluate_fixture_submission(
        "oblique_lower_landing_find_dt",
        "vy0 = v*sin(theta)\ngt = vy0 - vy",
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "prefix"
    assert feedback.outcome_code == "correct_incomplete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_direct",
        "correct_equivalent",
    )
    assert tuple(block.kind for block in feedback.trace_blocks) == ("direct", "relation")
    assert feedback.trace_blocks[0].effective_produces == "vy_p0_b1"
    assert feedback.trace_blocks[1].effective_produces == "ay_p0_p1_b1"
    assert feedback.trace_blocks[1].summary
