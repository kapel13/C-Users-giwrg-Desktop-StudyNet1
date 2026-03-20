"""
Minimal models for Phase 1 teacher-path vs student-trace alignment.

This layer is intentionally narrow:
- exact ordered variant-id path comparison only
- no DAG logic
- no checkpoint/state semantics
- no feedback text generation
"""

from __future__ import annotations

from dataclasses import dataclass


ALIGNMENT_EXACT_MATCH = "exact_match"
ALIGNMENT_VALID_ALTERNATIVE = "valid_alternative"
ALIGNMENT_MISSING_STEP = "missing_step"
ALIGNMENT_EXTRA_STEP = "extra_step"
ALIGNMENT_WRONG_STEP = "wrong_step"
ALIGNMENT_NO_VALID_ALIGNMENT = "no_valid_alignment"


@dataclass(frozen=True)
class AlignmentCandidate:
    teacher_path_index: int
    teacher_variant_ids: tuple[str, ...]

    matched_prefix_len: int
    first_mismatch_index: int | None

    expected_variant_id: str | None
    actual_variant_id: str | None

    missing_variant_ids: tuple[str, ...]
    extra_variant_ids: tuple[str, ...]

    is_exact: bool = False


@dataclass(frozen=True)
class AlignmentResult:
    status: str

    student_variant_ids: tuple[str, ...]
    best_teacher_variant_ids: tuple[str, ...]

    matched_prefix_len: int
    first_mismatch_index: int | None

    expected_variant_id: str | None
    actual_variant_id: str | None

    missing_variant_ids: tuple[str, ...]
    extra_variant_ids: tuple[str, ...]

    best_teacher_path_index: int | None = None
    notes: tuple[str, ...] = ()
