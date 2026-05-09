"""CLI tool — generate_path_trees (PR-22).

Per pr-details PR-22 + ARCHITECTURE.md §"Multi-goal exercises" + §"Application
layer — ingestion orchestrators".

Cached mode (test/fixture path):
  python -m prototype_v3.interfaces.cli.generate_path_trees \
      --statement-file fixture.statement.txt \
      --extraction-file fixture.parsed_exercise.json \
      --output-file out.json

Live mode (real LLM, cost):
  python -m prototype_v3.interfaces.cli.generate_path_trees \
      --statement-file new.statement.txt \
      --output-file out.json

Optional flags:
  --diagnostic-report   Print extra outcome / per-goal blocking-fields info.
  --config-max-paths N  Override DiscoveryConfig.max_paths.
  --report-usage        Print cumulative LLM usage stats (PR-21 observability).

Exit codes:
  0  — success (output JSON written, regardless of outcome_code)
  2  — input file missing / unreadable
  3  — orchestration crashed (programmer error bubbled up)
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from prototype_v3.bootstrap.container import build_container
from prototype_v3.bootstrap.settings import BootstrapSettings
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_live_statement import (
    generate_paths_from_live_statement,
)
from prototype_v3.subject_modules.physics.ingestion.application.use_cases.generate_paths_from_statement import (
    generate_paths_from_statement,
)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="generate_path_trees",
        description="Generate per-goal PathTrees from a statement (cached or live mode).",
    )
    p.add_argument("--statement-file", required=True, type=Path)
    p.add_argument(
        "--extraction-file",
        type=Path,
        default=None,
        help="If set, runs cached mode (zero LLM calls). Else runs live LLM mode.",
    )
    p.add_argument("--output-file", required=True, type=Path)
    p.add_argument("--diagnostic-report", action="store_true")
    p.add_argument("--config-max-paths", type=int, default=None)
    p.add_argument("--report-usage", action="store_true")
    return p.parse_args(argv)


def _make_json_safe(obj: Any) -> Any:
    """Recursively convert dataclass-derived dicts to JSON-safe shapes.

    `dataclasses.asdict` preserves `frozenset` / `set` (not JSON-safe) and
    nested QuantityRef objects. Convert sets → sorted lists; for any object
    with `.render()` (QuantityRef), call it.
    """
    if isinstance(obj, (frozenset, set)):
        return sorted(_make_json_safe(x) for x in obj)
    if isinstance(obj, dict):
        return {str(k): _make_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_make_json_safe(x) for x in obj]
    if hasattr(obj, "render") and callable(obj.render):
        return obj.render()
    return obj


def _serialize_path_trees(path_trees: dict) -> dict[str, Any]:
    """Serialize dict[goal_id, PathTree] to JSON-safe dict."""
    return {goal_id: _make_json_safe(asdict(tree)) for goal_id, tree in path_trees.items()}


def _print_summary(result: Any) -> None:
    print(f"outcome={result.outcome_code}")
    print(f"summary={result.summary}")
    if result.path_trees:
        for goal_id, tree in result.path_trees.items():
            print(f"  {goal_id}: {len(tree.paths)} path(s)")


def _print_diagnostic(result: Any) -> None:
    print("--- diagnostic report ---")
    pp = result.ingestion.path_preparation
    if pp.blocking_fields:
        print(f"blocking_fields: {dict(pp.blocking_fields)}")
    if pp.warning_codes:
        print(f"warning_codes: {list(pp.warning_codes)}")
    if result.ingestion.issues:
        for issue in result.ingestion.issues:
            print(f"  [{issue.severity}] {issue.code}: {issue.message}")


def _print_usage(container: dict) -> None:
    adapter = container.get("llm_adapter")
    if adapter is None or getattr(adapter, "cumulative_usage", None) is None:
        return
    cum = adapter.cumulative_usage
    print("--- usage ---")
    print(f"  input_tokens={cum.input_tokens}")
    print(f"  output_tokens={cum.output_tokens}")
    print(f"  cache_read_tokens={cum.cache_read_tokens}")
    print(f"  cache_create_tokens={cum.cache_create_tokens}")
    print(f"  cache_hit_rate={cum.cache_hit_rate:.2%}")


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    if not args.statement_file.exists():
        print(f"ERROR: statement file not found: {args.statement_file}", file=sys.stderr)
        return 2
    statement_text = args.statement_file.read_text(encoding="utf-8")

    cached_mode = args.extraction_file is not None
    if cached_mode and not args.extraction_file.exists():
        print(f"ERROR: extraction file not found: {args.extraction_file}", file=sys.stderr)
        return 2

    # PR-C2 finding 3.5: wrap orchestration in try/except so programmer
    # errors (e.g., a bug bubbling up from path discovery) exit with code
    # 3 instead of an uncaught traceback. Distinct from exit 2 (input
    # file missing) so CI / shell scripts can distinguish.
    try:
        discovery_config = (
            DiscoveryConfig(max_paths=args.config_max_paths) if args.config_max_paths is not None else None
        )

        settings = BootstrapSettings.from_env()
        container = build_container(settings)

        if cached_mode:
            extraction_payload = args.extraction_file.read_text(encoding="utf-8")
            result = generate_paths_from_statement(
                statement_text=statement_text,
                extraction_payload=extraction_payload,
                container=container,
                discovery_config=discovery_config,
            )
        else:
            result = generate_paths_from_live_statement(
                statement_text=statement_text,
                container=container,
                discovery_config=discovery_config,
            )

        out_payload = {
            "contract_version": result.contract_version,
            "outcome_code": result.outcome_code,
            "summary": result.summary,
            "path_generation_executed": result.path_generation_executed,
            "path_trees": _serialize_path_trees(result.path_trees),
        }
        args.output_file.parent.mkdir(parents=True, exist_ok=True)
        args.output_file.write_text(json.dumps(out_payload, indent=2, ensure_ascii=False), encoding="utf-8")

        _print_summary(result)
        if args.diagnostic_report:
            _print_diagnostic(result)
        if args.report_usage:
            _print_usage(container)
    except Exception as exc:
        print(
            f"ERROR: orchestration crashed — {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        # Re-raise as traceback to stderr for debug visibility, but exit 3
        # so wrappers can distinguish programmer-error from input-error.
        import traceback
        traceback.print_exc(file=sys.stderr)
        return 3

    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
