"""physics/ingestion/application/use_cases/generate_paths_from_statement.py — PR-20.

Teacher-side orchestrator — CACHED / FIXTURE mode.

Per ARCHITECTURE.md §"Application layer — ingestion orchestrators" + pr-details PR-20.

Takes a statement plus a pre-computed Step-2 JSON payload, runs the deterministic
downstream flow (ingestion → BFS → path tree → composed result). Zero LLM calls.

Flow:
  1. ingest_statement(statement_text, extraction_payload=..., container=container,
                     skip_cot=True)        # cached path skips Step 1
  2. If ingestion guarded → empty path_trees, flow outcome=guarded.
  3. Else → generate_path_trees(parsed_exercise, config=discovery_config)
     returns dict[goal_id, PathTree].
  4. Compose flow outcome via `_flow_outcome_code` + summary via `_flow_summary`.
  5. Return TeacherStatementPathFlowResult(contract_version="teacher_statement_path_flow.v2", ...)
"""

from __future__ import annotations

from typing import Any

from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
    generate_path_trees,
)
from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.ingestion.application.dto import (
    TeacherStatementPathFlowResult,
    _flow_outcome_code,
    _flow_summary,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.ingest_statement import (
    ingest_statement,
)


def generate_paths_from_statement(
    statement_text: str,
    extraction_payload: str,
    *,
    container: dict[str, Any],
    discovery_config: DiscoveryConfig | None = None,
) -> TeacherStatementPathFlowResult:
    ingestion = ingest_statement(
        statement_text,
        extraction_payload=extraction_payload,
        container=container,
        skip_cot=True,
    )

    parsed = ingestion.path_preparation.parsed_exercise
    path_generation_executed = parsed is not None and ingestion.outcome_code != "guarded"

    path_trees: dict[str, PathTree] = {}
    if path_generation_executed:
        assert parsed is not None  # narrow for type-checker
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


__all__ = ["generate_paths_from_statement"]
