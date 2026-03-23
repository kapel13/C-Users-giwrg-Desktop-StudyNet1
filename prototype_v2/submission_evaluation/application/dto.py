"""Application-facing DTOs for submission evaluation feedback."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class HumanFeedbackLine:
    """Human-facing feedback for one student line."""

    index: int
    status: str
    outcome_code: str
    message: str
    raw_text: str


@dataclass(frozen=True)
class TraceSupportLine:
    """One supporting line inside an interpreted trace block."""

    index: int
    raw_text: str
    role: str
    outcome_code: str


@dataclass(frozen=True)
class TraceFeedbackBlock:
    """A human-facing interpretation of one formula block."""

    anchor_index: int
    anchor_raw_text: str
    status: str
    kind: str
    outcome_code: str
    family: str
    base_variant_id: str
    base_produces: str
    effective_variant_id: str
    effective_produces: str
    summary: str
    solve_trail_lines: tuple[TraceSupportLine, ...] = field(default_factory=tuple)
    result_line: TraceSupportLine | None = None
    supporting_lines: tuple[TraceSupportLine, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class SubmissionEvaluationFeedback:
    """Application-facing evaluation result with readable feedback."""

    contract_version: str
    match_kind: str
    outcome_code: str
    matched: bool
    summary: str
    line_feedback: tuple[HumanFeedbackLine, ...] = field(default_factory=tuple)
    trace_blocks: tuple[TraceFeedbackBlock, ...] = field(default_factory=tuple)
    matched_path_signature: str = ""
    reference_path_signature: str = ""
    first_problematic_step_index: int | None = None
