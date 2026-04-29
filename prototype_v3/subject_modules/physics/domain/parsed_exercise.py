"""
physics/domain/parsed_exercise.py

Central data model for the physics exercise pipeline.
Output of the LLM ingestion, input to the BFS solver.

Classes:
  SegmentRegime         — regime tags for one segment (from_phase → to_phase)
  BodyTimeline          — per-body phase structure (phases, events, regimes)
  InteractionSpec       — LLM-extracted cross-body positional/temporal interaction
  RelationSpec          — cross-body equality constraint; produced by mapper (same_x,
                          same_y, same_dt) OR emitted directly by LLM (same_ax, same_as,
                          same_vm, same_phi)
  NewtonThirdLawPair    — cross-body Newton 3rd law action/reaction pair, LLM-extracted;
                          input to newton_third_law_linking_rules and
                          composite_system_newton_rules in interaction_rules.py
  GoalSpec              — one sub-question of an exercise (id, label, quantity,
                          extra_known); ParsedExercise carries list[GoalSpec] so a
                          single LLM extraction supports multi-question statements
                          (Greek high-school α / β / γ / ... pattern)
  ParsedExercise        — top-level exercise model (Pydantic, used as response_format)

Multi-goal model (commit cdbc7e9):
  - There is NO singular `unknown` field on ParsedExercise. Multi-question
    exercises are the norm in Greek high school; a single LLM extraction
    produces ONE ParsedExercise (shared body_timelines + known) plus
    list[GoalSpec] (one entry per α / β / γ / ... sub-question).
  - The orchestrator (generate_path_trees) runs ONE BFS per goal, returning
    dict[goal_id, PathTree]. The BFS engine itself stays single-goal — it is
    invoked once per GoalSpec.
  - Per-goal extra_known overlays the shared known dict for parameter-variation
    sub-questions (α: μ=0.3, β: μ=0.5). Stage 2 emits goal_extra_known_overrides_known
    when the per-goal value collides with a shared known key (intentional
    override flagged for review).

NewtonThirdLawPair design notes:
  - Declares that force F_{ia} of body_a and force F_{ib} of body_b are action/reaction
    of the same physical interaction over the specified segment.
  - The solver uses this to emit two generators (see interaction_rules.py):
      1. Component-wise sign-flip linking:  F_a_axis = -F_b_axis  (and reverse)
      2. Composite system Newton equation: Σ_external = Σm · a_common
         (only when a same_ax / same_as RelationSpec also connects the same pair)
  - No 'role' field on forces — interaction status is implied by membership in a pair.
  - Cross-frame pairs (inclined body ↔ flat body) raise ConfigurationError (v3.0 limit).

RelationSpec kind values:
  "same_x"    — positional encounter/overtake (from InteractionSpec, via mapper)
  "same_y"    — positional encounter/overtake (from InteractionSpec, via mapper)
  "same_dt"   — shared flight time (from InteractionSpec.shared_time_from, via mapper)
  "same_ax"   — shared horizontal acceleration (LLM-emitted directly, not via mapper)
  "same_as"   — shared slope acceleration on inclined plane (LLM-emitted directly)
  "same_vm"   — shared speed at phase (LLM-emitted directly)
  "same_phi"  — shared incline angle, body-unique inclined segment (LLM-emitted)

GoalSpec field semantics:
  id          — lowercase ASCII identifier ([a-z][a-z0-9_]*); stable, used as
                dict key in path_trees and acceptance fixtures
                (e.g. "alpha", "beta", "gamma", "q1")
  label       — Greek free-form text summary for UI display
                (e.g. "ταχύτητα στην πρόσκρουση"); never parsed
  quantity    — QuantityRef.render() of this goal's target
                (e.g. "vy|impact_1|b1")
  extra_known — per-goal additions/overrides to the shared known
                (default {}; collisions flagged in Stage 2)

validate_structure invariants (multi-goal additions):
  • Rule 5 — every QuantityRef render in known, in every goal.quantity, and in
    every goal.extra_known key parses cleanly
  • Rule 10 — N3 force_index_a appears in known ∪ goals[*].quantity ∪
    goals[*].extra_known.keys() (force is referenced somewhere)
  • Rule 11 — goals is non-empty; every goal.id is unique within the list
  • Rule 12 — every goal.id matches the lowercase ASCII identifier regex

See ARCHITECTURE.md §"Core Data Structures" → ParsedExercise / GoalSpec, and
§"Multi-goal exercises" for the full spec including the orchestrator,
validation, fixture, and matcher contract.
"""
