"""Application use case for teacher statement ingestion contract hardening."""

from __future__ import annotations

import json

from prototype_v2.exercise.domain.exercise import ExerciseDefinition
from prototype_v2.llm_ingestion.application.dto import (
    ExerciseCandidate,
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    StatementScenarioHint,
    StatementSymbolHint,
    TeacherStatementIngestionResult,
)
from prototype_v2.llm_ingestion.engine.mappers import to_exercise_context
from prototype_v2.llm_ingestion.engine.response_parser import (
    StatementGiven,
    StatementExtraction,
    parse_statement_extraction_json,
)
from prototype_v2.subject_modules.physics.domain.quantities import gravity, segment, state
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.scenario import SCENARIOS, resolve_scenario

_CONTRACT_VERSION = "teacher_statement_ingestion.v1"
_KNOWN_SYMBOLS = {
    "a",
    "ax",
    "ay",
    "dt",
    "dx",
    "dy",
    "f",
    "fnx",
    "fny",
    "fx",
    "g",
    "m",
    "mu",
    "n",
    "t",
    "theta",
    "th",
    "u",
    "v",
    "v0",
    "vm",
    "vm0",
    "vx",
    "vx0",
    "vy",
    "vy0",
    "w",
    "x",
    "x0",
    "y",
    "y0",
}

_SCENARIO_SYMBOL_ALIASES: dict[str, dict[str, dict[str, str]]] = {
    "horizontal_launch": {
        "given": {
            "height": "y0",
            "initialheight": "y0",
            "launchheight": "y0",
        },
    },
    "oblique_at_time": {
        "given": {
            "height": "y0",
            "initialheight": "y0",
            "launchheight": "y0",
        },
    },
    "oblique_lower_landing": {
        "given": {
            "height": "y0",
            "initialheight": "y0",
            "launchheight": "y0",
        },
    },
    "vertical_throw_to_top": {
        "given": {
            "height": "y0",
            "initialheight": "y0",
        },
    },
}

