"""path_discovery/application/use_cases/generate_path_trees.py — multi-goal
BFS orchestrator (PR-18).

Per ARCHITECTURE.md §RQ-7 + §RQ-3 + §"Smart-givens preloading" + §"Multi-
goal exercises" + pr-details PR-18.

Public API
----------
generate_path_trees(exercise, config=None) -> dict[str, PathTree]
    Multi-goal orchestrator. For each `GoalSpec` in `exercise.goals`,
    runs an independent BFS from the shared base state plus the goal's
    `extra_known` overlay, against the full rule library for the
    exercise. Returns a dict keyed by `GoalSpec.id`.

    Shared computation (paid once per exercise):
      - `all_rules_for_exercise_resolved(exercise)` → tuple[RuleVariant]
      - `_build_initial_state(exercise)` → SolverState (with smart-givens
        preloading from regime tags + phase events; see ARCHITECTURE.md
        §"Smart-givens preloading post-PR-13e")

    Per-goal exploration (paid once per goal):
      - `base_state.merge(goal.extra_known)` for the goal-specific state
      - `QuantityRef.from_render(goal.quantity)` for the goal target
      - `discover_paths(goal_state, goal_ref, rules, config)` for the BFS

_build_initial_state(exercise) -> SolverState
    Build the shared base SolverState from `exercise.known` plus the
    smart-givens implied constants (regime + phase-event preloading via
    `givens_preloader.preload_constants`). Annotates `implied_keys` so
    downstream consumers (matcher, Stage 2) can distinguish facts the
    student would write as derivation steps from facts they treat as
    auxiliary givens. Spec-driven signature: takes whole `ParsedExercise`,
    not just `known: dict` — this matches ARCHITECTURE.md §"Smart-givens
    preloading" pseudocode (the dict-only signature in pr-details PR-18 §3
    pre-dates the smart-givens design and is superseded; see plan-deviations
    PR-18).

Subject-agnostic invariant
--------------------------
This use case lives in `path_discovery/` BUT imports physics types
(`ParsedExercise`, `all_rules_for_exercise_resolved`, `preload_constants`).
This is the **wiring layer** between the physics ingestion side and the
subject-agnostic BFS engine. Per ARCHITECTURE.md design goal #1 + plan-
deviations PR-18, the «no physics imports under path_discovery/» rule is
narrowed by Guard 1 to `path_discovery/engines/` + `path_discovery/domain/`
— NOT to `application/use_cases/`. The BFS engine itself (`discover_paths`)
remains 100% subject-agnostic; this orchestrator wires the physics side
into it.

Spec sources:
  ARCHITECTURE.md §RQ-7 (orchestration pseudocode, lines 4175-4202)
  ARCHITECTURE.md §RQ-3 (initial-state conversion, lines 4061-4082)
  ARCHITECTURE.md §"Smart-givens preloading post-PR-13e" (lines 491-633)
  ARCHITECTURE.md §"Multi-goal exercises" (lines 4654+)
  pr-details.md PR-18 (lines 1408-1453)
"""

from __future__ import annotations

from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
    discover_paths,
)
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState
from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)
from prototype_v3.subject_modules.physics.ingestion.engine.givens_preloader import (
    preload_constants,
)


def _build_initial_state(exercise: ParsedExercise) -> SolverState:
    """Build the shared base SolverState for an exercise.

    Two-tier construction per ARCHITECTURE.md §"Smart-givens preloading":
      1. EXPLICIT givens — every key in `exercise.known` is parsed via
         `QuantityRef.from_render` and inserted at face value.
      2. IMPLIED givens — `givens_preloader.preload_constants(exercise)`
         derives regime constants (e.g. `ax=0, ay=-g` for `free_flight`
         segments) and phase-event constants (`vy=0` at apex, `Δy=0`
         across `same_level`) and returns them as a `dict[QuantityRef, float]`.

    Merge policy: explicit ALWAYS wins on key collision. The implied
    dict's keys minus the explicit dict's keys form the `implied_keys`
    annotation on the returned `SolverState`. The matcher (Layer 4-5)
    reads `implied_keys` to give differentiated feedback for «omitted
    explicit given» (student error) vs «omitted implied given» (no error
    — student treats it as auxiliary background by design).

    Lives in this file rather than in `physics/` because the resulting
    `SolverState` is a `shared_kernel` type and the construction is pure
    conversion logic. Co-locating with the orchestrator avoids a tiny
    helper module.
    """
    explicit = {QuantityRef.from_render(render_key): value for render_key, value in exercise.known.items()}
    implied = preload_constants(exercise)

    merged: dict[QuantityRef, float] = {}
    merged.update(implied)  # implied first
    merged.update(explicit)  # explicit overrides on collision

    # `implied_keys` ⊆ implied.keys() but NOT containing any explicit
    # keys (defensive — explicit always wins). If a quantity appears in
    # both implied and explicit, it counts as explicit; the entry is
    # not annotated as implied.
    implied_keys = frozenset(implied.keys() - explicit.keys())

    return SolverState(quantities=merged, implied_keys=implied_keys)


def generate_path_trees(
    exercise: ParsedExercise,
    config: DiscoveryConfig | None = None,
) -> dict[str, PathTree]:
    """Multi-goal BFS orchestrator. See module docstring §Public API.

    Why one BFS per goal, independent (not linear-chained):
      Linear dependency between goals would be physics-wrong — sub-question
      β may be solvable via a path that does NOT go through α's answer
      (e.g. mechanical conservation directly from launch state, no need
      to derive intermediate `vy` first). Forcing α-then-β would silently
      lose Path 2. Per goal, BFS sees only `(known ∪ goal.extra_known,
      goal.quantity, rules)`. No cross-goal threading.

    Why shared computation at the rule-library and base-state level:
      `all_rules_for_exercise_resolved(exercise)` is the expensive step;
      it depends on body_timelines + regimes + force-index unions
      across goals. The rule set is identical for every per-goal BFS.
      Same for the base SolverState. Per-goal BFS is pure-Python
      milliseconds.
    """
    rules = all_rules_for_exercise_resolved(exercise)
    base_state = _build_initial_state(exercise)

    trees: dict[str, PathTree] = {}
    for goal in exercise.goals:
        goal_state = base_state.merge(goal.extra_known)
        goal_ref = QuantityRef.from_render(goal.quantity)
        trees[goal.id] = discover_paths(goal_state, goal_ref, rules, config)
    return trees


__all__ = ["generate_path_trees"]
