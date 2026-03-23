"""Application use case for the teacher statement -> teacher paths flow."""

from __future__ import annotations

from prototype_v2.llm_ingestion.application.dto import TeacherStatementPathFlowResult
from prototype_v2.llm_ingestion.application.use_cases.ingest_exercise_statement import (
    ingest_exercise_statement,
)
from prototype_v2.path_discovery.application.use_cases.generate_teacher_paths import (
    generate_teacher_paths,
)

_CONTRACT_VERSION = "teacher_statement_path_flow.v1"


def _flow_outcome_code(
    path_count: int,
    *,
    path_generation_executed: bool,
    ingestion_outcome_code: str,
    teacher_path_outcome_code: str,
) -> str:
    if path_count > 0:
        return teacher_path_outcome_code
    if not path_generation_executed and ingestion_outcome_code == "fallback":
        return "fallback"
    return "guarded"


def _summary(
    *,
    path_count: int,
    path_generation_executed: bool,
    ingestion_outcome_code: str,
    ingestion_summary: str,
    teacher_path_summary: str,
) -> str:
    if path_count > 0:
        return teacher_path_summary
    if not path_generation_executed and ingestion_outcome_code == "fallback":
        return "Teacher statement ingestion produced only fallback candidate hints, so teacher path generation was not executed."
    if not path_generation_executed:
        return "Teacher statement ingestion did not produce a fully prepared exercise for teacher path generation."
    if ingestion_outcome_code == "guarded":
        return ingestion_summary
    return teacher_path_summary


def generate_teacher_paths_from_statement(
    statement_text: str,
    extraction_payload: str,
    *,
    max_paths: int | None = None,
    max_depth: int | None = None,
) -> TeacherStatementPathFlowResult:
    """Run the current teacher-side flow behind one stable application contract."""

    ingestion = ingest_exercise_statement(statement_text, extraction_payload)
    prepared_exercise = ingestion.path_preparation.prepared_exercise
    path_generation_executed = (
        prepared_exercise is not None
        and ingestion.path_preparation.outcome_code != "guarded"
    )
    teacher_paths = generate_teacher_paths(
        prepared_exercise if path_generation_executed else None,
        path_preparation_status=ingestion.path_preparation.outcome_code,
        max_paths=max_paths,
        max_depth=max_depth,
    )
    outcome_code = _flow_outcome_code(
        teacher_paths.path_count,
        path_generation_executed=path_generation_executed,
        ingestion_outcome_code=ingestion.outcome_code,
        teacher_path_outcome_code=teacher_paths.outcome_code.value,
    )

    return TeacherStatementPathFlowResult(
        contract_version=_CONTRACT_VERSION,
        outcome_code=outcome_code,
        summary=_summary(
            path_count=teacher_paths.path_count,
            path_generation_executed=path_generation_executed,
            ingestion_outcome_code=ingestion.outcome_code,
            ingestion_summary=ingestion.summary,
            teacher_path_summary=teacher_paths.summary,
        ),
        path_generation_executed=path_generation_executed,
        ingestion=ingestion,
        teacher_paths=teacher_paths,
    )
