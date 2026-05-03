"""Live-LLM smoke test (PR-24).

Per pr-details PR-24 §3: «Live mode tests — gated by `pytest.mark.live_llm`,
only runs με `--run-live` flag and ANTHROPIC_API_KEY set. Smoke test:
`free_fall_simple` end-to-end → `outcome_code=ready`.»

Skip pattern (per `prototype_v3/tests/conftest.py`):
  - `--run-live` absent → skip
  - `ANTHROPIC_API_KEY` env var unset → skip

CI default: skipped (no live calls). Local invocation:
  pytest --run-live prototype_v3/tests/physics/test_live_llm_ingestion.py
"""

from __future__ import annotations

from pathlib import Path

import pytest

from prototype_v3.bootstrap.container import build_container
from prototype_v3.bootstrap.settings import BootstrapSettings
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_live_statement import (
    generate_paths_from_live_statement,
)

_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


@pytest.mark.live_llm
def test_free_fall_simple_live_smoke() -> None:
    """End-to-end: real LLM extracts → BFS runs → outcome ready/needs_review."""
    statement = (_FIXTURES_DIR / "free_fall_simple.statement.txt").read_text(encoding="utf-8")
    settings = BootstrapSettings.from_env()
    container = build_container(settings)

    result = generate_paths_from_live_statement(
        statement_text=statement,
        container=container,
    )

    assert result.outcome_code in ("ready", "needs_review"), (
        f"expected ready/needs_review, got outcome_code={result.outcome_code!r}: {result.summary}"
    )
    assert result.path_generation_executed is True
    assert result.path_trees, "expected non-empty path_trees"
    assert "alpha" in result.path_trees
    assert result.path_trees["alpha"].paths, "expected ≥1 path for alpha"


@pytest.mark.live_llm
def test_live_smoke_records_usage() -> None:
    """PR-21 observability: live call populates adapter.cumulative_usage."""
    statement = (_FIXTURES_DIR / "free_fall_simple.statement.txt").read_text(encoding="utf-8")
    settings = BootstrapSettings.from_env()
    container = build_container(settings)
    adapter = container["llm_adapter"]
    assert adapter.cumulative_usage.input_tokens == 0  # fresh state

    generate_paths_from_live_statement(statement_text=statement, container=container)

    assert adapter.cumulative_usage.input_tokens > 0, "expected non-zero input tokens"
    assert adapter.cumulative_usage.output_tokens > 0, "expected non-zero output tokens"
    assert adapter.last_call_usage is not None
