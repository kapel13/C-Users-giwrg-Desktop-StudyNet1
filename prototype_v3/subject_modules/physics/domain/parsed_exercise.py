"""
physics/domain/parsed_exercise.py

Central data model for the physics exercise pipeline.
Output of the LLM ingestion, input to the BFS solver.

Classes:
  SegmentRegime         — regime tags for one segment (from_phase → to_phase)
  BodyTimeline          — per-body phase structure (phases, events, regimes)
  InteractionSpec       — LLM-extracted cross-body positional/temporal interaction
  RelationSpec          — cross-body equality constraint; produced by mapper (same_x,
                          same_y, same_dt) OR emitted directly by LLM (same_ax, same_as)
  NewtonThirdLawPair    — cross-body Newton 3rd law action/reaction pair, LLM-extracted;
                          input to newton_third_law_linking_rules and
                          composite_system_newton_rules in interaction_rules.py
  ParsedExercise        — top-level exercise model (Pydantic, used as response_format)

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
  "same_x"   — positional encounter/overtake (from InteractionSpec, via mapper)
  "same_y"   — positional encounter/overtake (from InteractionSpec, via mapper)
  "same_dt"  — shared flight time (from InteractionSpec.shared_time_from, via mapper)
  "same_ax"  — shared horizontal acceleration (LLM-emitted directly, not via mapper)
  "same_as"  — shared slope acceleration on inclined plane (LLM-emitted directly)

See ARCHITECTURE.md §ParsedExercise and §interaction_rules.py for full spec.
"""
