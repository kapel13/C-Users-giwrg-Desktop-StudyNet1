"""
Physics statement ingestion use case.

MOVED FROM: prototype_v2/llm_ingestion/application/use_cases/ingest_exercise_statement.py
RENAMED:    ingest_exercise_statement → ingest_statement
CHANGES:    Heavy rewrite — see "v2 → v3 logic deltas" below.

Responsibilities (v3):
  1. Step 1 — Chain-of-thought LLM call (skipped in cached mode).
     Inject keyword-matched correction examples from physics correction store.
  2. Step 2 — structured-output LLM call → StatementExtraction (raw JSON).
  3. Stage 1 (Pydantic) — automatic via parse_structured / model_validate_json.
  4. Run mappers.to_parsed_exercise(extraction) → ParsedExercise with
     `relations` populated (InteractionSpec → RelationSpec where applicable).
  5. Stage 2 — validate_parsed_exercise(parsed) cross-reference checks.
     On error: tiered retry escalation (RQ-16) up to max_validation_retries.
     On Stage-2 retry success, auto-harvest the (wrong, correct) pair into
     correction_store with source="auto_harvest".
  6. Stage 3 — check_solve_preconditions(parsed) → PreconditionReport.
     Per-goal reachability + warnings; aggregate _classify_outcome →
     "ready" | "needs_review" | "weak" | "fallback".
  7. Compose TeacherStatementIngestionResult (contract v2).

Outcome codes (multi-goal aware — see ARCHITECTURE.md Stage 3 outcome list):
  ready          → all goals reachable, no warnings
  needs_review   → all goals reachable, but soft warnings present
                   (e.g. empty_rule_set, collision_out_of_scope_v3)
  weak           → reserved (forward-compat; no Stage 3 path emits it
                   in v3.0 multi-goal mode)
  fallback       → at least one goal unreachable; BFS still runs for
                   every goal, partial PathTrees may surface the gap
  guarded        → Stage 1/2 unrecoverable failure, or LLM provider error;
                   produced upstream by _guarded_result(), not by
                   _classify_outcome

v2 → v3 logic deltas (NOT just imports):
  - REMOVED scenario lookup (no SCENARIOS registry, no scenario_id field
    on the result schema). Every exercise is described directly by the LLM
    via ParsedExercise.body_timelines.
  - REMOVED ExerciseDefinition construction. Replaced by ParsedExercise
    Pydantic-validated model from physics.domain.parsed_exercise.
  - REMOVED single-unknown construction. v3 carries goals: list[GoalSpec]
    on ParsedExercise; the orchestrator (generate_path_trees) consumes the
    full list. Multi-question Greek high-school exercises are first-class.
  - ADDED two-step LLM calling (Step 1 CoT + Step 2 structured) with
    correction injection at Step 1 only (RQ-15).
  - ADDED tiered Stage-2 retry escalation (RQ-16): Step 2-only retry on
    surface errors; Step 1 re-run with structural_feedback on the final
    attempt for CoT-level structural mistakes.
  - ADDED auto-harvest of (wrong, correct) extraction pairs after a
    successful Stage-2 retry; persisted in physics correction_store.

Imports (v2 → v3):
  from prototype_v3.subject_modules.physics.ingestion.engine.response_parser     import ...
  from prototype_v3.subject_modules.physics.ingestion.engine.scoped_quantity_builder import ...
  from prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry import ...
  from prototype_v3.subject_modules.physics.ingestion.engine.mappers             import to_parsed_exercise
  from prototype_v3.subject_modules.physics.ingestion.engine.prompt_builder      import build_cot_prompt, build_extraction_prompt
  from prototype_v3.subject_modules.physics.ingestion.correction_store           import PhysicsCorrectionStore
  from prototype_v3.subject_modules.physics.domain.parsed_exercise               import ParsedExercise, validate_parsed_exercise, check_solve_preconditions
  from prototype_v3.shared_kernel.domain.quantity_ref                            import QuantityRef
  from prototype_v3.llm_core.llm_adapter                                         import LLMAdapter

See ARCHITECTURE.md §"ingest_statement use case — orchestration" for the
full pseudocode, §"Validation strategy" for the four-stage spec, §RQ-15
for correction injection timing, and §RQ-16 for the tiered retry
escalation.
"""
