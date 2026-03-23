"""End-to-end application flow tests for evaluate_submission."""

from __future__ import annotations

from prototype_v2.exercise.fixtures import get_fixture_exercise
from prototype_v2.path_discovery.application.use_cases.generate_path_tree import (
    generate_path_tree,
)
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)


def test_evaluate_submission_flow_works_end_to_end_from_fixture_to_feedback():
    exercise = get_fixture_exercise("oblique_at_time_find_dy")
    path_tree = generate_path_tree(exercise)
    context = ExerciseContext(
        scenario_id=exercise.scenario_id,
        body_count=exercise.scenario.body_count,
        phase_count=exercise.scenario.phase_count,
    )

    feedback = evaluate_submission(
        "vy = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
        context,
        path_tree,
    )

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert feedback.matched is True
    assert feedback.line_feedback[1].outcome_code == "correct_composed"
    assert "συμπυκνώνει" in feedback.line_feedback[1].message
    assert len(feedback.trace_blocks) == 2
    assert feedback.trace_blocks[1].outcome_code == "correct_composed"
    assert feedback.trace_blocks[1].effective_produces == "dy_p0_p1_b1"
