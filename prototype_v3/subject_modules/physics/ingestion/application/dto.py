"""
DTOs for the physics statement ingestion pipeline.

MOVED FROM: prototype_v2/llm_ingestion/application/dto.py
CHANGES: Import fixes only.

Contains:
  IngestionIssue                   (code, severity, field, message)
  StatementSymbolHint              symbol recognition metadata
  StatementScenarioHint            scenario resolution tracking
  StatementExtractionSnapshot      wrapped extraction with givens, goal, phases
  ExerciseCandidate                candidate with missing/unresolved fields
  PathPreparation                  downstream metadata (outcome_code, exercise)
  TeacherStatementIngestionResult  stable ingestion result contract
  TeacherStatementPathFlowResult   combined ingestion + path generation result
"""
