"""Application use case for the live teacher statement -> teacher paths flow."""

from __future__ import annotations

import inspect

from prototype_v2.llm_ingestion.application.dto import (
    ExerciseCandidate,
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    StatementScenarioHint,
    TeacherStatementIngestionResult,
    TeacherStatementPathFlowResult,
)
from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_statement import (
    generate_teacher_paths_from_statement,
)
from prototype_v2.llm_ingestion.engine.openai_statement_extraction_adapter import (
    OpenAIStatementExtractionAdapter,
)
from prototype_v2.path_discovery.application.dto import TeacherPathPreparationStatus
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)

_OUTCOME_PRIORITY = {
    "guarded": 0,
    "fallback": 1,
    "weak": 2,
    "ready": 3,
}


def _provider_failure_result(
    statement_text: str,
    error: Exception,
) -> TeacherStatementPathFlowResult:
    ingestion = TeacherStatementIngestionResult(
        contract_version="teacher_statement_ingestion.v1",
        outcome_code="guarded",
        summary="Teacher statement ingestion remained guarded because the live LLM extraction step failed.",
        statement_text=statement_text,
        extraction_snapshot=StatementExtractionSnapshot(
            scenario=StatementScenarioHint(
                raw_scenario_id="",
                resolved_scenario_id="",
                body_count=1,
                phase_count=0,
            ),
            givens=tuple(),
            goal=None,
        ),
        exercise_candidate=ExerciseCandidate(
            scenario=StatementScenarioHint(
                raw_scenario_id="",
                resolved_scenario_id="",
                body_count=1,
                phase_count=0,
            ),
            givens=tuple(),
            goal=None,
            missing_fields=("scenario_id", "givens", "goal"),
            unresolved_fields=tuple(),
        ),
        path_preparation=PathPreparation(
            outcome_code="guarded",
            summary="Teacher path preparation is guarded because live LLM extraction did not produce a usable payload.",
            prepared_context=None,
            prepared_exercise=None,
            blocking_fields=("llm_provider",),
            warning_codes=("llm_provider_failure",),
        ),
        raw_extraction_payload="",
        issues=(
            IngestionIssue(
                code="llm_provider_failure",
                severity="error",
                field="llm_provider",
                message=str(error),
            ),
        ),
    )
    teacher_paths = generate_teacher_paths(
        None,
        path_preparation_status=TeacherPathPreparationStatus.GUARDED,
    )
    return TeacherStatementPathFlowResult(
        contract_version="teacher_statement_path_flow.v1",
        outcome_code="guarded",
        summary="Live teacher statement extraction failed before downstream teacher path generation.",
        path_generation_executed=False,
        ingestion=ingestion,
        teacher_paths=teacher_paths,
    )


def _extract_payload(
    adapter: object,
    statement_text: str,
    *,
    restrict_to_registered_scenarios: bool,
) -> str:
    extract_payload_with_options = getattr(adapter, "extract_payload_with_options", None)
    if callable(extract_payload_with_options):
        return extract_payload_with_options(
            statement_text,
            restrict_to_registered_scenarios=restrict_to_registered_scenarios,
        )

    extract_payload = getattr(adapter, "extract_payload")
    parameters = inspect.signature(extract_payload).parameters
    if "restrict_to_registered_scenarios" in parameters:
        return extract_payload(
            statement_text,
            restrict_to_registered_scenarios=restrict_to_registered_scenarios,
        )
    return extract_payload(statement_text)


def _result_priority(result: TeacherStatementPathFlowResult) -> tuple[int, int, int]:
    prepared = (
        1
        if result.ingestion.path_preparation.prepared_exercise is not None
        else 0
    )
    executed = 1 if result.path_generation_executed else 0
    outcome = _OUTCOME_PRIORITY.get(result.outcome_code, -1)
    return (prepared, executed, outcome)


def _should_retry_without_scenario_limitation(
    result: TeacherStatementPathFlowResult,
    *,
    restrict_to_registered_scenarios: bool,
) -> bool:
    return (
        restrict_to_registered_scenarios
        and result.ingestion.outcome_code == "fallback"
        and result.ingestion.path_preparation.prepared_exercise is None
    )


def generate_teacher_paths_from_live_statement(
    statement_text: str,
    *,
    adapter: OpenAIStatementExtractionAdapter | None = None,
    api_key: str | None = None,
    model: str | None = None,
    client: object | None = None,
    restrict_to_registered_scenarios: bool = True,
    max_paths: int | None = None,
    max_depth: int | None = None,
) -> TeacherStatementPathFlowResult:
    """Run live LLM extraction, then the hardened teacher-side flow."""

    active_adapter = adapter or OpenAIStatementExtractionAdapter(
        api_key=api_key,
        model=model,
        client=client,
    )
    try:
        extraction_payload = _extract_payload(
            active_adapter,
            statement_text,
            restrict_to_registered_scenarios=restrict_to_registered_scenarios,
        )
    except Exception as exc:
        return _provider_failure_result(statement_text, exc)

    strict_result = generate_teacher_paths_from_statement(
        statement_text,
        extraction_payload,
        max_paths=max_paths,
        max_depth=max_depth,
    )
    if not _should_retry_without_scenario_limitation(
        strict_result,
        restrict_to_registered_scenarios=restrict_to_registered_scenarios,
    ):
        return strict_result

    try:
        relaxed_payload = _extract_payload(
            active_adapter,
            statement_text,
            restrict_to_registered_scenarios=False,
        )
    except Exception:
        return strict_result

    relaxed_result = generate_teacher_paths_from_statement(
        statement_text,
        relaxed_payload,
        max_paths=max_paths,
        max_depth=max_depth,
    )
    if _result_priority(relaxed_result) > _result_priority(strict_result):
        return relaxed_result
    return strict_result
