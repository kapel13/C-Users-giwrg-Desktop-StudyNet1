"""Parse structured LLM extraction responses into local Python objects."""

from __future__ import annotations

from dataclasses import dataclass, field
import json


# ── Νέα dataclasses ──────────────────────────────────────────────

@dataclass(frozen=True)
class StatementPhaseEvent:
    """One extracted checkpoint in the exercise timeline."""
    phase_id: str
    event: str


@dataclass(frozen=True)
class StatementRegimeSegment:
    """Physical regime between two consecutive checkpoints."""
    from_phase: str
    to_phase: str
    tags: tuple[str, ...]


@dataclass(frozen=True)
class StatementScopedQuantity:
    """One extracted given or goal with typed scope information."""
    symbol: str
    scope_kind: str = ""          # "global" | "body_constant" | "state" | "segment" | ""
    phase: str = ""               # for scope_kind="state"
    from_phase: str = ""          # for scope_kind="segment"
    to_phase: str = ""            # for scope_kind="segment"
    body: int | None = None       # for state/segment/body_constant
    value: float | None = None    # for givens only
    unit: str = ""                # for givens only


@dataclass(frozen=True)
class StatementInteraction:
    """One extracted cross-body interaction."""
    interaction_type: str = ""       # "encounter" | "overtake" | "collision" | "none"
    interaction_phase: str = ""      # phase where interaction occurs
    interaction_bodies: tuple[int, ...] = field(default_factory=tuple)
    interaction_axes: tuple[str, ...] = field(default_factory=tuple)


# ── Υπάρχον (με επεκτάσεις) ─────────────────────────────────────

@dataclass(frozen=True)
class StatementGiven:
    """Legacy given format — kept for backward compatibility."""
    symbol: str
    value: float | None = None
    unit: str = ""


@dataclass(frozen=True)
class StatementExtraction:
    """Structured extraction output from the LLM layer."""
    scenario_id: str = ""
    body_count: int = 1

    # Legacy field — derived, kept temporarily
    phase_count: int = 0

    # Legacy givens (backward compat)
    givens: tuple[str, ...] = field(default_factory=tuple)
    given_details: tuple[StatementGiven, ...] = field(default_factory=tuple)
    goal: str = ""

    # ── Νέα πεδία ──
    phase_events: tuple[StatementPhaseEvent, ...] = field(default_factory=tuple)
    regime_segments: tuple[StatementRegimeSegment, ...] = field(default_factory=tuple)
    scoped_givens: tuple[StatementScopedQuantity, ...] = field(default_factory=tuple)
    scoped_goal: StatementScopedQuantity | None = None
    interactions: tuple[StatementInteraction, ...] = field(default_factory=tuple)


# ── Parsers ──────────────────────────────────────────────────────

def _parse_given_item(item: object) -> StatementGiven:
    """Parse legacy given format."""
    if isinstance(item, dict):
        symbol = str(item.get("symbol", item.get("name", ""))).strip()
        raw_value = item.get("value")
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


def _parse_scoped_quantity(item: dict) -> StatementScopedQuantity:
    """Parse a scoped quantity object from the new contract."""
    raw_value = item.get("value")
    try:
        value = None if raw_value in (None, "") else float(raw_value)
    except (TypeError, ValueError):
        value = None

    return StatementScopedQuantity(
        symbol=str(item.get("symbol", "")).strip(),
        scope_kind=str(item.get("scope_kind", "")).strip(),
        phase=str(item.get("phase", "")).strip(),
        from_phase=str(item.get("from_phase", "")).strip(),
        to_phase=str(item.get("to_phase", "")).strip(),
        body=int(item["body"]) if item.get("body") is not None else None,
        value=value,
        unit=str(item.get("unit", "")).strip(),
    )


def _parse_phase_events(raw: list) -> tuple[StatementPhaseEvent, ...]:
    return tuple(
        StatementPhaseEvent(
            phase_id=str(item.get("phase_id", "")).strip(),
            event=str(item.get("event", "")).strip(),
        )
        for item in raw
        if isinstance(item, dict)
    )


