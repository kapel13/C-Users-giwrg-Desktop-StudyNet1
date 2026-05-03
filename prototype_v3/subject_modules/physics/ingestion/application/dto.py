"""physics/ingestion/application/dto.py — application-layer DTOs (PR-19).

Per ARCHITECTURE.md §"Application layer — ingestion orchestrators" +
§"Multi-goal exercises — Cross-references" + pr-details PR-19 + PR-20.

DTOs ship in PR-19 (not PR-20 as pr-details PR-20 §3 originally stated)
because PR-19's return type is `TeacherStatementIngestionResult` —
shipping the use case without its own return type is structurally
impossible. PR-20 will add `TeacherStatementPathFlowResult` on top of
the DTOs defined here. See plan-deviations PR-19.

All DTOs are `@dataclass(frozen=True)`. Greek text round-trips cleanly
(no encoding wrappers — pure str).

Imports per the original docstring spec (lines 122-128 of the prior
docstring stub):
  IngestionIssue                       ← physics.domain.parsed_exercise (re-exported)
  ParsedExercise, GoalSpec             ← physics.domain.parsed_exercise
  PhysicsEvent, SegmentRegime          ← physics.domain (events, parsed_exercise)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    IngestionIssue,
    ParsedExercise,
    SegmentRegime,
)


@dataclass(frozen=True)
class StatementSymbolHint:
    """One extracted/normalized symbol hint for diagnostics + correction-
    example lookup. Used by prompt_builder and CLI.

    role: "given" | "goal_target" | "extra_known"
    """

    raw_symbol: str
    normalized_symbol: str
    role: str
    recognized: bool = True
    numeric_value: float | None = None
    unit: str = ""


@dataclass(frozen=True)
class StatementScenarioHint:
    """Bare metadata about the recognized exercise shape. Slimmed from
    v2 (no scenario registry in v3 — every exercise is parsed from
    scratch)."""

    raw_scenario_id: str = ""
    body_count: int = 1
    phase_count: int = 0


@dataclass(frozen=True)
class StatementGoalHint:
    """Per-goal projection of `ParsedExercise.goals[i] = GoalSpec` for
    the snapshot. ADDED in v3 for multi-goal support.

    extra_known_hints is empty tuple for the typical case where the goal
    does not override shared known.
    """

    id: str
    label: str
    quantity_hint: str
    extra_known_hints: tuple[StatementSymbolHint, ...] = ()


@dataclass(frozen=True)
class StatementExtractionSnapshot:
    """Wrapped extraction snapshot exposed for diagnostics/debugging.

    `goals` is a tuple of `StatementGoalHint`; single-question exercises
    produce a one-element tuple.

    `phase_events` and `regime_segments` reflect body 0 only (snapshot
    is a thin debug projection; consumers needing full multi-body data
    iterate `parsed_exercise.body_timelines` directly via
    `path_preparation.parsed_exercise`).
    """

    scenario: StatementScenarioHint = field(default_factory=StatementScenarioHint)
    givens: tuple[StatementSymbolHint, ...] = ()
    goals: tuple[StatementGoalHint, ...] = ()
    phase_events: tuple[tuple[str, str], ...] = ()  # (phase_id, event_name) pairs
    regime_segments: tuple[SegmentRegime, ...] = ()
    cot_reasoning: str = ""


@dataclass(frozen=True)
class PathPreparation:
    """Downstream path-preparation metadata.

    `outcome_code`: "ready" | "needs_review" | "weak" | "fallback" | "guarded"
    (per ARCHITECTURE.md Stage 3 outcome list).

    `blocking_fields` is keyed by goal_id under the multi-goal model
    (per `PreconditionReport.blocking_fields`). Single-goal fixtures
    still produce a one-key dict.
    """

    outcome_code: str
    summary: str
    parsed_exercise: ParsedExercise | None = None
    blocking_fields: dict[str, tuple[str, ...]] = field(default_factory=dict)
    warning_codes: tuple[str, ...] = ()

    @property
    def has_parsed_exercise(self) -> bool:
        return self.parsed_exercise is not None


@dataclass(frozen=True)
class TeacherStatementIngestionResult:
    """Stable application contract for ingestion. v3 contract version
    is "teacher_statement_ingestion.v2" (the goal singular → goals
    plural reshape is wire-breaking).
    """

    contract_version: str
    outcome_code: str
    summary: str
    statement_text: str
    extraction_snapshot: StatementExtractionSnapshot
    path_preparation: PathPreparation
    raw_extraction_payload: str = ""
    issues: tuple[IngestionIssue, ...] = ()

    @property
    def is_usable(self) -> bool:
        return self.outcome_code in ("ready", "needs_review")

    @property
    def requires_review(self) -> bool:
        return self.outcome_code in ("needs_review", "fallback", "guarded")

    @property
    def path_generation_ready(self) -> bool:
        return self.path_preparation.has_parsed_exercise and self.outcome_code != "guarded"


__all__ = [
    "IngestionIssue",
    "PathPreparation",
    "StatementExtractionSnapshot",
    "StatementGoalHint",
    "StatementScenarioHint",
    "StatementSymbolHint",
    "TeacherStatementIngestionResult",
]
