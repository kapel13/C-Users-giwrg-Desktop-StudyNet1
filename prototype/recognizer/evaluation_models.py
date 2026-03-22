"""
Deterministic evaluation-summary models for later UI consumption.

This layer is intentionally small:
- it sits on top of alignment results
- it does not perform alignment itself
- it does not generate prose feedback
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvaluationSummary:
    status: str
    alignment_status: str
    is_fully_correct: bool
    is_valid_method: bool

    student_variant_ids: tuple[str, ...]
    teacher_variant_ids: tuple[str, ...]

    matched_prefix_len: int
    expected_variant_id: str | None
    actual_variant_id: str | None

    missing_variant_ids: tuple[str, ...]
    extra_variant_ids: tuple[str, ...]

    best_teacher_path_index: int | None
    student_goal_value: float | None = None
    teacher_goal_value: float | None = None
    numeric_result_matches_expected: bool | None = None
    unknown_line_nos: tuple[int, ...] = ()
    substantive_unknown_line_nos: tuple[int, ...] = ()
    notes: tuple[str, ...] = ()
