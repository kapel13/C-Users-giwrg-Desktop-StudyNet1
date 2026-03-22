"""
Phase 1 deterministic aligner for teacher valid paths vs student linear trace.

Scope:
- exact ordered variant-id comparison only
- choose the best teacher path with explicit deterministic ranking
- no DAG logic
- no fuzzy family matching
- no feedback text generation
"""

from __future__ import annotations

from prototype.recognizer.alignment_models import (
    ALIGNMENT_EXACT_MATCH,
    ALIGNMENT_EXTRA_STEP,
    ALIGNMENT_MISSING_STEP,
    ALIGNMENT_NO_VALID_ALIGNMENT,
    ALIGNMENT_VALID_ALTERNATIVE,
    ALIGNMENT_WRONG_STEP,
    AlignmentCandidate,
    AlignmentResult,
)


def build_alignment_candidate(
    student_variant_ids: tuple[str, ...],
    teacher_variant_ids: tuple[str, ...],
    teacher_path_index: int,
) -> AlignmentCandidate:
    """Compare one student trace against one teacher path."""

    matched_prefix_len = 0
    limit = min(len(student_variant_ids), len(teacher_variant_ids))
    while (
        matched_prefix_len < limit
        and student_variant_ids[matched_prefix_len]
        == teacher_variant_ids[matched_prefix_len]
    ):
        matched_prefix_len += 1

    if matched_prefix_len == len(student_variant_ids) == len(teacher_variant_ids):
        return AlignmentCandidate(
            teacher_path_index=teacher_path_index,
            teacher_variant_ids=teacher_variant_ids,
            matched_prefix_len=matched_prefix_len,
            first_mismatch_index=None,
            expected_variant_id=None,
            actual_variant_id=None,
            missing_variant_ids=(),
            extra_variant_ids=(),
            is_exact=True,
        )

    if matched_prefix_len == len(student_variant_ids) < len(teacher_variant_ids):
        return AlignmentCandidate(
            teacher_path_index=teacher_path_index,
            teacher_variant_ids=teacher_variant_ids,
            matched_prefix_len=matched_prefix_len,
            first_mismatch_index=matched_prefix_len,
            expected_variant_id=teacher_variant_ids[matched_prefix_len],
            actual_variant_id=None,
            missing_variant_ids=teacher_variant_ids[matched_prefix_len:],
            extra_variant_ids=(),
            is_exact=False,
        )

    if matched_prefix_len == len(teacher_variant_ids) < len(student_variant_ids):
        return AlignmentCandidate(
            teacher_path_index=teacher_path_index,
            teacher_variant_ids=teacher_variant_ids,
            matched_prefix_len=matched_prefix_len,
            first_mismatch_index=matched_prefix_len,
            expected_variant_id=None,
            actual_variant_id=student_variant_ids[matched_prefix_len],
            missing_variant_ids=(),
            extra_variant_ids=student_variant_ids[matched_prefix_len:],
            is_exact=False,
        )

    return AlignmentCandidate(
        teacher_path_index=teacher_path_index,
        teacher_variant_ids=teacher_variant_ids,
        matched_prefix_len=matched_prefix_len,
        first_mismatch_index=matched_prefix_len,
        expected_variant_id=teacher_variant_ids[matched_prefix_len],
        actual_variant_id=student_variant_ids[matched_prefix_len],
        missing_variant_ids=teacher_variant_ids[matched_prefix_len:],
        extra_variant_ids=student_variant_ids[matched_prefix_len:],
        is_exact=False,
    )


def _candidate_sort_key(candidate: AlignmentCandidate) -> tuple[int, int, int, int]:
    """Deterministic V1 ranking.

    Order:
    1. exact matches first
    2. larger matched prefix
    3. fewer remainder steps
    4. lower teacher path index
    """

    remainder = len(candidate.missing_variant_ids) + len(candidate.extra_variant_ids)
    return (
        1 if candidate.is_exact else 0,
        candidate.matched_prefix_len,
        -remainder,
        -candidate.teacher_path_index,
    )


def align_student_trace_to_teacher_paths(
    student_variant_ids: tuple[str, ...],
    teacher_paths: tuple[tuple[str, ...], ...],
) -> AlignmentResult:
    """Align a student trace against all valid teacher paths."""

    if not teacher_paths:
        return AlignmentResult(
            status=ALIGNMENT_NO_VALID_ALIGNMENT,
            student_variant_ids=student_variant_ids,
            best_teacher_variant_ids=(),
            matched_prefix_len=0,
            first_mismatch_index=None,
            expected_variant_id=None,
            actual_variant_id=None,
            missing_variant_ids=(),
            extra_variant_ids=(),
            best_teacher_path_index=None,
            notes=("no teacher paths available",),
        )

    candidates = tuple(
        build_alignment_candidate(student_variant_ids, teacher_path, index)
        for index, teacher_path in enumerate(teacher_paths)
    )
    best = max(candidates, key=_candidate_sort_key)
    min_teacher_path_len = min(len(path) for path in teacher_paths)

    if best.is_exact:
        status = (
            ALIGNMENT_EXACT_MATCH
            if len(best.teacher_variant_ids) == min_teacher_path_len
            else ALIGNMENT_VALID_ALTERNATIVE
        )
    elif best.matched_prefix_len == len(student_variant_ids) < len(best.teacher_variant_ids):
        status = ALIGNMENT_MISSING_STEP
    elif best.matched_prefix_len == len(best.teacher_variant_ids) < len(student_variant_ids):
        status = ALIGNMENT_EXTRA_STEP
    else:
        status = ALIGNMENT_WRONG_STEP

    return AlignmentResult(
        status=status,
        student_variant_ids=student_variant_ids,
        best_teacher_variant_ids=best.teacher_variant_ids,
        matched_prefix_len=best.matched_prefix_len,
        first_mismatch_index=best.first_mismatch_index,
        expected_variant_id=best.expected_variant_id,
        actual_variant_id=best.actual_variant_id,
        missing_variant_ids=best.missing_variant_ids,
        extra_variant_ids=best.extra_variant_ids,
        best_teacher_path_index=best.teacher_path_index,
        notes=(),
    )