def _parse_regime_segments(raw: list) -> tuple[StatementRegimeSegment, ...]:
    results = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        raw_tags = item.get("tags", ())
        if isinstance(raw_tags, str):
            raw_tags = (raw_tags,)
        tags = tuple(str(t).strip() for t in raw_tags if str(t).strip())
        results.append(StatementRegimeSegment(
            from_phase=str(item.get("from_phase", "")).strip(),
            to_phase=str(item.get("to_phase", "")).strip(),
            tags=tags,
        ))
    return tuple(results)


def _parse_interactions(raw: list) -> tuple[StatementInteraction, ...]:
    """Parse the interactions array from the extraction JSON."""
    results: list[StatementInteraction] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        itype = str(item.get("type", item.get("interaction_type", ""))).strip()
        if not itype or itype == "none":
            continue
        phase = str(item.get("phase", item.get("interaction_phase", ""))).strip()
        raw_bodies = item.get("bodies", item.get("interaction_bodies", []))
        if not isinstance(raw_bodies, (list, tuple)):
            raw_bodies = []
        bodies = tuple(int(b) for b in raw_bodies if b is not None)
        raw_axes = item.get("axes", item.get("interaction_axes", []))
        if isinstance(raw_axes, str):
            raw_axes = [raw_axes]
        elif not isinstance(raw_axes, (list, tuple)):
            raw_axes = []
        axes = tuple(str(a).strip() for a in raw_axes if str(a).strip())
        results.append(StatementInteraction(
            interaction_type=itype,
            interaction_phase=phase,
            interaction_bodies=bodies,
            interaction_axes=axes,
        ))
    return tuple(results)


def _has_scoped_fields(item: dict) -> bool:
    """Detect whether a given item uses the new scoped format."""
    return "scope_kind" in item


def parse_statement_extraction_json(payload: str) -> StatementExtraction:
    """Parse a JSON payload into a StatementExtraction object.

    Backward compatible: works with both legacy and new contract formats.
    """
    data = json.loads(payload)

    # ── Phase events + regime segments + interactions ──
    phase_events = _parse_phase_events(data.get("phase_events", []))
    regime_segments = _parse_regime_segments(data.get("regime_segments", []))
    interactions = _parse_interactions(data.get("interactions", []))

    # ── Givens: detect legacy vs scoped ──
    raw_givens = data.get("givens", ())
    if isinstance(raw_givens, (str, bytes)):
        raw_givens = (raw_givens,)
    elif not isinstance(raw_givens, (list, tuple)):
        raw_givens = (raw_givens,)

    scoped_givens: list[StatementScopedQuantity] = []
    legacy_givens: list[StatementGiven] = []

    for item in raw_givens:
        if isinstance(item, dict) and _has_scoped_fields(item):
            sq = _parse_scoped_quantity(item)
            if sq.symbol:
                scoped_givens.append(sq)
                # Also populate legacy for backward compat
                legacy_givens.append(StatementGiven(
                    symbol=sq.symbol,
                    value=sq.value,
                    unit=sq.unit,
                ))
        else:
            detail = _parse_given_item(item)
            if detail.symbol:
                legacy_givens.append(detail)

    # ── Goal: detect legacy vs scoped ──
    raw_goal = data.get("goal", "")
    scoped_goal: StatementScopedQuantity | None = None

    if isinstance(raw_goal, dict) and _has_scoped_fields(raw_goal):
        scoped_goal = _parse_scoped_quantity(raw_goal)
        goal_str = scoped_goal.symbol
    elif isinstance(raw_goal, dict):
        goal_str = str(raw_goal.get("symbol", "")).strip()
    else:
        goal_str = str(raw_goal).strip()

    # ── Derive phase_count from phase_events if available ──
    raw_phase_count = int(data.get("phase_count", 0))
    effective_phase_count = len(phase_events) if phase_events else raw_phase_count

    given_details = tuple(legacy_givens)

    return StatementExtraction(
        scenario_id=str(data.get("scenario_id", "")).strip(),
        body_count=int(data.get("body_count", 1)),
        phase_count=effective_phase_count,
        givens=tuple(detail.symbol for detail in given_details),
        given_details=given_details,
        goal=goal_str,
        phase_events=phase_events,
        regime_segments=regime_segments,
        scoped_givens=tuple(scoped_givens),
        scoped_goal=scoped_goal,
        interactions=interactions,
    )
