"""
Small deterministic evaluator on top of alignment results.

Scope:
- converts AlignmentResult / TraceAlignmentBundle into EvaluationSummary
- preserves exact status distinction
- does not re-run alignment logic
- does not generate feedback prose
"""

from __future__ import annotations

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
    """Map a TraceAlignmentBundle into a summary without re-running alignment."""

    alignment_summary = summarize_alignment(bundle.alignment)
    bundle_notes = alignment_summary.notes + bundle.student_trace.notes
    return EvaluationSummary(
        status=alignment_summary.status,
        is_fully_correct=alignment_summary.is_fully_correct,
        is_valid_method=alignment_summary.is_valid_method,
        student_variant_ids=alignment_summary.student_variant_ids,
        teacher_variant_ids=alignment_summary.teacher_variant_ids,
        matched_prefix_len=alignment_summary.matched_prefix_len,
        expected_variant_id=alignment_summary.expected_variant_id,
        actual_variant_id=alignment_summary.actual_variant_id,
        missing_variant_ids=alignment_summary.missing_variant_ids,
        extra_variant_ids=alignment_summary.extra_variant_ids,
        best_teacher_path_index=alignment_summary.best_teacher_path_index,
        notes=bundle_notes,
    )
