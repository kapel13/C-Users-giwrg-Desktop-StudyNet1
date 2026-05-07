"""Phase 0 BFS diagnostic spike — A′ collapse-factor measurement.

Per Decision 0.B of unified implementation plan
(reviews/findings/2026-05-04-findings-plus-bfs-implementation-plan.md §3).

Purpose: empirically measure how many `frozenset(contributing_rules)`-distinct
cores exist among the paths the current BFS produces, for each saturating
acceptance fixture. The ratio `total_paths / unique_cores` is the collapse
factor that A′ at-finalization dedup will achieve.

This is a THROWAWAY script. Run once, append results to the BFS spot-check
as Phase 0 amendment, then delete (or git-rm) this file.

CAVEATS (per user feedback 2026-05-07):
  - Sample size is small (n=8 fixtures, 4 saturating). Results are
    indicative of the CURRENT fixture set's behaviour, NOT predictive
    of all future fixtures.
  - Collapse factor is exercise-structure-dependent: more givens reduce
    orphan space (lower collapse); more goals x bodies x regime tags
    expand the rule library (higher collapse). Future fixtures may land
    elsewhere on the spectrum.
  - The decision criterion is whether A′-alone unblocks the CURRENT
    saturating fixtures, not whether it solves the general problem.
    Higher cap (Option D), Stage 2 reintroduction (Option B), or library
    audit (Option C) remain available as future-proofing.

Usage:
    python -m prototype_v3.scripts.spike_collapse_factor
"""

from __future__ import annotations

import json
from pathlib import Path

from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
    generate_path_trees,
)
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise

_FIXTURES_DIR = (
    Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "acceptance"
)

_ACCEPTANCE_MAX_PATHS = 2000

# All 8 acceptance fixtures (saturating + converging) for full picture.
_ALL_FIXTURES = [
    # Saturating (the 4 that hit cap=2000 today):
    "free_fall_simple",
    "multi_goal_simple",
    "projectile_45deg",
    "two_body_contact_flat",
    # Converging (sanity counterparts):
    "inclined_smooth",
    "inclined_rough_up",
    "multi_segment_friction",
    "encounter_simple",
]

_SATURATING = {
    "free_fall_simple",
    "multi_goal_simple",
    "projectile_45deg",
    "two_body_contact_flat",
}


def _load_exercise(fixture_id: str) -> ParsedExercise:
    p = _FIXTURES_DIR / f"{fixture_id}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(p.read_text(encoding="utf-8"))


def _structural_metadata(exercise: ParsedExercise) -> dict[str, int]:
    """Compute per-fixture structural metrics (correlate with collapse factor)."""
    n_bodies = len(exercise.body_timelines)
    n_phases = sum(len(b.phases) for b in exercise.body_timelines)
    n_goals = len(exercise.goals)
    n_known = len(exercise.known)
    n_regime_tags = sum(
        len(s.tags) for b in exercise.body_timelines for s in b.segment_regimes
    )
    n_phase_events = sum(len(b.phase_events) for b in exercise.body_timelines)
    n_interactions = len(exercise.interactions)
    return {
        "bodies": n_bodies,
        "phases": n_phases,
        "goals": n_goals,
        "known": n_known,
        "regime_tags": n_regime_tags,
        "phase_events": n_phase_events,
        "interactions": n_interactions,
    }


def _measure_fixture(fixture_id: str) -> list[dict]:
    """Return a per-goal row of measurements for `fixture_id`."""
    exercise = _load_exercise(fixture_id)
    structural = _structural_metadata(exercise)
    trees = generate_path_trees(
        exercise, config=DiscoveryConfig(max_paths=_ACCEPTANCE_MAX_PATHS)
    )
    rows: list[dict] = []
    for goal_id, tree in trees.items():
        paths = tree.paths
        total = len(paths)
        if total == 0:
            unique_cores = 0
            collapse_factor = 0.0
            cap_utilization = 0.0
        else:
            unique_cores = len(
                {frozenset(p.dag.contributing_rules) for p in paths if p.dag.rules}
            )
            collapse_factor = total / max(unique_cores, 1)
            cap_utilization = unique_cores / 20_000  # vs proposed cap=20_000
        rows.append(
            {
                "fixture": fixture_id,
                "goal_id": goal_id,
                "saturating": fixture_id in _SATURATING,
                "saturated_today": tree.paths_saturated,
                "total_paths": total,
                "unique_cores": unique_cores,
                "collapse_factor": round(collapse_factor, 1),
                "cap_utilization_at_20k": round(cap_utilization, 4),
                **structural,
            }
        )
    return rows


def _format_row(r: dict) -> str:
    sat_marker = "[S]" if r["saturating"] else "[c]"
    sat_today = "SAT" if r["saturated_today"] else "ok "
    return (
        f"  {sat_marker} {r['fixture']:<24} {r['goal_id']:<12} "
        f"[{sat_today}] "
        f"total={r['total_paths']:>4} "
        f"cores={r['unique_cores']:>4} "
        f"collapse={r['collapse_factor']:>6}x "
        f"cap_util={r['cap_utilization_at_20k']*100:>5.2f}%"
    )


