"""
Physics statement ingestion prompt builder.

MOVED FROM: prototype_v2/llm_ingestion/engine/prompt_builder.py
CHANGES:
  - Import correction_store from llm_core instead of llm_ingestion.
  - Two-step LLM calling (CoT + structured extraction).
  - ParsedExercise format (BodyTimeline, per-body phases, no scenario_id).
  - New canonical symbols for energy/work (Ek, Ug, Em, W_gravity, etc.).
  - dx / vx signed-component discipline (dx = x_end - x_start).
  - Inclined plane identification + coordinate system conventions.
  - Newton 3rd law pair extraction rules (NEW).
  - same_ax / same_as RelationSpec extraction rules (NEW).
  - Force index assignment conventions for interaction forces (NEW).

Responsibilities:
  Build a strict prompt for extracting physical structure from a teacher
  statement. The prompt instructs the LLM to return JSON only — no solving,
  no formula selection.

Physics-specific content in this prompt:
  - Allowed events: launch, apex, impact, same_level_return, encounter, ...
  - Allowed regime tags: free_flight, constant_acceleration, rough_surface,
    inclined_plane, sliding_down, sliding_up, moving_right, moving_left, ...
  - Scope kinds: global, body_constant, state, segment
  - Greek school terminology instructions
  - Symbol conventions (vy vs vm, dx vs x, fx vs fnx, Ek vs K, etc.)
  - dx/vx signed-component rules: dx = x_end - x_start (signed difference)
  - Cross-body interaction extraction:
      * NewtonThirdLawPair: when statement has contact/rope/tension between bodies
        ("σώμα σπρώχνει σώμα", "νήμα συνδέει", "σώματα σε επαφή", ...)
        Emit one pair per interacting body pair per segment.
      * RelationSpec(kind=same_ax): when bodies move together / share acceleration
        ("κινούνται μαζί", "με κοινή επιτάχυνση", ...)
        Required alongside N3 pair for composite system Newton to activate.
      * Force index convention: external forces get index 1, interaction/contact
        forces get index 2 (or 1 if it is the body's only force).
  - 9+ worked examples covering all main scenario types
  - Few-shot corrections from correction_store

Import changes (v2 → v3):
  # v2
  from prototype_v2.llm_ingestion.engine.correction_store import ...
  from prototype_v2.subject_modules.physics.domain.scenario import SCENARIOS
  # v3
  from prototype_v3.llm_core.correction_store import ...
  from prototype_v3.subject_modules.physics.domain.scenario import SCENARIOS

See ARCHITECTURE.md §prompt_builder.py for the full prompt content spec,
including the canonical-symbol reference and all v3 extraction rules.
"""
