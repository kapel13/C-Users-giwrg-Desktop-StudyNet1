"""
BFS-based path discovery engine — subject-agnostic numerical solver.

STATUS: REWRITTEN in prototype_v3 (RQ-2 — subject-agnostic input
contract, no in-loop family filter).

MOVED FROM: prototype_v2/path_discovery/engine/discovery_engine.py

Algorithm (carried over from v2 verbatim except for the two changes below):
  Breadth-first search over the state space of known quantities.
  - Start: SolverState passed in by caller (no exercise.initial_state())
  - Expand: try each RuleVariant whose needs are all in current state
  - Goal: state.has(goal: QuantityRef)
  - Dedup: derivation-fingerprint based, activates lazily when queue
           exceeds max_queue_size
  - Limits: DiscoveryConfig(max_depth=10, max_paths=200,
            max_queue_size=500_000)
  - Numerical guards: try/except (ArithmeticError, ValueError);
    is_finite_number(produced_value) check

v3 changes vs v2 (RQ-2):

1. **Subject-agnostic input contract.** Function signature changes
   from `discover_paths(exercise, rules, config)` to
   `discover_paths(initial_state, goal, rules, config)`:

       def discover_paths(
           initial_state: SolverState,
           goal: QuantityRef,
           rules: tuple[RuleVariant, ...],
           config: DiscoveryConfig | None = None,
       ) -> PathTree:
           ...
           if state.has(goal):
               # found a path
               ...

   The caller (`generate_path_trees` use case) handles all
   ParsedExercise → primitives conversion: `_build_initial_state(...)`
   and `QuantityRef.from_render(goal_spec.quantity)`. The BFS engine
   itself stays single-goal — invoked once per GoalSpec; the
   orchestrator collects results into `dict[goal_id, PathTree]`.

2. **Removal of the `active_rule_families` filter inside the rule
   expansion loop.** v2 had `if active_rule_families and rule.family
   not in active_rule_families: continue` inside the loop. In v3,
   rule activation is resolved per-segment upstream by
   `regime_rule_registry.resolve_segment_rule_families()` and
   `skill_rules.all_rules_for_exercise()` BEFORE the rules tuple
   reaches the BFS. The BFS fires every rule whose `needs` are
   satisfied — no in-loop family check.

   This is the engine-level half of design goal #4 (per-segment rule
   gating). Together with the upstream half it eliminates the v2
   correctness bug where `no_friction` on segment 1 globally excluded
   friction families even from segment 2.

PathTree output (v3 additions):
  - `tags` field on PathStep: copied verbatim from rule.tags;
    propagation is unconditional (v3.0 emits tags=()).
  - `paths_saturated` flag on PathTree: True when len(paths) ==
    max_paths AND queue was non-empty at exit (matcher uses this to
    decide whether "step not in tree" is a real negative or a
    truncation).

Subject-agnosticism (CI-enforced via test_import_graph.py Guard 1):
  This engine knows NOTHING about physics. It receives:
    - SolverState (shared_kernel)
    - QuantityRef (shared_kernel)
    - tuple[RuleVariant, ...] (shared_kernel) — already segment-scoped
      and family-filtered by the caller
    - DiscoveryConfig (co-located in this module per RQ-12)
  No physics import. A future math module supplies its own RuleVariants.

See ARCHITECTURE.md §`path_discovery/engines/numerical_bfs/` for the
full spec, including RQ-2 signature change, lazy dedup, cycle
detection via derivation fingerprint, and the symbolic engine
placeholder.

Key imports (v3):
  RuleVariant, SolverState, QuantityRef ← shared_kernel.domain
  is_finite_number                       ← physics.engine.validators
                                           (12-line `math.isfinite`
                                           wrapper, not a physics dep)
  math.isfinite
"""
