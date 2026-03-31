"""
subject_modules/physics — Greek high school physics domain.

STATUS: domain/ and engine/ are unchanged from prototype_v2.
        ingestion/ is NEW (moved from prototype_v2/llm_ingestion/).

Structure:
  domain/      Physics laws, scenarios, quantity helpers
               All law files return tuple[RuleVariant, ...] where
               RuleVariant is now imported from shared_kernel.

  engine/      Physics-specific utilities (rule_selector, validators,
               target_resolution)

  ingestion/   Physics-specific LLM parsing pipeline.
               MOVED FROM prototype_v2/llm_ingestion/ (physics-specific parts).
               Generic LLM infra (OpenAI adapter) is in llm_core/.
"""
