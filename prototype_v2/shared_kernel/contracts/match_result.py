"""Shared result contract for submission-to-path matching."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class StepMatchFeedback:
    """Alignment metadata for one parsed student line."""

    index: int
    raw_text: str
    recognized: bool
    status: str
    recognition_mode: str = ""
    recognition_issue_code: str = ""
    interpreted_text: str = ""
    surface_id: str = ""
    variant_id: str = ""
    family: str = ""
    produces: str = ""
    canonical_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    match_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    effective_variant_id: str = ""
    effective_produces: str = ""
    effective_canonical_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    effective_match_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    teacher_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    teacher_span_start: int | None = None
    teacher_span_end: int | None = None
    linked_to_step_index: int | None = None


@dataclass(frozen=True)
class MatchResult:
    """Minimal result for the first submission matcher slice."""

    match_kind: str
    matched: bool
    expanded_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    matched_path_signature: str = ""
    reference_path_signature: str = ""
    matched_canonical_prefix_length: int = 0
    first_problematic_step_index: int | None = None
    unrecognized_step_indexes: tuple[int, ...] = field(default_factory=tuple)
    step_feedback: tuple[StepMatchFeedback, ...] = field(default_factory=tuple)
