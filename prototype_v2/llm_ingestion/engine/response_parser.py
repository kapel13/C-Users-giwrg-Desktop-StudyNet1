"""Parse structured LLM extraction responses into local Python objects."""

from __future__ import annotations

from dataclasses import dataclass, field
import json


@dataclass(frozen=True)
class StatementGiven:
    """One extracted teacher-side given, optionally with numeric payload."""

    symbol: str
    value: float | None = None
    unit: str = ""


@dataclass(frozen=True)
class StatementExtraction:
    """Structured extraction output from the LLM layer."""

    scenario_id: str = ""
    body_count: int = 1
    phase_count: int = 0
    givens: tuple[str, ...] = field(default_factory=tuple)
    given_details: tuple[StatementGiven, ...] = field(default_factory=tuple)
    goal: str = ""


def _parse_given_item(item: object) -> StatementGiven:
    if isinstance(item, dict):
        symbol = str(item.get("symbol", item.get("name", ""))).strip()
        raw_value = item.get("value")
        value: float | None
        try:
            value = None if raw_value in (None, "") else float(raw_value)
        except (TypeError, ValueError):
            value = None
        return StatementGiven(
            symbol=symbol,
            value=value,
            unit=str(item.get("unit", "")).strip(),
        )

    return StatementGiven(symbol=str(item).strip())


def parse_statement_extraction_json(payload: str) -> StatementExtraction:
    """Parse a JSON payload into a StatementExtraction object."""

    data = json.loads(payload)
    raw_givens = data.get("givens", ())
    if isinstance(raw_givens, (str, bytes)):
        raw_givens = (raw_givens,)
    elif not isinstance(raw_givens, (list, tuple)):
        raw_givens = (raw_givens,)

    given_details = tuple(
        detail
        for detail in (_parse_given_item(item) for item in raw_givens)
        if detail.symbol
    )
    return StatementExtraction(
        scenario_id=str(data.get("scenario_id", "")).strip(),
        body_count=int(data.get("body_count", 1)),
        phase_count=int(data.get("phase_count", 0)),
        givens=tuple(detail.symbol for detail in given_details),
        given_details=given_details,
        goal=str(data.get("goal", "")).strip(),
    )
