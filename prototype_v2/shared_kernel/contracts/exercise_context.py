"""Exercise parsing/evaluation context contract."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExerciseContext:
    """Minimal context passed around parsing/matching flows."""

    scenario_id: str
    body_count: int = 1
    phase_count: int = 0
