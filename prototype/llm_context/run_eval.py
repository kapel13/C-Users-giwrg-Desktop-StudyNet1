"""Manual CLI runner for llm_context extractor evaluation."""

from __future__ import annotations

import io
import sys

from prototype.llm_context.eval_runner import StatementContextEvalRunner
from prototype.llm_context.extractor import OpenAIStatementContextExtractor


def format_failed_result(result: object) -> str:
    """Return a compact printable diff for one failed eval result."""
    return "\n".join([
        f"Case: {result.case_id}",
        f"Statement: {result.statement}",
        (
            f"  scenario_id: {result.scenario_id.expected!r} -> "
            f"{result.scenario_id.actual!r} | pass={result.scenario_id.passed}"
        ),
        (
            f"  givens: {result.givens.expected!r} -> "
            f"{result.givens.actual!r} | pass={result.givens.passed}"
        ),
        f"  goal: {result.goal.expected!r} -> {result.goal.actual!r} | pass={result.goal.passed}",
        (
            f"  allowed_skill_codes: {result.allowed_skill_codes.expected!r} -> "
            f"{result.allowed_skill_codes.actual!r} | pass={result.allowed_skill_codes.passed}"
        ),
        f"  confidence: {result.confidence!r}",
        f"  notes: {result.notes!r}",
    ])


def main() -> int:
    """Run the live eval set and print a compact terminal summary."""
    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(  # type: ignore[assignment]
            sys.stdout.buffer,
            encoding="utf-8",
            errors="replace",
        )

    extractor = OpenAIStatementContextExtractor()
    runner = StatementContextEvalRunner(extractor)

    results = runner.run_all()
    summary = runner.summarize_results(results)

    print("LLM Context Eval Summary")
    print("=" * 72)
    print(f"Total cases: {summary.total_cases}")
    print(f"Passed cases: {summary.passed_cases}")
    print(f"Failed cases: {summary.failed_cases}")
    print(f"Scenario matches: {summary.scenario_matches}/{summary.total_cases}")
    print(f"Givens matches: {summary.givens_matches}/{summary.total_cases}")
    print(f"Goal matches: {summary.goal_matches}/{summary.total_cases}")
    print(
        "Allowed skill code matches: "
        f"{summary.allowed_skill_codes_matches}/{summary.total_cases}"
    )

    failed_results = [result for result in results if not result.passed]
    if failed_results:
        print("\nFailed cases")
        print("=" * 72)
        for result in failed_results:
            print(format_failed_result(result))
            print("-" * 72)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
