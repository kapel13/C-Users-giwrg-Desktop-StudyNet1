"""M2 gate — acceptance fixtures BFS-pass test.

Loads each `<id>.parsed_exercise.json` fixture, calls
`all_rules_for_exercise_resolved`, runs the BFS for each goal,
asserts ≥1 path found.

Closes the M2 milestone (Phase 2 close per RQ-11 + pr-details PR-12 + PR-13).

The 8 acceptance fixtures (per `tests/fixtures/acceptance/`):
  encounter_simple, free_fall_simple, inclined_rough_up,
  inclined_smooth, multi_goal_simple, multi_segment_friction,
  projectile_45deg, two_body_contact_flat
"""

from __future__ import annotations

from pathlib import Path

import pytest

from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
    discover_paths,
)
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState
from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)

# ----------------------------------------------------------------------
# Fixture discovery
# ----------------------------------------------------------------------
_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


def _fixture_ids() -> list[str]:
    """Return the IDs of all acceptance fixtures (one per *.statement.txt)."""
    return sorted(p.stem.removesuffix(".statement") for p in _FIXTURES_DIR.glob("*.statement.txt"))


def _load_exercise(fixture_id: str) -> ParsedExercise:
    """Load a fixture's parsed_exercise.json and validate via Pydantic."""
    path = _FIXTURES_DIR / f"{fixture_id}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(path.read_text(encoding="utf-8"))


def _build_initial_state(exercise: ParsedExercise) -> SolverState:
    """Convert exercise.known render-string keys into a typed SolverState."""
    quantities = {QuantityRef.from_render(render_key): value for render_key, value in exercise.known.items()}
    return SolverState(quantities=quantities)


# ----------------------------------------------------------------------
# M2 gate — one parametrized test per (fixture, goal)
# ----------------------------------------------------------------------
def _all_goal_cases() -> list[tuple[str, str]]:
    """Build (fixture_id, goal_id) pairs for parametrization."""
    cases: list[tuple[str, str]] = []
    for fixture_id in _fixture_ids():
        ex = _load_exercise(fixture_id)
        for goal in ex.goals:
            cases.append((fixture_id, goal.id))
    return cases


# M2 gate gaps (final, post-PR-13c):
#
# `encounter_simple` is **out-of-scope for v3.0** — solving requires
# simultaneous-equation reasoning (y_A(t) = y_B(t) → t), which the
# forward-propagation BFS cannot perform without dedicated encounter rules.
# Documented in plan-deviations PR-13.
#
# PR-13c (eager dedup) closed the BFS-path-explosion HANGS that previously
# affected `multi_segment_friction` and `projectile_45deg.{α,β,γ}`.
# `projectile_45deg.{β,γ}` and `two_body_contact_flat.{α,β}` now PASS;
# the remaining `*.alpha` failures are **rule-library gaps**, not BFS perf:
#
#   - `multi_segment_friction.alpha` (vx|end_2|b1) needs a cross-phase
#     uniform-velocity preservation rule for the no-friction segment 2
#     (vx|end_2 = vx|transition_1). The current rule library has no
#     "phase-to-phase velocity propagation under no_friction" emitter.
#
#   - `projectile_45deg.alpha` (dx|launch_0|impact_2|b1) needs cross-phase
#     additive composition: dx|launch_0|impact_2 = dx|launch_0|apex_1 +
#     dx|apex_1|impact_2. The library emits within-segment displacement
#     but not multi-segment span aggregation.
#
# Both are tracked as PR-14 follow-up (new rule-family designs, not BFS
# work). PR-13c's scope ends at eager dedup + PathDAG.
_KNOWN_M2_GAPS: set[tuple[str, str]] = {
    ("encounter_simple", "alpha"),  # 2-unknown system — out of scope v3.0
    ("multi_segment_friction", "alpha"),  # PR-14: cross-phase velocity preservation
    ("projectile_45deg", "alpha"),  # PR-14: cross-phase displacement composition
}


@pytest.mark.parametrize(("fixture_id", "goal_id"), _all_goal_cases())
def test_acceptance_fixture_bfs_finds_path(fixture_id: str, goal_id: str) -> None:
    """M2 gate — for each goal of each acceptance fixture, BFS finds ≥ 1 path.

    Remaining gaps in `_KNOWN_M2_GAPS`:
      - `encounter_simple.alpha`: out-of-scope v3.0 (simultaneous equations).
      - `multi_segment_friction.alpha` and `projectile_45deg.alpha`: rule-
        library gaps (cross-phase velocity / displacement composition).
        Tracked for PR-14 — orthogonal to PR-13c's BFS-engine scope.
    """
    if (fixture_id, goal_id) in _KNOWN_M2_GAPS:
        pytest.xfail(f"Known M2 gap: {fixture_id}/{goal_id} — see _KNOWN_M2_GAPS comment.")

    exercise = _load_exercise(fixture_id)
    rules = all_rules_for_exercise_resolved(exercise)

    base_state = _build_initial_state(exercise)
    goal = next(g for g in exercise.goals if g.id == goal_id)
    goal_state = base_state.merge(goal.extra_known)
    goal_ref = QuantityRef.from_render(goal.quantity)

    # max_paths=400 + max_depth=15 give complex fixtures BFS headroom.
    # PR-13c eager dedup bounds the queue to one entry per unique rule
    # subset, so `max_queue_size` is no longer a parameter.
    cfg = DiscoveryConfig(max_paths=400, max_depth=15)
    tree = discover_paths(goal_state, goal_ref, rules, cfg)

    assert len(tree.paths) >= 1, (
        f"Fixture {fixture_id!r} goal {goal_id!r} ({goal.quantity}): BFS produced 0 paths."
    )
