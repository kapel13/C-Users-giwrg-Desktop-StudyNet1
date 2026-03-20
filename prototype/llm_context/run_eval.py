"""Manual CLI runner for llm_context extractor evaluation."""

from __future__ import annotations

import io
import sys

from prototype.llm_context.eval_cases import (
    get_adversarial_eval_cases,
    get_challenge_eval_cases,
    get_core_eval_cases,
    get_in_scope_stress_eval_cases,
)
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


def format_summary_block(title: str, summary: object) -> str:
    """Return a compact printable summary block for one eval slice."""
    return "\n".join([
        title,
        "=" * 72,
        "Semantic priority: scenario_id + allowed_skill_codes stay strict.",
        "Givens policy: supported cases allow extra explicit facts.",
        f"Total cases: {summary.total_cases}",
        f"Passed cases: {summary.passed_cases}",
        f"Failed cases: {summary.failed_cases}",
        f"Scenario matches: {summary.scenario_matches}/{summary.total_cases}",
        f"Givens matches: {summary.givens_matches}/{summary.total_cases}",
        f"Goal matches: {summary.goal_matches}/{summary.total_cases}",
        (
            "Allowed skill code matches: "
            f"{summary.allowed_skill_codes_matches}/{summary.total_cases}"
        ),
    ])


def _print_failed_group(title: str, failed_results: list[object]) -> None:
    """Print one grouped failed-results block if there are failures."""
    if not failed_results:
        return

    print(f"\n{title}")
    print("=" * 72)
    for result in failed_results:
        print(format_failed_result(result))
        print("-" * 72)


def main() -> int:
    """Run the live eval sets and print grouped summaries."""
    if hasattr(sys.stdout, "buffer"):
        sys.stdout = io.TextIOWrapper(  # type: ignore[assignment]
            sys.stdout.buffer,
            encoding="utf-8",
            errors="replace",
        )

    extractor = OpenAIStatementContextExtractor()
    runner = StatementContextEvalRunner(extractor)

    core_results = runner.run_all(get_core_eval_cases())
    challenge_results = runner.run_all(get_challenge_eval_cases())
    adversarial_results = runner.run_all(get_adversarial_eval_cases())
    in_scope_stress_results = runner.run_all(get_in_scope_stress_eval_cases())
    combined_results = (
        core_results
        + challenge_results
        + adversarial_results
        + in_scope_stress_results
    )

    print(format_summary_block("LLM Context Core Eval Summary", runner.summarize_results(core_results)))
    print()
    print(format_summary_block(
        "LLM Context Challenge Eval Summary",
        runner.summarize_results(challenge_results),
    ))
    print()
    print(format_summary_block(
        "LLM Context Adversarial Eval Summary",
        runner.summarize_results(adversarial_results),
    ))
    print()
    print(format_summary_block(
        "LLM Context In-Scope Stress Eval Summary",
        runner.summarize_results(in_scope_stress_results),
    ))
    print()
    print(format_summary_block(
        "LLM Context Combined Eval Summary",
        runner.summarize_results(combined_results),
    ))

    _print_failed_group(
        "Core failed cases",
        [result for result in core_results if not result.passed],
    )
    _print_failed_group(
        "Challenge failed cases",
        [result for result in challenge_results if not result.passed],
    )
    _print_failed_group(
        "Adversarial failed cases",
        [result for result in adversarial_results if not result.passed],
    )
    _print_failed_group(
        "In-scope stress failed cases",
        [result for result in in_scope_stress_results if not result.passed],
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
