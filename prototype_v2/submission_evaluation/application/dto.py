"""Application-facing DTOs for submission evaluation feedback."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class HumanFeedbackLine:
    """Human-facing feedback for one student line."""

    index: int
    status: str
    message: str
    raw_text: str


@dataclass(frozen=True)
class SubmissionEvaluationFeedback:
    """Application-facing evaluation result with readable feedback."""

    match_kind: str
    matched: bool
    summary: str
    line_feedback: tuple[HumanFeedbackLine, ...] = field(default_factory=tuple)
    matched_path_signature: str = ""
    reference_path_signature: str = ""
    first_problematic_step_index: int | None = None
