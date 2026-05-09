"""
physics/ingestion — Physics-specific LLM statement parsing pipeline.

NEW LOCATION in v3.
MOVED FROM: prototype_v2/llm_ingestion/ (physics-specific parts only).

Rationale:
  The physics ingestion pipeline is domain knowledge, not generic infra.
  It knows about: phase events, regime tags, Greek terminology, scoped
  quantities (state/segment/global/body_constant), and scenario resolution.
  This knowledge belongs inside the physics subject module.

Structure:
  engine/
    prompt_builder.py           Build structured extraction prompt (Greek terms,
                                examples, allowed events/regimes, corrections)
    response_parser.py          Parse LLM JSON → StatementExtraction dataclass
    regime_rule_registry.py     Map regime tags → rule families for dynamic scenarios
    scoped_quantity_builder.py  Map JSON quantity → QuantityRef (canonicalization)
    mappers.py                  StatementExtraction → ExerciseContext

  application/
    dto.py                      TeacherStatementIngestionResult and related DTOs
    use_cases/
      ingest_statement.py       Main ingestion use case (JSON → ExerciseDefinition)
      generate_paths_from_statement.py       Full teacher flow (statement → paths)
      generate_paths_from_live_statement.py  Live (real OpenAI) variant

Depends on:
  llm_core.anthropic_adapter       (for live API calls — v3.0 production)
  physics.ingestion.correction_store  (for few-shot corrections — PR-C2:
                                       generic llm_core.correction_store
                                       deleted, this module is canonical)
  physics.domain.*                 (for scenario resolution, QuantityRef building)
  path_discovery.application.*     (for teacher path generation)
  shared_kernel.*                  (for QuantityRef, contracts)
"""