def main() -> None:
    print("=" * 100)
    print("Phase 0 BFS diagnostic spike -- A-prime collapse-factor measurement")
    print("Date:", "2026-05-07")
    print("Cap:", _ACCEPTANCE_MAX_PATHS, "(current acceptance suite default)")
    print("Proposed A-prime cap (cloud-first):", 20_000)
    print("=" * 100)

    all_rows: list[dict] = []
    for fixture_id in _ALL_FIXTURES:
        print(f"\nMeasuring {fixture_id}...")
        rows = _measure_fixture(fixture_id)
        all_rows.extend(rows)

    print("\n" + "=" * 100)
    print("RESULTS — per goal (saturating fixtures first):")
    print("=" * 100)
    saturating_rows = [r for r in all_rows if r["saturating"]]
    converging_rows = [r for r in all_rows if not r["saturating"]]

    print("\nSATURATING (4 fixtures):")
    for r in saturating_rows:
        print(_format_row(r))

    print("\nCONVERGING (4 fixtures, sanity counterparts):")
    for r in converging_rows:
        print(_format_row(r))

    # Aggregate stats — RESTRICTED to actually-saturated goals (the
    # ship-blocker subset). Non-saturated goals have collapse=1.0x by
    # construction (each path IS its own core when there's no orphan
    # permutation pressure), which would falsely lower the aggregate.
    truly_saturated_rows = [r for r in all_rows if r["saturated_today"]]
    sat_collapses = [r["collapse_factor"] for r in truly_saturated_rows]
    if sat_collapses:
        print("\n" + "=" * 100)
        print("AGGREGATE -- TRULY-SATURATED goals (ship-blockers):")
        print(f"  count:                {len(truly_saturated_rows)} goals")
        print(f"  min collapse factor:  {min(sat_collapses):>6.1f}x")
        print(f"  max collapse factor:  {max(sat_collapses):>6.1f}x")
        print(f"  mean collapse factor: {sum(sat_collapses) / len(sat_collapses):>6.1f}x")
        max_cores = max(r["unique_cores"] for r in truly_saturated_rows)
        print(f"  max unique_cores:     {max_cores:>6} (vs cap=20_000)")
        print(f"  cap utilization:      {max_cores / 20_000 * 100:>6.4f}% at proposed A-prime cap")
        headroom = 20_000 / max(max_cores, 1)
        print(f"  headroom factor:      {headroom:>6.1f}x at proposed A-prime cap")

    # Decision tree per Decision 0.B
    print("\n" + "=" * 100)
    print("DECISION 0.B — A′ collapse-factor hypothesis verdict:")
    print("=" * 100)
    if not sat_collapses:
        print("  ⚠️  No saturating-fixture data captured. Spike inconclusive.")
    elif min(sat_collapses) > 10:
        print("  [PASS] collapse_factor > 10x ON ALL SATURATING FIXTURES.")
        print("     A-prime alone is empirically validated for the current fixture set.")
        print("     Proceed with Sprint 3 PR-BFS-1 + PR-DAG-1 design as planned.")
        print("     cap=20_000 has substantial headroom (cap utilization < 1%).")
    elif min(sat_collapses) > 2:
        print("  [WARN] collapse_factor 2-10x -- A-prime helps significantly but not uniformly.")
        print("     Ship A-prime alone with cap=20_000 (cloud has the budget); revisit if")
        print("     any fixture exceeds 20k unique cores in future expansion.")
    else:
        print("  [PIVOT] PIVOT SIGNAL -- collapse_factor < 2x on at least one fixture.")
        print("     Genuine strategy diversity dominates. A-prime alone is NOT sufficient.")
        print("     Reconsider Sprint 3 design: raise cap, or re-introduce Stage 2 (B),")
        print("     or escalate to Option C library audit.")

    print("\n" + "=" * 100)
    print("CAVEATS:")
    print("=" * 100)
    print("  1. n=8 fixtures (4 saturating). Statistically thin.")
    print("  2. Results are indicative of CURRENT fixture set, NOT predictive of all")
    print("     future fixtures. Collapse factor is exercise-structure-dependent.")
    print("  3. Future fixtures may land elsewhere on the spectrum. Higher cap, ")
    print("     Stage 2 reintroduction, or library audit remain v3.x options.")
    print("  4. The decision criterion is whether A′-alone unblocks the CURRENT")
    print("     ship-blockers (the 4 saturating fixtures), not the general problem.")

    # Save machine-readable JSON for the spot-check addendum
    out_path = Path(__file__).resolve().parent / "spike_collapse_factor_results.json"
    out_path.write_text(json.dumps(all_rows, indent=2), encoding="utf-8")
    print(f"\nMachine-readable results: {out_path}")


if __name__ == "__main__":
    main()
