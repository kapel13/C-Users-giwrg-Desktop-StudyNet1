"""scripts/ablation_run.py — Decision 0.E model ablation harness (2026-05-09).

Per `findings/2026-05-08-sprint4-execution-plan.md` §6 + master plan §A1.5.

Runs each acceptance fixture's statement through the LLM extraction pipeline
under each candidate model (Opus 4.7 / Sonnet 4.6 / Haiku 4.5) and reports:

  - **Extraction accuracy**: Pydantic deep-equality of extracted
    `ParsedExercise` vs the fixture's stored canonical `parsed_exercise.json`,
    plus per-field diff for granular reporting.
  - **Token usage**: input / output / cache_read / cache_create per-fixture-run,
    via adapter `cumulative_usage` snapshot deltas.
  - **Cost**: USD via Anthropic published per-M-token rates (verified
    2026-05-08 against Console — see LT-2 fix).
  - **Latency**: wall-time per fixture-run.

Output: JSON results + console summary. Decision tree (per execution plan §6):
  - Sonnet matches ≥90% accuracy across ALL categories → ship PR-A7-simple
  - Sonnet matches in most but drops 1-2 → ship PR-A7-hybrid (per-call routing)
  - Sonnet < 90% in any critical category → reject switch, skip PR-A7

Pilot mode (`--pilot`): runs 1 fixture x 3 models = 3 calls (~$0.10) to
verify harness end-to-end before authorizing the full 24-call run.

Usage:
  python -m prototype_v3.scripts.ablation_run --pilot
  python -m prototype_v3.scripts.ablation_run --output ablation_results.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT))

from prototype_v3.bootstrap.container import build_container  # noqa: E402
from prototype_v3.bootstrap.settings import BootstrapSettings  # noqa: E402
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (  # noqa: E402
    GoalSpec,
    ParsedExercise,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.ingest_statement import (  # noqa: E402
    ingest_statement,
)

_FIXTURES_DIR = _REPO_ROOT / "prototype_v3" / "tests" / "fixtures" / "acceptance"

# Models under test — per system instruction (most recent Claude family).
_MODELS: tuple[str, ...] = (
    "claude-opus-4-7",
    "claude-sonnet-4-6",
    "claude-haiku-4-5-20251001",
)

# Pricing per 1M tokens (USD), Anthropic published rates as of 2026-05-09.
# Opus 4.7 verified empirically 2026-05-08 (LT-2 fix). Sonnet/Haiku per
# Anthropic pricing page — UPDATE BEFORE RUN if rates have shifted.
_PRICING: dict[str, dict[str, float]] = {
    "claude-opus-4-7": {
        "input": 5.0, "output": 25.0, "cache_write": 6.25, "cache_read": 0.50,
    },
    "claude-sonnet-4-6": {
        "input": 3.0, "output": 15.0, "cache_write": 3.75, "cache_read": 0.30,
    },
    "claude-haiku-4-5-20251001": {
        "input": 0.80, "output": 4.0, "cache_write": 1.00, "cache_read": 0.08,
    },
}

# 8 acceptance fixtures (autosourced from disk, sorted for determinism).
_FIXTURES: tuple[str, ...] = (
    "encounter_simple",
    "free_fall_simple",
    "inclined_rough_up",
    "inclined_smooth",
    "multi_goal_simple",
    "multi_segment_friction",
    "projectile_45deg",
    "two_body_contact_flat",
)


@dataclass
class FixtureModelResult:
    """One (fixture, model) ablation result."""

    fixture_id: str
    model: str
    accuracy_overall: float  # 1.0 = exact Pydantic-equal; 0.0 = guarded
    accuracy_diff: dict[str, str] = field(default_factory=dict)  # field-path → diff summary
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_create_tokens: int = 0
    cost_usd: float = 0.0
    latency_seconds: float = 0.0
    outcome_code: str = ""
    error: str | None = None  # set when extraction failed entirely


def _estimate_cost(model: str, stats: dict[str, int]) -> float:
    p = _PRICING[model]
    return (
        stats["input"] * p["input"] / 1_000_000
        + stats["output"] * p["output"] / 1_000_000
        + stats["cache_write"] * p["cache_write"] / 1_000_000
        + stats["cache_read"] * p["cache_read"] / 1_000_000
    )


def _semantic_goal(g: GoalSpec) -> tuple[str, str, tuple[tuple[str, float], ...]]:
    """Strip cosmetic `label` from GoalSpec — keep only BFS-relevant fields."""
    return (g.id, g.quantity, tuple(sorted(g.extra_known.items())))


def _diff_parsed_exercise(
    extracted: ParsedExercise, expected: ParsedExercise
) -> tuple[float, dict[str, str]]:
    """Semantic diff — compares only fields that drive BFS behaviour.

    Skipped (cosmetic, human-display only):
      - goals[*].label  (Greek/English label string for UI)

    Returned: (accuracy in [0,1], dict of {field_path: diff_summary}).
    Score = matched / total over the 6 BFS-relevant top-level fields.
    """
    diff: dict[str, str] = {}
    matched = 0
    total = 6  # body_timelines, known, goals(semantic), interactions, relations, n3_pairs

    # 1. body_timelines — structural (phases, phase_events, segment_regimes).
    if extracted.body_timelines == expected.body_timelines:
        matched += 1
    else:
        diff["body_timelines"] = (
            f"got {len(extracted.body_timelines)} timelines, "
            f"expected {len(expected.body_timelines)} — see raw payload"
        )

    # 2. known — exact dict match (wrong values = wrong physics).
    if extracted.known == expected.known:
        matched += 1
    else:
        e_keys = set(extracted.known)
        x_keys = set(expected.known)
        missing = sorted(x_keys - e_keys)
        extra = sorted(e_keys - x_keys)
        diff_vals = sorted(
            k for k in (e_keys & x_keys) if extracted.known[k] != expected.known[k]
        )
        diff["known"] = (
            f"missing={missing[:5]} extra={extra[:5]} value_diff={diff_vals[:5]}"
        )

    # 3. goals — semantic only (id, quantity, extra_known); label IGNORED.
    e_goals = tuple(_semantic_goal(g) for g in extracted.goals)
    x_goals = tuple(_semantic_goal(g) for g in expected.goals)
    if e_goals == x_goals:
        matched += 1
    else:
        diff["goals"] = (
            f"got {len(e_goals)} goals (semantic): {e_goals[:3]} | "
            f"expected: {x_goals[:3]}"
        )

    # 4-6. Cross-body — exact (already structural, no labels).
    for fname in ("interactions", "relations", "newton_third_law_pairs"):
        e_val = getattr(extracted, fname)
        x_val = getattr(expected, fname)
        if e_val == x_val:
            matched += 1
        else:
            diff[fname] = f"got {len(e_val)} entries, expected {len(x_val)}"

    accuracy = matched / total if total else 0.0
    return accuracy, diff


def _run_single(
    fixture_id: str, model: str, statement_text: str, expected: ParsedExercise
) -> FixtureModelResult:
    """One (fixture, model) run. Builds a fresh container per model."""
    # Force model via env var (BootstrapSettings reads `LLM_MODEL`).
    os.environ["LLM_MODEL"] = model
    settings = BootstrapSettings.from_env()
    container = build_container(settings)
    adapter = container["llm_adapter"]
    if hasattr(adapter, "reset_usage"):
        adapter.reset_usage()

    result = FixtureModelResult(
        fixture_id=fixture_id, model=model, accuracy_overall=0.0,
    )

    t0 = time.perf_counter()
    try:
        ingestion = ingest_statement(
            statement_text,
            extraction_payload=None,
            container=container,
            skip_cot=False,
        )
        result.outcome_code = ingestion.outcome_code
        extracted = ingestion.path_preparation.parsed_exercise
        if extracted is None:
            result.error = f"guarded — no parsed_exercise (outcome={ingestion.outcome_code})"
            result.accuracy_overall = 0.0
        else:
            score, diff = _diff_parsed_exercise(extracted, expected)
            result.accuracy_overall = score
            result.accuracy_diff = diff
    except Exception as exc:
        result.error = f"{type(exc).__name__}: {exc}"
        result.accuracy_overall = 0.0
    result.latency_seconds = time.perf_counter() - t0

    cum = getattr(adapter, "cumulative_usage", None)
    if cum is not None:
        result.input_tokens = cum.input_tokens
        result.output_tokens = cum.output_tokens
        result.cache_read_tokens = cum.cache_read_tokens
        result.cache_create_tokens = cum.cache_create_tokens
        result.cost_usd = _estimate_cost(model, {
            "input": cum.input_tokens,
            "output": cum.output_tokens,
            "cache_write": cum.cache_create_tokens,
            "cache_read": cum.cache_read_tokens,
        })

    return result


def _load_fixture(fixture_id: str) -> tuple[str, ParsedExercise]:
    statement_path = _FIXTURES_DIR / f"{fixture_id}.statement.txt"
    parsed_path = _FIXTURES_DIR / f"{fixture_id}.parsed_exercise.json"
    statement_text = statement_path.read_text(encoding="utf-8").strip()
    expected = ParsedExercise.model_validate_json(
        parsed_path.read_text(encoding="utf-8")
    )
    return statement_text, expected


def main() -> int:
    parser = argparse.ArgumentParser(description="Decision 0.E model ablation")
    parser.add_argument("--pilot", action="store_true",
                        help="Run 1 fixture (free_fall_simple) x 3 models only")
    parser.add_argument("--output", default="ablation_results.json",
                        help="Output JSON path (default: ./ablation_results.json)")
    parser.add_argument("--fixtures", nargs="+", default=None,
                        help="Subset of fixtures to run (default: all 8)")
    args = parser.parse_args()

    fixtures = (
        ("free_fall_simple",) if args.pilot
        else tuple(args.fixtures) if args.fixtures
        else _FIXTURES
    )
    n_calls = len(fixtures) * len(_MODELS)
    print(f"Ablation: {len(fixtures)} fixtures x {len(_MODELS)} models = {n_calls} calls")
    print(f"Models: {_MODELS}")
    print(f"Output: {args.output}")
    print()

    results: list[FixtureModelResult] = []
    for fixture_id in fixtures:
        statement, expected = _load_fixture(fixture_id)
        for model in _MODELS:
            print(f"  [{fixture_id} x {model}] running...", end="", flush=True)
            r = _run_single(fixture_id, model, statement, expected)
            results.append(r)
            status = "OK" if r.error is None else f"FAIL ({r.error})"
            print(
                f" acc={r.accuracy_overall:.2f} cost=${r.cost_usd:.4f} "
                f"t={r.latency_seconds:.1f}s [{status}]"
            )

    output_path = Path(args.output)
    output_path.write_text(
        json.dumps([asdict(r) for r in results], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"\nWrote {output_path.resolve()} ({len(results)} entries)")

    # Summary table
    print("\n=== Summary ===")
    for model in _MODELS:
        model_results = [r for r in results if r.model == model]
        avg_acc = sum(r.accuracy_overall for r in model_results) / max(1, len(model_results))
        total_cost = sum(r.cost_usd for r in model_results)
        avg_latency = sum(r.latency_seconds for r in model_results) / max(1, len(model_results))
        print(
            f"  {model:30s}  acc_avg={avg_acc:.3f}  total_cost=${total_cost:.4f}  "
            f"avg_latency={avg_latency:.1f}s"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
