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

    assert feedback.contract_version == "submission_evaluation.v1"
    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert (
        feedback.summary
        == "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "matched")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == ("correct_direct", "correct_composed")
    assert feedback.line_feedback[0].message == "Η 1η γραμμή ταιριάζει με σωστό βήμα."
    assert feedback.line_feedback[1].message == "Η 2η γραμμή είναι σωστή και συμπυκνώνει περισσότερα από ένα βήματα."
    assert len(feedback.trace_blocks) == 2
    assert feedback.trace_blocks[1].kind == "composed"
    assert feedback.trace_blocks[1].outcome_code == "correct_composed"
    assert feedback.trace_blocks[1].anchor_index == 2
    assert feedback.trace_blocks[1].effective_produces == "dy_p0_p1_b1"
    assert "συμπυκνώνει" in feedback.trace_blocks[1].summary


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
    assert feedback.outcome_code == "correct_complete"
    assert (
        feedback.summary
        == "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched",)
    assert tuple(item.outcome_code for item in feedback.line_feedback) == ("correct_equivalent",)
    assert feedback.line_feedback[0].message == "Η 1η γραμμή είναι σωστή ως αλγεβρικά ισοδύναμη μορφή."
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].kind == "relation"
    assert feedback.trace_blocks[0].outcome_code == "correct_equivalent"
    assert feedback.trace_blocks[0].effective_variant_id == "kin_vel_x_solve_vx_p1"
    assert feedback.trace_blocks[0].effective_produces == "vx_p1_b1"
    assert "οριζόντιας κινηματικής ταχύτητας" in feedback.trace_blocks[0].summary
    assert "kinematics.velocity_x" not in feedback.trace_blocks[0].summary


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
    assert feedback.outcome_code == "correct_complete"
    assert (
        feedback.summary
        == "Η λύση ταιριάζει πλήρως με έγκυρο μονοπάτι. Αναγνωρίστηκαν σωστά και ισοδύναμες, συμπτυγμένες ή block-level ερμηνευμένες γραφές."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "supporting", "supporting")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_retargeted",
        "supporting_solve_trail",
        "supporting_result_numeric",
    )
    assert feedback.line_feedback[0].message == (
        "Η 1η γραμμή είναι σωστή και τελικά χρησιμοποιήθηκε για να βρεθεί άλλο ζητούμενο της ίδιας σχέσης."
    )
    assert feedback.line_feedback[1].message == "Η 2η γραμμή αξιοποιήθηκε ως ενδιάμεσο βήμα που στηρίζει την 1η γραμμή."
    assert feedback.line_feedback[2].message == "Η 3η γραμμή αξιοποιήθηκε ως ενδιάμεσο βήμα που στηρίζει την 1η γραμμή."
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].kind == "target_shift"
    assert feedback.trace_blocks[0].outcome_code == "correct_retargeted"
    assert feedback.trace_blocks[0].base_variant_id == "kin_vel_x_solve_vx_p1"
    assert feedback.trace_blocks[0].effective_variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert feedback.trace_blocks[0].effective_produces == "ax_p0_p1_b1"
    assert tuple(line.role for line in feedback.trace_blocks[0].solve_trail_lines) == ("solve_trail",)
    assert feedback.trace_blocks[0].result_line is not None
    assert feedback.trace_blocks[0].result_line.index == 3
    assert feedback.trace_blocks[0].result_line.role == "result_numeric"
    assert feedback.trace_blocks[0].result_line.outcome_code == "supporting_result_numeric"
    assert tuple(line.index for line in feedback.trace_blocks[0].supporting_lines) == (2, 3)
    assert "τελική αριθμητική γραμμή" in feedback.trace_blocks[0].summary