_ROLE_SCOPED_REF_MAPS: dict[str, dict[str, dict[str, QuantityRef]]] = {
    "kinematics_1d_const_accel": {
        "given": {
            "x0": state("x", "p0", 1),
            "x": state("x", "p1", 1),
            "v0": state("vx", "p0", 1),
            "vx0": state("vx", "p0", 1),
            "u": state("vx", "p0", 1),
            "v": state("vx", "p1", 1),
            "vx": state("vx", "p1", 1),
            "a": segment("ax", "p0", "p1", 1),
            "ax": segment("ax", "p0", "p1", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "dx": segment("dx", "p0", "p1", 1),
        },
        "goal": {
            "x": state("x", "p1", 1),
            "v": state("vx", "p1", 1),
            "vx": state("vx", "p1", 1),
            "a": segment("ax", "p0", "p1", 1),
            "ax": segment("ax", "p0", "p1", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "dx": segment("dx", "p0", "p1", 1),
        },
    },
    "vertical_throw_to_top": {
        "given": {
            "g": gravity(),
            "y0": state("y", "p0", 1),
            "v0": state("vy", "p0", 1),
            "vy0": state("vy", "p0", 1),
            "u": state("vy", "p0", 1),
            "vm0": state("vm", "p0", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "dy": segment("dy", "p0", "p1", 1),
        },
        "goal": {
            "y": state("y", "p1", 1),
            "vy": state("vy", "p1", 1),
            "vm": state("vm", "p1", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "dy": segment("dy", "p0", "p1", 1),
        },
    },
    "horizontal_launch": {
        "given": {
            "g": gravity(),
            "y0": state("y", "p0", 1),
            "vx0": state("vx", "p0", 1),
            "v0": state("vx", "p0", 1),
            "u": state("vx", "p0", 1),
            "vy0": state("vy", "p0", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "dx": segment("dx", "p0", "p1", 1),
            "dy": segment("dy", "p0", "p1", 1),
        },
        "goal": {
            "vx": state("vx", "p0", 1),
            "vy": state("vy", "p1", 1),
            "y": state("y", "p1", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "dx": segment("dx", "p0", "p1", 1),
            "dy": segment("dy", "p0", "p1", 1),
        },
    },
    "oblique_at_time": {
        "given": {
            "g": gravity(),
            "y0": state("y", "p0", 1),
            "v0": state("vm", "p0", 1),
            "vm0": state("vm", "p0", 1),
            "u": state("vm", "p0", 1),
            "v": state("vm", "p0", 1),
            "theta": state("th", "p0", 1),
            "th": state("th", "p0", 1),
            "vx0": state("vx", "p0", 1),
            "vy0": state("vy", "p0", 1),
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
        },
        "goal": {
            "x": segment("dx", "p0", "p1", 1),
            "dx": segment("dx", "p0", "p1", 1),
            "y": segment("dy", "p0", "p1", 1),
            "dy": segment("dy", "p0", "p1", 1),
            "vy": state("vy", "p1", 1),
            "vm": state("vm", "p1", 1),
            "v": state("vm", "p1", 1),
        },
    },
    "oblique_lower_landing": {
        "given": {
            "g": gravity(),
            "y0": state("y", "p0", 1),
            "v0": state("vm", "p0", 1),
            "vm0": state("vm", "p0", 1),
            "u": state("vm", "p0", 1),
            "v": state("vm", "p0", 1),
            "theta": state("th", "p0", 1),
            "th": state("th", "p0", 1),
            "vx0": state("vx", "p0", 1),
            "vy0": state("vy", "p0", 1),
        },
        "goal": {
            "t": segment("dt", "p0", "p1", 1),
            "dt": segment("dt", "p0", "p1", 1),
            "vy": state("vy", "p1", 1),
            "vm": state("vm", "p1", 1),
            "v": state("vm", "p1", 1),
        },
    },
}


def _normalize_symbol(symbol: str) -> str:
    normalized = symbol.strip().lower()
    for source, target in (
        ("\\theta", "theta"),
        ("Î¸", "theta"),
        ("ÃŽÂ¸", "theta"),
        ("Î¼", "mu"),
        ("Âµ", "mu"),
        ("â‚€", "0"),
        ("Â²", "^2"),
        ("Î´x", "dx"),
        ("Î´y", "dy"),
        ("Î´t", "dt"),
        (" ", ""),
    ):
        normalized = normalized.replace(source, target)
    return normalized


def _apply_scenario_symbol_alias(
    normalized_symbol: str,
    *,
    role: str,
    scenario_id: str,
) -> str:
    if not scenario_id:
        return normalized_symbol
    return (
        _SCENARIO_SYMBOL_ALIASES.get(scenario_id, {})
        .get(role, {})
        .get(normalized_symbol, normalized_symbol)
    )


def _normalize_symbols(
    raw_symbols: tuple[StatementGiven, ...],
    role: str,
    *,
    scenario_id: str,
) -> tuple[StatementSymbolHint, ...]:
    hints: list[StatementSymbolHint] = []
    seen: set[str] = set()
    for raw_symbol in raw_symbols:
        normalized = _apply_scenario_symbol_alias(
            _normalize_symbol(raw_symbol.symbol),
            role=role,
            scenario_id=scenario_id,
        )
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        hints.append(
            StatementSymbolHint(
                raw_symbol=raw_symbol.symbol,
                normalized_symbol=normalized,
                role=role,
                recognized=normalized in _KNOWN_SYMBOLS,
                numeric_value=raw_symbol.value if role == "given" else None,
                unit=raw_symbol.unit if role == "given" else "",
            )
        )
    return tuple(hints)


def _normalize_goal(raw_goal: str) -> StatementSymbolHint | None:
    normalized = _normalize_symbol(raw_goal)
    if not normalized:
        return None
    return StatementSymbolHint(
        raw_symbol=raw_goal,
        normalized_symbol=normalized,
        role="goal",
        recognized=normalized in _KNOWN_SYMBOLS,
    )


def _resolve_quantity_ref(
    scenario_id: str,
    *,
    normalized_symbol: str,
    role: str,
) -> QuantityRef | None:
    return _ROLE_SCOPED_REF_MAPS.get(scenario_id, {}).get(role, {}).get(normalized_symbol)


def _build_prepared_exercise(
    statement_text: str,
    candidate: ExerciseCandidate,
) -> ExerciseDefinition | None:
    scenario_id = candidate.scenario.resolved_scenario_id
    if not scenario_id or candidate.goal is None or not candidate.givens:
        return None

    goal_ref = _resolve_quantity_ref(
        scenario_id,
        normalized_symbol=candidate.goal.normalized_symbol,
        role="goal",
    )
    if goal_ref is None:
        return None

    givens: dict[QuantityRef, float] = {}
    for hint in candidate.givens:
        given_ref = _resolve_quantity_ref(
            scenario_id,
            normalized_symbol=hint.normalized_symbol,
            role="given",
        )
        if given_ref is None or hint.numeric_value is None:
            return None
        if given_ref in givens and givens[given_ref] != hint.numeric_value:
            return None
        givens[given_ref] = hint.numeric_value

    return ExerciseDefinition(
        id=f"ingested_{scenario_id}_{goal_ref.name}",
        title=f"Ingested teacher statement: {statement_text[:60].strip()}",
        scenario_id=scenario_id,
        givens=givens,
        goal=goal_ref,
    )


def _scenario_hint(extraction: StatementExtraction) -> StatementScenarioHint:
    raw_scenario_id = extraction.scenario_id.strip()
    if raw_scenario_id in SCENARIOS:
        scenario = resolve_scenario(raw_scenario_id)
        return StatementScenarioHint(
            raw_scenario_id=raw_scenario_id,
            resolved_scenario_id=scenario.id,
            body_count=scenario.body_count,
            phase_count=scenario.phase_count,
            used_registered_shape=(
                extraction.body_count != scenario.body_count
                or extraction.phase_count != scenario.phase_count
            ),
        )

    return StatementScenarioHint(
        raw_scenario_id=raw_scenario_id,
        resolved_scenario_id="",
        body_count=max(extraction.body_count, 1),
        phase_count=max(extraction.phase_count, 0),
        used_registered_shape=False,
    )


def _candidate_issues(
    scenario: StatementScenarioHint,
    givens: tuple[StatementSymbolHint, ...],
    goal: StatementSymbolHint | None,
) -> tuple[IngestionIssue, ...]:
    issues: list[IngestionIssue] = []

    if not scenario.raw_scenario_id:
        issues.append(
            IngestionIssue(
                code="missing_scenario_id",
                severity="error",
                field="scenario_id",
                message="No scenario hint was extracted from the teacher statement payload.",
            )
        )
    elif not scenario.resolved_scenario_id:
        issues.append(
            IngestionIssue(
                code="unknown_scenario_id",
                severity="warning",
                field="scenario_id",
                message="The extracted scenario_id does not match a registered prototype_v2 scenario.",
            )
        )
    elif scenario.used_registered_shape:
        issues.append(
            IngestionIssue(
                code="registered_scenario_shape_applied",
                severity="info",
                field="scenario_shape",
                message="The registered scenario shape was used instead of the raw body/phase counts suggested by the extraction.",
            )
        )

    if not givens:
        issues.append(
            IngestionIssue(
                code="missing_givens",
                severity="error",
                field="givens",
                message="No givens were extracted for the exercise candidate.",
            )
        )
    for hint in givens:
        if not hint.recognized:
            issues.append(
                IngestionIssue(
                    code="unresolved_given_symbol",
                    severity="warning",
                    field=f"givens:{hint.normalized_symbol}",
                    message=f"The given symbol '{hint.raw_symbol}' remained unresolved in the teacher-side candidate.",
                )
            )

    if goal is None:
        issues.append(
            IngestionIssue(
                code="missing_goal",
                severity="error",
                field="goal",
                message="No goal was extracted for the exercise candidate.",
            )
        )
    elif not goal.recognized:
        issues.append(
            IngestionIssue(
                code="unresolved_goal_symbol",
                severity="warning",
                field=f"goal:{goal.normalized_symbol}",
                message=f"The goal symbol '{goal.raw_symbol}' remained unresolved in the teacher-side candidate.",
            )
        )

    return tuple(issues)


def _exercise_candidate(
    scenario: StatementScenarioHint,
    givens: tuple[StatementSymbolHint, ...],
    goal: StatementSymbolHint | None,
) -> ExerciseCandidate:
    missing_fields: list[str] = []
    unresolved_fields: list[str] = []

    if not scenario.raw_scenario_id:
        missing_fields.append("scenario_id")
    elif not scenario.resolved_scenario_id:
        unresolved_fields.append(f"scenario_id:{scenario.raw_scenario_id}")

    if not givens:
        missing_fields.append("givens")
    unresolved_fields.extend(
        f"given:{hint.normalized_symbol}"
        for hint in givens
        if not hint.recognized
    )

    if goal is None:
        missing_fields.append("goal")
    elif not goal.recognized:
        unresolved_fields.append(f"goal:{goal.normalized_symbol}")

    return ExerciseCandidate(
        scenario=scenario,
        givens=givens,
        goal=goal,
        missing_fields=tuple(missing_fields),
        unresolved_fields=tuple(unresolved_fields),
    )


def _path_preparation(
    statement_text: str,
    extraction: StatementExtraction,
    candidate: ExerciseCandidate,
    issues: tuple[IngestionIssue, ...],
) -> PathPreparation:
    prepared_exercise = _build_prepared_exercise(statement_text, candidate)

    if candidate.scenario.resolved_scenario_id and candidate.goal and candidate.givens:
        warning_codes = tuple(issue.code for issue in issues if issue.severity in {"warning", "info"})
        if candidate.unresolved_fields:
            return PathPreparation(
                outcome_code="weak",
                summary="There is a resolved scenario and usable candidate skeleton, but unresolved symbols still need review before the next step.",
                prepared_context=to_exercise_context(extraction),
                prepared_exercise=prepared_exercise,
                blocking_fields=tuple(),
                warning_codes=warning_codes,
            )
        return PathPreparation(
            outcome_code="ready",
            summary="There is a resolved scenario, goal, and givens candidate shape for downstream path-generation preparation.",
            prepared_context=to_exercise_context(extraction),
            prepared_exercise=prepared_exercise,
            blocking_fields=tuple(),
            warning_codes=warning_codes,
        )

    if candidate.scenario.raw_scenario_id or candidate.goal or candidate.givens:
        blocking_fields = candidate.missing_fields + candidate.unresolved_fields
        return PathPreparation(
            outcome_code="fallback" if not candidate.scenario.resolved_scenario_id else "guarded",
            summary=(
                "The teacher statement produced only fallback candidate hints."
                if not candidate.scenario.resolved_scenario_id
                else "The candidate is not yet complete enough for safe downstream path-generation preparation."
            ),
            prepared_context=None,
            prepared_exercise=None,
            blocking_fields=blocking_fields,
            warning_codes=tuple(issue.code for issue in issues),
        )

    return PathPreparation(
        outcome_code="guarded",
        summary="Teacher statement ingestion is guarded and should not be used for downstream path-generation preparation.",
        prepared_context=None,
        prepared_exercise=None,
        blocking_fields=candidate.missing_fields + candidate.unresolved_fields,
        warning_codes=tuple(issue.code for issue in issues),
    )


def _overall_outcome_code(path_preparation: PathPreparation) -> str:
    mapping = {
        "ready": "usable",
        "weak": "weak",
        "fallback": "fallback",
        "guarded": "guarded",
    }
    return mapping[path_preparation.outcome_code]


def _summary(outcome_code: str, path_preparation: PathPreparation) -> str:
    prefixes = {
        "usable": "The teacher statement produced a usable exercise candidate.",
        "weak": "The teacher statement produced a weak-but-usable exercise candidate.",
        "fallback": "The teacher statement produced a fallback exercise candidate.",
        "guarded": "Teacher statement ingestion remained guarded.",
    }
    return f"{prefixes[outcome_code]} {path_preparation.summary}"


def _guarded_parse_failure(
    statement_text: str,
    payload: str,
    error: Exception,
) -> TeacherStatementIngestionResult:
    scenario = StatementScenarioHint(raw_scenario_id="", resolved_scenario_id="", body_count=1, phase_count=0)
    snapshot = StatementExtractionSnapshot(scenario=scenario, givens=tuple(), goal=None)
    candidate = ExerciseCandidate(
        scenario=scenario,
        givens=tuple(),
        goal=None,
        missing_fields=("scenario_id", "givens", "goal"),
        unresolved_fields=tuple(),
    )
    path_preparation = PathPreparation(
        outcome_code="guarded",
        summary="The extraction payload could not be parsed, so there is no safe teacher-side candidate for downstream use.",
        prepared_context=None,
        prepared_exercise=None,
        blocking_fields=("payload",),
        warning_codes=("invalid_extraction_payload",),
    )
    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code="guarded",
        summary="Teacher statement ingestion remained guarded because the extraction payload could not be parsed.",
        statement_text=statement_text,
        extraction_snapshot=snapshot,
        exercise_candidate=candidate,
        path_preparation=path_preparation,
        issues=(
            IngestionIssue(
                code="invalid_extraction_payload",
                severity="error",
                field="payload",
                message=f"The extraction payload could not be parsed: {error}",
            ),
        ),
    )


def ingest_exercise_statement(
    statement_text: str,
    extraction_payload: str,
) -> TeacherStatementIngestionResult:
    """Parse one extracted statement payload into a stable application contract."""

    try:
        extraction = parse_statement_extraction_json(extraction_payload)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        return _guarded_parse_failure(statement_text, extraction_payload, exc)

    scenario = _scenario_hint(extraction)
    givens = _normalize_symbols(
        extraction.given_details,
        role="given",
        scenario_id=scenario.resolved_scenario_id,
    )
    goal = _normalize_goal(extraction.goal)
    issues = _candidate_issues(scenario, givens, goal)
    candidate = _exercise_candidate(scenario, givens, goal)
    path_preparation = _path_preparation(statement_text, extraction, candidate, issues)
    outcome_code = _overall_outcome_code(path_preparation)

    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code=outcome_code,
        summary=_summary(outcome_code, path_preparation),
        statement_text=statement_text,
        extraction_snapshot=StatementExtractionSnapshot(
            scenario=scenario,
            givens=givens,
            goal=goal,
        ),
        exercise_candidate=candidate,
        path_preparation=path_preparation,
        issues=issues,
    )
