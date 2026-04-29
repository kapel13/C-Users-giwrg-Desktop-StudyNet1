"""
physics/ingestion/engine/mappers.py

STATUS: REWRITTEN in prototype_v3 (no scenario_id resolution; new
RelationSpec mapping for the 7 canonical kinds).

MOVED FROM: prototype_v2/llm_ingestion/engine/mappers.py.

What is REMOVED from v2:
  - All `scenario_id` lookup logic — v3 has no scenario registry on
    the solve path. ParsedExercise is self-contained.
  - `build_dynamic_scenario_def()` — not needed; ScenarioDef is
    organizational only (RQ-14).

What is in v3:
  to_parsed_exercise(extraction: ParsedExercise) -> ParsedExercise
    Receives the LLM-produced ParsedExercise (with `interactions`
    populated, `relations` empty), returns a fully resolved
    ParsedExercise with `relations` populated.

  Responsibilities:
    1. Convert each InteractionSpec → one or more RelationSpec:
       - encounter / overtake with axes=["x"] → same_x
       - encounter / overtake with axes=["y"] → same_y
       - encounter / overtake with shared_time_from set → same_dt
       - collision → OUT OF SCOPE for v3.0 (silent drop; Stage 3 will
         emit `collision_out_of_scope_v3` warning)
    2. Merge LLM-emitted same_ax / same_as / same_vm / same_phi
       RelationSpecs into exercise.relations (validate but do not
       transform).
       - same_phi: validate that each referenced body has exactly one
         inclined segment (Stage 2 enforces via
         `same_phi_requires_unique_incline`); the
         phase_a/phase_b/end_phase_* fields on the incoming spec are
         ignored.
    3. Pass newton_third_law_pairs through unchanged (validate only).
    4. Run QuantityRef construction from string keys in `known`, in
       every `goal.quantity`, and in every `goal.extra_known` key,
       via scoped_quantity_builder.

  No implicit inference of same_dt — only when shared_time_from is
  explicitly set by the LLM.

Mapper outputs:
  exercise.relations now contains:
    - the encounter-derived spec (same_x / same_y / same_dt) per
      InteractionSpec
    - any directly LLM-emitted same_ax / same_as / same_vm / same_phi

The mapper does NOT touch newton_third_law_pairs beyond validation.
N3 pairs go straight into `interaction_rules.newton_third_law_linking_rules`.

See ARCHITECTURE.md §`mappers.py` for the full algorithm and the
collision out-of-scope handling (OQ-2 / CD-5).

Import changes (v2 → v3):
  Path moved from llm_ingestion/ to physics/ingestion/engine/.
  ParsedExercise, RelationSpec, InteractionSpec, NewtonThirdLawPair
                  ← physics.domain.parsed_exercise
  QuantityRef    ← shared_kernel.domain.quantity_ref
"""
