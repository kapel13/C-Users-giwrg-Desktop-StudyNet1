"""
Physics statement ingestion prompt builder.

MOVED FROM: prototype_v2/llm_ingestion/engine/prompt_builder.py
CHANGES: Import correction_store from llm_core instead of llm_ingestion.

Responsibilities:
  Build a strict prompt for extracting physical structure from a teacher
  statement. The prompt instructs the LLM to return JSON only — no solving,
  no formula selection.

Physics-specific content in this prompt:
  - Allowed events: launch, apex, impact, same_level_return, encounter, ...
  - Allowed regime tags: free_flight, constant_acceleration, rough_surface, ...
  - Scope kinds: global, body_constant, state, segment
  - Greek school terminology instructions
  - Symbol conventions (vy vs vm, dx vs x, fx vs fnx, ...)
  - 9 worked examples covering all main scenario types
  - Few-shot corrections from correction_store

Import changes (v2 → v3):
  # v2
  from prototype_v2.llm_ingestion.engine.correction_store import ...
  from prototype_v2.subject_modules.physics.domain.scenario import SCENARIOS
  # v3
  from prototype_v3.llm_core.correction_store import ...
  from prototype_v3.subject_modules.physics.domain.scenario import SCENARIOS
"""
