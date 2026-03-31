"""
Physics statement ingestion use case.

MOVED FROM: prototype_v2/llm_ingestion/application/use_cases/ingest_exercise_statement.py
RENAMED:    ingest_exercise_statement → ingest_statement
CHANGES:    Import fixes only. Logic unchanged.

Responsibilities:
  1. Parse the LLM JSON payload (response_parser)
  2. Validate symbols against _KNOWN_SYMBOLS
  3. Build QuantityRef for each given and goal (scoped_quantity_builder)
  4. Resolve scenario (registered or dynamic via regime_rule_registry)
  5. Construct ExerciseDefinition with full validation
  6. Return TeacherStatementIngestionResult with outcome code

Outcome codes:
  ready    → ExerciseDefinition constructed, all fields resolved
  weak     → constructed but some fields unresolved/guessed
  fallback → only candidate hints, no full exercise
  guarded  → construction failed (invalid symbols, unknown scenario, etc.)

Import changes (v2 → v3):
  from prototype_v3.subject_modules.physics.ingestion.engine.response_parser import ...
  from prototype_v3.subject_modules.physics.ingestion.engine.scoped_quantity_builder import ...
  from prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry import ...
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
"""
