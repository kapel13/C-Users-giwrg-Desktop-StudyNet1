"""Shared test conftest (PR-24).

Adds:
  - `--run-live` pytest CLI flag to enable live-LLM tests
  - `live_llm` marker registration
  - skip-collection for `live_llm` tests when flag absent or API key missing
"""

from __future__ import annotations

import os

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-live",
        action="store_true",
        default=False,
        help="Run live-LLM tests (requires ANTHROPIC_API_KEY env var)",
    )


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "live_llm: requires --run-live flag and ANTHROPIC_API_KEY env var",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--run-live") and os.getenv("ANTHROPIC_API_KEY"):
        return
    skip_marker = pytest.mark.skip(reason="needs --run-live + ANTHROPIC_API_KEY env var")
    for item in items:
        if "live_llm" in item.keywords:
            item.add_marker(skip_marker)
