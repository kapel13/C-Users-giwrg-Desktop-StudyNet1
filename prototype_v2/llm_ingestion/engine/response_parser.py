"""Parse structured LLM extraction responses into local Python objects."""

from __future__ import annotations

from dataclasses import dataclass, field
import json


@dataclass(frozen=True)
class StatementExtraction:
    """Structured extraction output from the LLM layer."""

    scenario_id: str = ""
    body_count: int = 1
    phase_count: int = 0
    givens: tuple[str, ...] = field(default_factory=tuple)
    goal: str = ""


def parse_statement_extraction_json(payload: str) -> StatementExtraction:
    """Parse a JSON payload into a StatementExtraction object."""

    data = json.loads(payload)
    givens = tuple(str(item) for item in data.get("givens", ()))
    return StatementExtraction(
        scenario_id=str(data.get("scenario_id", "")).strip(),
        body_count=int(data.get("body_count", 1)),
        phase_count=int(data.get("phase_count", 0)),
        givens=givens,
        goal=str(data.get("goal", "")).strip(),
    )
