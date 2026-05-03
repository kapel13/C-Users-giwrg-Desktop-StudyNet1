"""physics/ingestion/application/use_cases/generate_paths_from_live_statement.py — PR-20.

Teacher-side orchestrator — LIVE LLM mode.

Per ARCHITECTURE.md §"Application layer — ingestion orchestrators" + pr-details PR-20.

Calls `ingest_statement(extraction_payload=None, skip_cot=False)` for the full
two-step LLM flow (Step 1 CoT + Step 2 structured), then runs `generate_path_trees`
and composes `TeacherStatementPathFlowResult`.

Exception scope (NARROW per ARCH:3191-3201):
  PROVIDER_EXCEPTIONS = (LLMProviderError, httpx.HTTPError, asyncio.TimeoutError)

Programmer errors (KeyError on container, ValueError from corrupt data,
AttributeError on malformed ParsedExercise) are NOT caught — they bubble.
This surfaces bugs in tests and dev logs instead of silently downgrading them
to "guarded".

Note: `ingest_statement` already catches broadly internally and returns a
guarded `TeacherStatementIngestionResult` for most failure modes. The narrow
catch here protects against:
  - LLM-provider transport-level exceptions raised before ingest_statement's
    own try block (rare but possible, e.g. adapter construction failure).
  - Network / timeout failures that escape the inner catch.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from prototype_v3.llm_core.llm_adapter import LLMProviderError
from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
    generate_path_trees,
)
from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.ingestion.application.dto import (
    IngestionIssue,
    PathPreparation,
    StatementExtractionSnapshot,
    TeacherStatementIngestionResult,
    TeacherStatementPathFlowResult,
    _flow_outcome_code,
    _flow_summary,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.ingest_statement import (
    ingest_statement,
)

PROVIDER_EXCEPTIONS = (LLMProviderError, httpx.HTTPError, asyncio.TimeoutError)


def _provider_failure_result(statement_text: str, exc: BaseException) -> TeacherStatementPathFlowResult:
    issue = IngestionIssue(
        code="llm_provider_failure",
        severity="error",
        field="llm_provider",
        message=str(exc) or exc.__class__.__name__,
    )
    pp = PathPreparation(outcome_code="guarded", summary="LLM provider failure")
    ingestion = TeacherStatementIngestionResult(
        contract_version="teacher_statement_ingestion.v2",
        outcome_code="guarded",
        summary="LLM provider failure",
        statement_text=statement_text,
        extraction_snapshot=StatementExtractionSnapshot(),
        path_preparation=pp,
        raw_extraction_payload="",
        issues=(issue,),
    )
    return TeacherStatementPathFlowResult(
        contract_version="teacher_statement_path_flow.v2",
        outcome_code="guarded",
        summary=f"Guarded — LLM provider failure: {issue.message}",
        path_generation_executed=False,
        ingestion=ingestion,
        path_trees={},
    )


def generate_paths_from_live_statement(
    statement_text: str,
    *,
    container: dict[str, Any],
    discovery_config: DiscoveryConfig | None = None,
) -> TeacherStatementPathFlowResult:
    # Eager container-key access — KeyError bubbles (programmer error per ARCH:3201).
    _ = container["llm_adapter"]
    _ = container["correction_store"]

    try:
        ingestion = ingest_statement(
            statement_text,
            extraction_payload=None,
            container=container,
            skip_cot=False,
        )
    except PROVIDER_EXCEPTIONS as exc:
        return _provider_failure_result(statement_text, exc)

    parsed = ingestion.path_preparation.parsed_exercise
    path_generation_executed = parsed is not None and ingestion.outcome_code != "guarded"

    path_trees: dict[str, PathTree] = {}
    if path_generation_executed:
        assert parsed is not None
        path_trees = generate_path_trees(parsed, config=discovery_config)

    outcome = _flow_outcome_code(ingestion, path_trees, path_generation_executed)
    summary = _flow_summary(outcome, path_trees, ingestion)

    return TeacherStatementPathFlowResult(
        contract_version="teacher_statement_path_flow.v2",
        outcome_code=outcome,
        summary=summary,
        path_generation_executed=path_generation_executed,
        ingestion=ingestion,
        path_trees=path_trees,
    )


__all__ = ["generate_paths_from_live_statement"]
