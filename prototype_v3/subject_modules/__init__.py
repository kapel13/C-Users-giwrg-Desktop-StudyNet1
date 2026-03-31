"""
subject_modules — Self-contained subject domain bounded contexts.

Each subject module is fully self-contained:
  domain/     rules, scenarios, quantities (subject-specific knowledge)
  engine/     validators, selectors (subject-specific utilities)
  ingestion/  LLM parsing pipeline (subject-specific prompts + parsers)

Subjects:
  physics/    Greek high school physics (kinematics, dynamics, projectiles)
  math/       Placeholder for future math subject

Dependency rule:
  Subject modules may import from shared_kernel.
  Subject modules must NOT import from other subject modules.
  Subject modules must NOT import from path_discovery or llm_core.
  (The application/use_cases layers in ingestion/ may import from llm_core
   and path_discovery as they are orchestration layers, not domain layers.)
"""
