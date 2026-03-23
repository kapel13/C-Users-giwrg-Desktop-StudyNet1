"""Application-facing DTOs for teacher path generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from prototype_v2.path_discovery.domain.path_tree import PathTree


class TeacherPathGenerationOutcomeCode(str, Enum):
    """Stable application outcome code for teacher path generation."""

    READY = "ready"
    WEAK = "weak"
    FALLBACK = "fallback"
    GUARDED = "guarded"


class TeacherPathPreparationStatus(str, Enum):
    """Stable input-preparation status for downstream teacher path generation."""

    READY = "ready"
    WEAK = "weak"
    FALLBACK = "fallback"
    GUARDED = "guarded"


@dataclass(frozen=True)
class TeacherPathGenerationIssue:
    """One typed issue emitted by teacher path generation."""

    code: str
    message: str
    severity: str


@dataclass(frozen=True)
class TeacherPathPreview:
    """Small application-safe preview for one generated teacher path."""

    index: int
    step_count: int
    summary: str = ""


@dataclass(frozen=True)
class TeacherPathGenerationResult:
    """Stable application-facing result for teacher path generation."""

    contract_version: str
    outcome_code: TeacherPathGenerationOutcomeCode
    path_preparation_status: TeacherPathPreparationStatus
    summary: str
    path_count: int
    has_paths: bool
    was_capped: bool
    max_paths: int | None
    issues: tuple[TeacherPathGenerationIssue, ...] = field(default_factory=tuple)
    path_previews: tuple[TeacherPathPreview, ...] = field(default_factory=tuple)
    path_tree: PathTree | None = None

    @property
    def is_usable(self) -> bool:
        return self.outcome_code in {
            TeacherPathGenerationOutcomeCode.READY,
            TeacherPathGenerationOutcomeCode.WEAK,
        }

    @property
    def requires_review(self) -> bool:
        return self.outcome_code in {
            TeacherPathGenerationOutcomeCode.WEAK,
            TeacherPathGenerationOutcomeCode.FALLBACK,
            TeacherPathGenerationOutcomeCode.GUARDED,
        }
