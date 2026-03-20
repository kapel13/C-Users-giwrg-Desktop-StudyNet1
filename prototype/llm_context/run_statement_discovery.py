"""Manual CLI runner for statement -> scoped path discovery integration."""

from __future__ import annotations

import io
import sys

from prototype.llm_context.extractor import (
    OpenAIStatementContextExtractor,
    StubStatementContextExtractor,
)
from prototype.llm_context.integration import StatementDiscoveryIntegrator

DEFAULT_STATEMENT = (
    "A block on a rough horizontal surface has f=40 N, Fapp=80 N, "
    "m=10 kg, v0=0 m/s, t=5 s. Find displacement s."
)


def _resolve_statement(argv: list[str]) -> str:
    """Return the provided statement, or a sensible default example."""
    args = [arg for arg in argv if arg != "--stub"]
    if not args:
        return DEFAULT_STATEMENT
    return " ".join(args)


def _build_integrator(argv: list[str]) -> StatementDiscoveryIntegrator:
    """Build the integrator, defaulting to OpenAI and allowing --stub offline."""
    if "--stub" in argv:
        return StatementDiscoveryIntegrator(StubStatementContextExtractor())
    return StatementDiscoveryIntegrator(OpenAIStatementContextExtractor())


def main(argv: list[str] | None = None) -> int:
    """Run the statement-discovery flow and print a compact summary."""
    args = list(sys.argv[1:] if argv is None else argv)

    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(  # type: ignore[assignment]
            sys.stdout.buffer,
            encoding="utf-8",
            errors="replace",
        )

    statement = _resolve_statement(args)
    integrator = _build_integrator(args)
    result = integrator.run(statement)

    print("Statement Discovery Run")
    print("=" * 72)
    print(f"Statement: {result.statement}")
    print(f"Scenario: {result.context.scenario_id!r}")
    print(f"Givens: {result.context.givens!r}")
    print(f"Goal: {result.context.goal!r}")
    print(f"Allowed skill codes: {result.context.allowed_skill_codes!r}")
    print(f"Confidence: {result.context.confidence!r}")
    print(f"Notes: {result.context.notes!r}")
    print(f"Discovery attempted: {result.discovery_attempted}")
    print(f"Discovered paths: {result.path_count}")

    for index, path in enumerate(result.paths[:5], start=1):
        print(f"{index}. {path.signature} | goal_value={path.goal_value!r}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
