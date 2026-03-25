"""Application-facing DTOs for teacher statement ingestion."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.path_discovery.application.dto import TeacherPathGenerationResult
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext


@dataclass(frozen=True)
class IngestionIssue:
    """One stable warning/error emitted by teacher statement ingestion."""

    code: str
    severity: str
    field: str
    message: str


@dataclass(frozen=True)
class StatementSymbolHint:
    """One extracted or normalized teacher-side symbol hint."""

    raw_symbol: str
    normalized_symbol: str
    role: str
    recognized: bool
    numeric_value: float | None = None
    unit: str = ""


@dataclass(frozen=True)
class StatementScenarioHint:
    """Stable scenario hint after application-level normalization."""

    raw_scenario_id: str
    resolved_scenario_id: str = ""
    body_count: int = 1
    phase_count: int = 0
    used_registered_shape: bool = False
    regime_segments_used: bool = False


@dataclass(frozen=True)
class StatementExtractionSnapshot:
    """Wrapped extraction snapshot exposed for diagnostics/debugging."""

    scenario: StatementScenarioHint
    givens: tuple[StatementSymbolHint, ...] = field(default_factory=tuple)
    goal: StatementSymbolHint | None = None
    # Νέα πεδία (Cycle 3)
    phase_events: tuple = field(default_factory=tuple)
    regime_segments: tuple = field(default_factory=tuple)
    regime_derived_families: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ExerciseCandidate:
    """Application-facing exercise candidate, not final internal exercise truth."""

    scenario: StatementScenarioHint
    givens: tuple[StatementSymbolHint, ...] = field(default_factory=tuple)
    goal: StatementSymbolHint | None = None
    missing_fields: tuple[str, ...] = field(default_factory=tuple)
    unresolved_fields: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class PathPreparation:
    """Downstream path-preparation metadata for the extracted candidate."""

    outcome_code: str
    summary: str
    prepared_context: ExerciseContext | None = None
    prepared_exercise: ExerciseDefinition | None = None
    blocking_fields: tuple[str, ...] = field(default_factory=tuple)
    warning_codes: tuple[str, ...] = field(default_factory=tuple)
    scoped_path_used: bool = False

    @property
    def has_prepared_exercise(self) -> bool:
        return self.prepared_exercise is not None


@dataclass(frozen=True)
class TeacherStatementIngestionResult:
    """Stable application-facing result for teacher statement ingestion."""

    contract_version: str
    outcome_code: str
    summary: str
    statement_text: str
    extraction_snapshot: StatementExtractionSnapshot
    exercise_candidate: ExerciseCandidate
    path_preparation: PathPreparation
    raw_extraction_payload: str = ""
    issues: tuple[IngestionIssue, ...] = field(default_factory=tuple)

    @property
    def is_usable(self) -> bool:
        return self.outcome_code in {"usable", "weak"}

    @property
    def requires_review(self) -> bool:
        return self.outcome_code in {"weak", "fallback", "guarded"}

    @property
    def path_generation_ready(self) -> bool:
        return self.path_preparation.outcome_code in {"ready", "weak"}


@dataclass(frozen=True)
class TeacherStatementPathFlowResult:
    """Stable application-facing result for teacher statement -> teacher paths flow."""

    contract_version: str
    outcome_code: str
    summary: str
    path_generation_executed: bool
    ingestion: TeacherStatementIngestionResult
    teacher_paths: TeacherPathGenerationResult

    @property
    def is_usable(self) -> bool:
        return self.outcome_code in {"ready", "weak"}

    @property
    def requires_review(self) -> bool:
        return self.outcome_code in {"weak", "fallback", "guarded"}

    @property
    def has_prepared_exercise(self) -> bool:
        return self.ingestion.path_preparation.has_prepared_exercise
