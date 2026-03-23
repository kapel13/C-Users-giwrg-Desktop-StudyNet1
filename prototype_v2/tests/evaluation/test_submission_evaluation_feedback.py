"""Application-layer tests for human-facing evaluation feedback."""

from __future__ import annotations

from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_acceleration_from_velocity_change,
    simple_velocity_find_vx,
)
from prototype_v2.exercise.fixtures.physics_oblique_at_time import (
    oblique_at_time_find_dy,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    kinematics_1d_const_accel_rules,
    oblique_at_time_rules,
)


def test_evaluate_submission_reports_composed_match_feedback_for_hidden_subpath_line():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "vy = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
        context,
        path_tree,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert (
        feedback.summary
        == "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert feedback.line_feedback[0].message == "Η 1η γραμμή ταιριάζει με σωστό βήμα."
    assert feedback.line_feedback[1].message == "Η 2η γραμμή είναι σωστή και συμπυκνώνει περισσότερα από ένα βήματα."


def test_evaluate_submission_reports_relation_match_feedback_for_algebraic_form():
    path_tree = discover_paths(
        simple_velocity_find_vx,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "at = v - v0",
        context,
        path_tree,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert (
        feedback.summary
        == "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched",)
    assert feedback.line_feedback[0].message == "Η 1η γραμμή είναι σωστή ως αλγεβρικά ισοδύναμη μορφή."


def test_evaluate_submission_reports_when_formula_is_used_for_another_target_after_a_real_solve_trail():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "vx = vx0 + ax*t\n30 = 10 + a*5\na = 4",
        context,
        path_tree,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert (
        feedback.summary
        == "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "supporting", "supporting")
    assert feedback.line_feedback[0].message == (
        "Η 1η γραμμή είναι σωστή και τελικά χρησιμοποιήθηκε για να βρεθεί άλλο ζητούμενο της ίδιας σχέσης."
    )
    assert feedback.line_feedback[1].message == "Η 2η γραμμή αξιοποιήθηκε ως ενδιάμεσο βήμα που στηρίζει την 1η γραμμή."
    assert feedback.line_feedback[2].message == "Η 3η γραμμή αξιοποιήθηκε ως ενδιάμεσο βήμα που στηρίζει την 1η γραμμή."


def test_evaluate_submission_returns_human_facing_divergence_feedback():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "vy = v*sin(theta)\nv = sqrt(vx^2 + vy^2)",
        context,
        path_tree,
    )

    assert feedback.matched is False
    assert feedback.match_kind == "no_match"
    assert (
        feedback.summary
        == "Η λύση αποκλίνει από τα έγκυρα μονοπάτια επίλυσης. Το πρώτο πρόβλημα εμφανίζεται στη 2η γραμμή."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "diverged")
    assert feedback.line_feedback[1].message == "Η 2η γραμμή αναγνωρίστηκε, αλλά αποκλίνει από το αναμενόμενο μονοπάτι εδώ."


def test_evaluate_submission_returns_human_facing_unrecognized_feedback():
    path_tree = discover_paths(
        oblique_at_time_find_dy,
        oblique_at_time_rules(),
    )
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "vy = v*sin(theta)\nfoo = bar",
        context,
        path_tree,
    )

    assert feedback.matched is False
    assert feedback.match_kind == "unrecognized"
    assert (
        feedback.summary
        == "Υπάρχουν γραμμές που δεν αναγνωρίστηκαν, οπότε η αξιολόγηση είναι μερική. Το πρώτο πρόβλημα εμφανίζεται στη 2η γραμμή."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "unrecognized")
    assert feedback.line_feedback[1].message == "Η 2η γραμμή δεν αναγνωρίστηκε ακόμη."
