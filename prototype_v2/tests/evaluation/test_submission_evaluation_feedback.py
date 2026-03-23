"""Application-layer tests for first human-facing evaluation feedback."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_projectile import (
    projectile_find_dy_from_launch_and_time,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    projectile_same_level_rules,
)


def test_evaluate_submission_returns_human_facing_exact_feedback():
    path_tree = discover_paths(
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    feedback = evaluate_submission(
        "vy = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
        context,
        path_tree,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.summary == "Η λύση ταιριάζει πλήρως με ένα έγκυρο μονοπάτι."
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert feedback.line_feedback[0].message == "Η 1η γραμμή ταιριάζει με σωστό βήμα."
    assert feedback.line_feedback[1].message == "Η 2η γραμμή ταιριάζει με σωστό βήμα."


def test_evaluate_submission_returns_human_facing_divergence_feedback():
    path_tree = discover_paths(
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    feedback = evaluate_submission(
        "vy = v*sin(theta)\nfny = m*ay",
        context,
        path_tree,
    )

    assert feedback.matched is False
    assert feedback.match_kind == "no_match"
    assert feedback.summary == "Η λύση αποκλίνει από τα έγκυρα μονοπάτια επίλυσης."
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "diverged")
    assert feedback.line_feedback[1].message == "Η 2η γραμμή αποκλίνει από το αναμενόμενο μονοπάτι εδώ."


def test_evaluate_submission_returns_human_facing_unrecognized_feedback():
    path_tree = discover_paths(
        projectile_find_dy_from_launch_and_time,
        projectile_same_level_rules(),
    )
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    feedback = evaluate_submission(
        "vy = v*sin(theta)\nfoo = bar",
        context,
        path_tree,
    )

    assert feedback.matched is False
    assert feedback.match_kind == "unrecognized"
    assert feedback.summary == "Υπάρχουν γραμμές που δεν αναγνωρίστηκαν, οπότε η αξιολόγηση είναι μερική."
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "unrecognized")
    assert feedback.line_feedback[1].message == "Η 2η γραμμή δεν αναγνωρίστηκε ακόμη."