def test_evaluate_submission_reports_recognized_same_family_solve_line_as_supporting_trail():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "vx = vx0 + ax*t\na = (v-v0)/t",
        context,
        path_tree,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "supporting")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_retargeted",
        "supporting_result_expression",
    )
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].kind == "target_shift"
    assert feedback.trace_blocks[0].outcome_code == "correct_retargeted"
    assert feedback.trace_blocks[0].effective_variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert tuple(line.index for line in feedback.trace_blocks[0].solve_trail_lines) == ()
    assert feedback.trace_blocks[0].result_line is not None
    assert feedback.trace_blocks[0].result_line.index == 2
    assert feedback.trace_blocks[0].result_line.role == "result_expression"
    assert feedback.trace_blocks[0].result_line.outcome_code == "supporting_result_expression"
    assert tuple(line.index for line in feedback.trace_blocks[0].supporting_lines) == (2,)
    assert "τελική λυμένη μορφή" in feedback.trace_blocks[0].summary


def test_evaluate_submission_keeps_solved_target_when_later_same_family_relation_is_only_support():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "a = (v-v0)/t\nvx = vx0 + ax*t",
        context,
        path_tree,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "supporting")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "correct_direct_with_trail",
        "supporting_solve_trail",
    )
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].effective_variant_id == "kin_vel_x_solve_ax_p0_p1"
    assert feedback.trace_blocks[0].effective_produces == "ax_p0_p1_b1"
    assert tuple(line.index for line in feedback.trace_blocks[0].supporting_lines) == (2,)


def test_evaluate_submission_reports_incomplete_block_without_duplicate_after_divergence_block():
    path_tree = discover_paths(
        find_acceleration_from_velocity_change,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    feedback = evaluate_submission(
        "vx = vx0 + ax*t\n30 = 10 + a*5",
        context,
        path_tree,
    )

    assert feedback.matched is False
    assert feedback.match_kind == "no_match"
    assert feedback.outcome_code == "contains_divergence"
    assert tuple(item.status for item in feedback.line_feedback) == ("diverged", "after_divergence")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == (
        "recognized_incomplete",
        "supporting_solve_trail",
    )
    assert len(feedback.trace_blocks) == 1
    assert feedback.trace_blocks[0].status == "diverged"
    assert feedback.trace_blocks[0].outcome_code == "recognized_incomplete"
    assert tuple(line.index for line in feedback.trace_blocks[0].supporting_lines) == (2,)
    assert "ενδιάμεσα βήματα επίλυσης" in feedback.trace_blocks[0].summary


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
    assert feedback.outcome_code == "contains_divergence"
    assert (
        feedback.summary
        == "Η λύση αποκλίνει από τα έγκυρα μονοπάτια επίλυσης. Το πρώτο πρόβλημα εμφανίζεται στη 2η γραμμή."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "diverged")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == ("correct_direct", "recognized_diverged")
    assert feedback.line_feedback[1].message == "Η 2η γραμμή αναγνωρίστηκε, αλλά αποκλίνει από το αναμενόμενο μονοπάτι εδώ."
    assert len(feedback.trace_blocks) == 2
    assert feedback.trace_blocks[1].kind == "diverged"
    assert feedback.trace_blocks[1].status == "diverged"
    assert feedback.trace_blocks[1].outcome_code == "recognized_diverged"
    assert "δεν ταίριαξε" in feedback.trace_blocks[1].summary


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
    assert feedback.outcome_code == "contains_unrecognized"
    assert (
        feedback.summary
        == "Υπάρχουν γραμμές που δεν αναγνωρίστηκαν, οπότε η αξιολόγηση είναι μερική. Το πρώτο πρόβλημα εμφανίζεται στη 2η γραμμή."
    )
    assert tuple(item.status for item in feedback.line_feedback) == ("matched", "unrecognized")
    assert tuple(item.outcome_code for item in feedback.line_feedback) == ("correct_direct", "unrecognized")
    assert feedback.line_feedback[1].message == "Η 2η γραμμή δεν αναγνωρίστηκε ακόμη."
