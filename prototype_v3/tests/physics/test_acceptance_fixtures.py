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
    """Convert exercise.known render-string keys into a typed SolverState.

    PR-13e: smart-givens preloading injects regime constants (ax=0, ay=-g
    for free_flight; etc.) and phase-event constants (vy=0 at apex; Δy=0
    across same_level) into the segment's initial state. Explicit givens
    from `exercise.known` always win on collision.
    """
    from prototype_v3.subject_modules.physics.ingestion.engine.givens_preloader import (
        preload_constants,
    )

    explicit = {QuantityRef.from_render(render_key): value for render_key, value in exercise.known.items()}
    implied = preload_constants(exercise)
    # Merge: explicit always wins on collision (defensive — implied set
    # should not duplicate explicit keys, but if it does, exercise.known
    # is the authoritative source).
    merged: dict[QuantityRef, float] = {}
    merged.update(implied)
    merged.update(explicit)
    implied_keys = frozenset(implied.keys() - explicit.keys())
    return SolverState(quantities=merged, implied_keys=implied_keys)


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


# M2 gate gaps (post-PR-13e):
#
# `encounter_simple` is **out-of-scope for v3.0** — solving requires
# simultaneous-equation reasoning (y_A(t) = y_B(t) → t), which the
# forward-propagation BFS cannot perform without dedicated encounter rules.
# Documented in plan-deviations PR-13.
#
# Closed by PR-13c (eager dedup): `projectile_45deg.{β,γ}`, `two_body_contact_flat.{α,β}`.
# Closed by PR-13d (goal-relevance pruning): `multi_segment_friction.alpha`.
# Closed by PR-13e (smart-givens preloading): `projectile_45deg.alpha` —
# regime/event constants moved out of BFS steps into the segment's initial
# state, dropping the chain depth from 16 to ~9.
_KNOWN_M2_GAPS: set[tuple[str, str]] = {
    ("encounter_simple", "alpha"),  # 2-unknown system — out of scope v3.0
}


@pytest.mark.parametrize(("fixture_id", "goal_id"), _all_goal_cases())
def test_acceptance_fixture_bfs_finds_path(fixture_id: str, goal_id: str) -> None:
    """M2 gate — for each goal of each acceptance fixture, BFS finds ≥ 1 path.

    Single remaining gap (encounter_simple.alpha) is out-of-scope v3.0.
    """
    if (fixture_id, goal_id) in _KNOWN_M2_GAPS:
        pytest.xfail(f"Known M2 gap: {fixture_id}/{goal_id} — see _KNOWN_M2_GAPS comment.")

    # PR-18: route the M2 acceptance gate through the production
    # `generate_path_trees` use case. The pre-PR-18 inline orchestration
    # (manual `_build_initial_state` + `discover_paths` per goal) was
    # the de-facto reference impl; PR-18 productized it. Routing the
    # gate through production code prevents drift between the two.
    from prototype_v3.path_discovery.application.use_cases.generate_path_trees import (
        generate_path_trees,
    )

    exercise = _load_exercise(fixture_id)
    # max_paths=400 + max_depth=15 give complex fixtures BFS headroom.
    # PR-13c eager dedup bounds the queue to one entry per unique rule
    # subset, so `max_queue_size` is no longer a parameter.
    cfg = DiscoveryConfig(max_paths=400, max_depth=15)
    trees = generate_path_trees(exercise, cfg)
    tree = trees[goal_id]
    goal = next(g for g in exercise.goals if g.id == goal_id)

    assert len(tree.paths) >= 1, (
        f"Fixture {fixture_id!r} goal {goal_id!r} ({goal.quantity}): BFS produced 0 paths."
    )
