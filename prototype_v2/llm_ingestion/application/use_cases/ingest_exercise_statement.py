"""Application use case for teacher statement ingestion contract hardening."""

from __future__ import annotations

import json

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
    StatementExtraction,
    parse_statement_extraction_json,
)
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


def _normalize_symbol(symbol: str) -> str:
    normalized = symbol.strip().lower()
    for source, target in (
        ("\\theta", "theta"),
        ("θ", "theta"),
        ("Î¸", "theta"),
        ("μ", "mu"),
        ("µ", "mu"),
        ("₀", "0"),
        ("²", "^2"),
        ("δx", "dx"),
        ("δy", "dy"),
        ("δt", "dt"),
        (" ", ""),
    ):
        normalized = normalized.replace(source, target)
    return normalized


def _normalize_symbols(raw_symbols: tuple[str, ...], role: str) -> tuple[StatementSymbolHint, ...]:
    hints: list[StatementSymbolHint] = []
    seen: set[str] = set()
    for raw_symbol in raw_symbols:
        normalized = _normalize_symbol(raw_symbol)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        hints.append(
            StatementSymbolHint(
                raw_symbol=raw_symbol,
                normalized_symbol=normalized,
                role=role,
                recognized=normalized in _KNOWN_SYMBOLS,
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
                message="Δεν βρέθηκε scenario hint στο extracted statement result.",
            )
        )
    elif not scenario.resolved_scenario_id:
        issues.append(
            IngestionIssue(
                code="unknown_scenario_id",
                severity="warning",
                field="scenario_id",
                message="Το extracted scenario_id δεν αντιστοιχεί σε γνωστό scenario του prototype_v2.",
            )
        )
    elif scenario.used_registered_shape:
        issues.append(
            IngestionIssue(
                code="registered_scenario_shape_applied",
                severity="info",
                field="scenario_shape",
                message="Χρησιμοποιήθηκε το registered scenario shape αντί για τα llm-suggested body/phase counts.",
            )
        )

    if not givens:
        issues.append(
            IngestionIssue(
                code="missing_givens",
                severity="error",
                field="givens",
                message="Δεν βρέθηκαν extracted givens για το exercise candidate.",
            )
        )
    for hint in givens:
        if not hint.recognized:
            issues.append(
                IngestionIssue(
                    code="unresolved_given_symbol",
                    severity="warning",
                    field=f"givens:{hint.normalized_symbol}",
                    message=f"Το given symbol '{hint.raw_symbol}' έμεινε unresolved στο teacher-side candidate.",
                )
            )

    if goal is None:
        issues.append(
            IngestionIssue(
                code="missing_goal",
                severity="error",
                field="goal",
                message="Δεν βρέθηκε extracted goal για το exercise candidate.",
            )
        )
    elif not goal.recognized:
        issues.append(
            IngestionIssue(
                code="unresolved_goal_symbol",
                severity="warning",
                field=f"goal:{goal.normalized_symbol}",
                message=f"Το goal symbol '{goal.raw_symbol}' έμεινε unresolved στο teacher-side candidate.",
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
    extraction: StatementExtraction,
    candidate: ExerciseCandidate,
    issues: tuple[IngestionIssue, ...],
) -> PathPreparation:
    if candidate.scenario.resolved_scenario_id and candidate.goal and candidate.givens:
        warning_codes = tuple(issue.code for issue in issues if issue.severity in {"warning", "info"})
        if candidate.unresolved_fields:
            return PathPreparation(
                outcome_code="weak",
                summary="Υπάρχει resolved scenario και usable candidate skeleton, αλλά μένουν unresolved symbols που θέλουν review πριν το επόμενο βήμα.",
                prepared_context=to_exercise_context(extraction),
                blocking_fields=tuple(),
                warning_codes=warning_codes,
            )
        return PathPreparation(
            outcome_code="ready",
            summary="Υπάρχει resolved scenario, goal και givens candidate shape για downstream path-generation preparation.",
            prepared_context=to_exercise_context(extraction),
            blocking_fields=tuple(),
            warning_codes=warning_codes,
        )

    if candidate.scenario.raw_scenario_id or candidate.goal or candidate.givens:
        blocking_fields = candidate.missing_fields + candidate.unresolved_fields
        return PathPreparation(
            outcome_code="fallback" if not candidate.scenario.resolved_scenario_id else "guarded",
            summary=(
                "Το teacher statement έδωσε μόνο fallback candidate hints."
                if not candidate.scenario.resolved_scenario_id
                else "Το candidate δεν είναι ακόμη αρκετά πλήρες για ασφαλή downstream path-generation preparation."
            ),
            prepared_context=None,
            blocking_fields=blocking_fields,
            warning_codes=tuple(issue.code for issue in issues),
        )

    return PathPreparation(
        outcome_code="guarded",
        summary="Το teacher statement ingestion είναι guarded και δεν πρέπει να χρησιμοποιηθεί για downstream path-generation preparation.",
        prepared_context=None,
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
        "usable": "Το teacher statement παρήγαγε usable exercise candidate.",
        "weak": "Το teacher statement παρήγαγε weak-but-usable exercise candidate.",
        "fallback": "Το teacher statement παρήγαγε fallback exercise candidate.",
        "guarded": "Το teacher statement ingestion έμεινε guarded.",
    }
    return f"{prefixes[outcome_code]} {path_preparation.summary}"


def _guarded_parse_failure(statement_text: str, payload: str, error: Exception) -> TeacherStatementIngestionResult:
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
        summary="Το extraction payload δεν έγινε parse, οπότε δεν υπάρχει ασφαλές teacher-side candidate για downstream χρήση.",
        prepared_context=None,
        blocking_fields=("payload",),
        warning_codes=("invalid_extraction_payload",),
    )
    return TeacherStatementIngestionResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code="guarded",
        summary="Το teacher statement ingestion έμεινε guarded. Το extraction payload δεν έγινε parse.",
        statement_text=statement_text,
        extraction_snapshot=snapshot,
        exercise_candidate=candidate,
        path_preparation=path_preparation,
        issues=(
            IngestionIssue(
                code="invalid_extraction_payload",
                severity="error",
                field="payload",
                message=f"Το extraction payload δεν έγινε parse: {error}",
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
    givens = _normalize_symbols(extraction.givens, role="given")
    goal = _normalize_goal(extraction.goal)
    issues = _candidate_issues(scenario, givens, goal)
    candidate = _exercise_candidate(scenario, givens, goal)
    path_preparation = _path_preparation(extraction, candidate, issues)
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
