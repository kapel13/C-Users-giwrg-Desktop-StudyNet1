"""Application-facing DTOs for submission evaluation feedback.

Developer contract note
-----------------------
`SubmissionEvaluationFeedback` is the stable application-facing contract for the
current prototype_v2 evaluation flow.

Primary stable fields for downstream consumers:
- `contract_version`: versioned contract marker. Current value is
  `submission_evaluation.v1`.
- `matched`: coarse boolean telling whether the submission matched a valid
  teacher path (`True` for both `exact` and accepted `prefix` cases).
- `match_kind`: stable coarse matching category. Current categories are
  `exact`, `prefix`, `no_match`, and `unrecognized`.
- `outcome_code`: stable application-facing outcome derived from `match_kind`.
  Consumers should prefer this over inferring meaning from raw internals.
- `line_feedback`: stable per-line interpretation with:
  - `status`: current stable line states are `matched`, `supporting`,
    `diverged`, `after_divergence`, and `unrecognized`.
  - `outcome_code`: current stable line/application categories include
    `correct_direct`, `correct_equivalent`, `correct_composed`,
    `correct_retargeted`, `correct_direct_with_trail`,
    `supporting_solve_trail`, `supporting_result_expression`,
    `supporting_result_numeric`, `recognized_incomplete`,
    `recognized_diverged`, `skipped_after_divergence`, and `unrecognized`.
- `trace_blocks`: stable block-level interpretation for formula blocks.
  Stable fields there are `status`, `kind`, `outcome_code`,
  `solve_trail_lines`, `result_line`, and `supporting_lines`.

Fields that are useful for diagnostics/tests but are more implementation-led:
- `family`
- `recognition_mode`
- `recognition_issue_code`
- `interpreted_text`
- `base_variant_id`
- `base_produces`
- `effective_variant_id`
- `effective_produces`
- `matched_path_signature`
- `reference_path_signature`
- `first_problematic_step_index`

These diagnostic fields may evolve more easily than the primary contract codes.
Human-facing `summary` / `message` strings are intended for display; integrations
should key off the stable codes and statuses rather than exact wording.
"""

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
    recognition_mode: str = ""
    recognition_issue_code: str = ""
    interpreted_text: str = ""


@dataclass(frozen=True)
class TraceSupportLine:
    """One supporting line inside an interpreted trace block."""

    index: int
    raw_text: str
    role: str
    outcome_code: str


@dataclass(frozen=True)
class TraceFeedbackBlock:
    """A human-facing interpretation of one formula block.

    Stable block semantics:
    - `kind` expresses the block shape: direct, relation, composed,
      target_shift, diverged, or after_divergence.
    - `solve_trail_lines`, `result_line`, and `supporting_lines` are the stable
      block structure that explains how a recognized relation was used.

    `family` / `variant_id` / `produces`-style fields remain available for
    diagnostics, but they are more implementation-specific than the block kind
    and outcome codes.
    """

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
    """Application-facing evaluation result with readable feedback.

    Important contract rule:
    accepted prefix behavior is intentional in v1. When the current system
    recognizes a valid partial derivation, `matched` stays `True` while
    `match_kind` becomes `prefix` and `outcome_code` becomes
    `correct_incomplete`.
    """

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
