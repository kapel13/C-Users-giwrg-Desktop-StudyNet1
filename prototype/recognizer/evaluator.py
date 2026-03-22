"""
Small deterministic evaluator on top of alignment results.

Scope:
- converts AlignmentResult / TraceAlignmentBundle into EvaluationSummary
- preserves exact status distinction
- does not re-run alignment logic
- does not generate feedback prose
"""

from __future__ import annotations

import math

from prototype.recognizer.alignment_integration import TraceAlignmentBundle
from prototype.recognizer.alignment_models import (
    ALIGNMENT_EXACT_MATCH,
    ALIGNMENT_EXTRA_STEP,
    ALIGNMENT_MISSING_STEP,
    ALIGNMENT_NO_VALID_ALIGNMENT,
    ALIGNMENT_VALID_ALTERNATIVE,
    ALIGNMENT_WRONG_STEP,
    AlignmentResult,
)
from prototype.recognizer.evaluation_models import EvaluationSummary


def summarize_alignment(alignment: AlignmentResult) -> EvaluationSummary:
    """Map an AlignmentResult into a deterministic evaluation summary."""

    if alignment.status in {ALIGNMENT_EXACT_MATCH, ALIGNMENT_VALID_ALTERNATIVE}:
        is_fully_correct = True
        is_valid_method = True
    elif alignment.status in {ALIGNMENT_MISSING_STEP, ALIGNMENT_EXTRA_STEP}:
        is_fully_correct = False
        is_valid_method = True
    elif alignment.status in {ALIGNMENT_WRONG_STEP, ALIGNMENT_NO_VALID_ALIGNMENT}:
        is_fully_correct = False
        is_valid_method = False
    else:
        raise ValueError(f"Unknown alignment status: {alignment.status!r}")

    return EvaluationSummary(
        status=alignment.status,
        alignment_status=alignment.status,
        is_fully_correct=is_fully_correct,
        is_valid_method=is_valid_method,
        student_variant_ids=alignment.student_variant_ids,
        teacher_variant_ids=alignment.best_teacher_variant_ids,
        matched_prefix_len=alignment.matched_prefix_len,
        expected_variant_id=alignment.expected_variant_id,
        actual_variant_id=alignment.actual_variant_id,
        missing_variant_ids=alignment.missing_variant_ids,
        extra_variant_ids=alignment.extra_variant_ids,
        best_teacher_path_index=alignment.best_teacher_path_index,
        notes=alignment.notes,
    )


def summarize_alignment_bundle(bundle: TraceAlignmentBundle) -> EvaluationSummary:
    """Map a TraceAlignmentBundle into a final evaluation summary.

    Alignment remains the source of truth for method structure, but the final
    summary can further downgrade full correctness when:
    - the student's final numeric goal value is missing or wrong
    - substantive unrecognized math lines are present
    """

    alignment_summary = summarize_alignment(bundle.alignment)
    status = alignment_summary.status
    is_fully_correct = alignment_summary.is_fully_correct
    is_valid_method = alignment_summary.is_valid_method
    teacher_goal_value = _resolve_teacher_goal_value(bundle)
    student_goal_value = _resolve_student_goal_value(
        bundle.student_trace,
        bundle.teacher_path_tree.goal,
    )
    numeric_result_matches_expected = _compare_goal_values(
        student_goal_value,
        teacher_goal_value,
    )
    notes = list(alignment_summary.notes + bundle.student_trace.notes)

    if (
        bundle.student_trace.substantive_unknown_line_nos
        and status in {ALIGNMENT_EXACT_MATCH, ALIGNMENT_VALID_ALTERNATIVE}
    ):
        status = ALIGNMENT_EXTRA_STEP
        is_fully_correct = False
        is_valid_method = True
        notes.append(
            "substantive unrecognized student lines at "
            f"{bundle.student_trace.substantive_unknown_line_nos}"
        )
    elif bundle.student_trace.substantive_unknown_line_nos:
        notes.append(
            "substantive unrecognized student lines at "
            f"{bundle.student_trace.substantive_unknown_line_nos}"
        )

    if alignment_summary.alignment_status in {ALIGNMENT_EXACT_MATCH, ALIGNMENT_VALID_ALTERNATIVE}:
        if teacher_goal_value is not None and student_goal_value is None:
            is_fully_correct = False
            notes.append("no final numeric goal result found")
        elif numeric_result_matches_expected is False:
            is_fully_correct = False
            notes.append(
                f"numeric goal mismatch: student={student_goal_value}, "
                f"teacher={teacher_goal_value}"
            )

    return EvaluationSummary(
        status=status,
        alignment_status=alignment_summary.alignment_status,
        is_fully_correct=is_fully_correct,
        is_valid_method=is_valid_method,
        student_variant_ids=alignment_summary.student_variant_ids,
        teacher_variant_ids=alignment_summary.teacher_variant_ids,
        matched_prefix_len=alignment_summary.matched_prefix_len,
        expected_variant_id=alignment_summary.expected_variant_id,
        actual_variant_id=alignment_summary.actual_variant_id,
        missing_variant_ids=alignment_summary.missing_variant_ids,
        extra_variant_ids=alignment_summary.extra_variant_ids,
        best_teacher_path_index=alignment_summary.best_teacher_path_index,
        student_goal_value=student_goal_value,
        teacher_goal_value=teacher_goal_value,
        numeric_result_matches_expected=numeric_result_matches_expected,
        unknown_line_nos=bundle.student_trace.unknown_line_nos,
        substantive_unknown_line_nos=bundle.student_trace.substantive_unknown_line_nos,
        notes=tuple(notes),
    )


def _resolve_teacher_goal_value(bundle: TraceAlignmentBundle) -> float | None:
    best_teacher_path_index = bundle.alignment.best_teacher_path_index
    if best_teacher_path_index is None:
        return None
    if best_teacher_path_index >= len(bundle.teacher_path_tree.paths):
        return None
    return bundle.teacher_path_tree.paths[best_teacher_path_index].goal_value


def _resolve_student_goal_value(student_trace, goal: str) -> float | None:
    for step in reversed(student_trace.steps):
        if step.produced == goal and step.produced_value is not None:
            return step.produced_value
    return None


def _compare_goal_values(
    student_goal_value: float | None,
    teacher_goal_value: float | None,
) -> bool | None:
    if student_goal_value is None or teacher_goal_value is None:
        return None
    return math.isclose(student_goal_value, teacher_goal_value, rel_tol=1e-9, abs_tol=1e-9)
