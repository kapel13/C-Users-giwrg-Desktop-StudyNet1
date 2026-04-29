"""
physics/ingestion/application/use_cases/generate_paths_from_live_statement.py

Teacher-side orchestrator — LIVE LLM mode.

Calls `ingest_statement` in full two-step mode (Step 1 CoT + Step 2
structured) via `container["llm_adapter"]`, then runs the BFS and composes
the stable flow result. Shares no code with the cached orchestrator beyond
the `_flow_outcome_code` / `_summary` helpers (which may live on the DTO
module as constructors).

STATUS: HEAVY SIMPLIFICATION from
    prototype_v2/llm_ingestion/application/use_cases/
      generate_teacher_paths_from_live_statement.py  (200 lines).
v3 estimated size: ~60 lines (70% reduction).

Why so much smaller than v2:
    - REMOVED `restrict_to_registered_scenarios` parameter and its ~50-line
      retry machinery (`_should_retry_without_scenario_limitation`,
      `_result_priority`, strict→relaxed retry loop). v3 has no scenario
      registry at all — every exercise is self-contained — so "restricted
      vs relaxed" is meaningless.
    - REMOVED `_extract_payload` adapter introspection (~20 lines of
      `inspect.signature` gymnastics supporting three adapter API vintages).
      v3 has exactly one adapter API: `LLMAdapter.parse_structured(messages,
      response_format)`.
    - COLLAPSED `_provider_failure_result` (~50 lines of boilerplate)
      into a ~10-line helper `_guarded_result(statement_text, error)` that
      builds the DTO from a constructor helper in physics.ingestion.
      application.dto.

v3 signature:

    def generate_paths_from_live_statement(
        statement_text: str,
        *,
        container: dict,
        discovery_config: DiscoveryConfig | None = None,
    ) -> TeacherStatementPathFlowResult

Notable removed v2 parameters: `adapter=`, `api_key=`, `model=`, `client=`,
`restrict_to_registered_scenarios=`, `max_paths=`, `max_depth=`. All of
these are now container concerns (adapter selection + discovery config).

Control flow:

    1. try:
           ingestion = ingest_statement(
               statement_text,
               extraction_payload=None,   # LIVE: force Step 2 LLM call
               container=container,
               skip_cot=False,            # LIVE: run Step 1 CoT
           )
       except Exception as exc:
           return _guarded_result(statement_text, exc)

       `ingest_statement` (see ARCHITECTURE.md §"ingest_statement use case
       — orchestration") fully encapsulates the two-step LLM pattern:
         - Step 1: queries correction_store by statement text, builds CoT
           prompt, calls llm_adapter.parse_structured → cot_reasoning.
         - Step 2: builds extraction prompt from statement + CoT output,
           calls llm_adapter.parse_structured → StatementExtraction.
         - Step 3: mapper → ParsedExercise, composes DTO.
       Corrections are injected in Step 1 only (RQ-15 resolution).

    2. path_generation_executed = (
           ingestion.path_preparation.parsed_exercise is not None
           and ingestion.path_preparation.outcome_code != "guarded"
       )

    3. path_trees: dict[str, PathTree] = generate_path_trees(
           ingestion.path_preparation.parsed_exercise,
           config=discovery_config,
       ) if path_generation_executed else {}
       — Multi-goal model: generate_path_trees runs ONE BFS per goal in
         parsed_exercise.goals, returns dict keyed by goal_id. Guarded
         outcome → empty dict.

    4. Compose outcome_code via _flow_outcome_code(...) and human-readable
       summary via _summary(...) — same helpers as the cached orchestrator.

    5. return TeacherStatementPathFlowResult(
           contract_version="teacher_statement_path_flow.v2",
           outcome_code=...,
           summary=...,
           path_generation_executed=path_generation_executed,
           ingestion=ingestion,
           path_trees=path_trees,           # dict[goal_id, PathTree] from generate_path_trees
       )

Relationship to generate_paths_from_statement:
    The live and cached orchestrators do NOT call each other — each is a
    thin wrapper over `ingest_statement(...)` + `generate_path_trees(...)`
    + a shared flow-composition step. The only difference is how
    ingest_statement is invoked:
        live   : extraction_payload=None, skip_cot=False
        cached : extraction_payload=<json>, skip_cot=True
    This keeps each use case readable on its own and avoids the v2 pattern
    where "live" secretly called the cached flow twice (once strict, once
    relaxed).

Failure handling:
    Any exception raised inside `ingest_statement` (LLM provider failure,
    Pydantic validation failure on the Step 2 parse, correction_store I/O
    failure) → `_guarded_result` returns a well-formed
    `TeacherStatementPathFlowResult` with `outcome_code="guarded"`, a
    single `IngestionIssue(code="llm_provider_failure", severity="error",
    field="llm_provider", message=str(exc))`, and `path_generation_executed
    =False`. The CLI logs the issue and exits cleanly without a traceback.

Import changes (v2 → v3):
    OpenAIStatementExtractionAdapter       → LLMAdapter (via container)
    _extract_payload (adapter introspect)  → REMOVED
    _should_retry_without_scenario_lim     → REMOVED (no registry)
    _result_priority                       → REMOVED (no strict/relaxed)
    _provider_failure_result (50 lines)    → _guarded_result (~10 lines)
    generate_teacher_paths_from_statement  → NOT called (no delegation)
    ingest_exercise_statement              → ingest_statement (direct call)
    generate_teacher_paths                 → generate_path_trees (returns dict)
    teacher_paths: PathTreeGenerationResult → path_trees: dict[str, PathTree]

See ARCHITECTURE.md §"Application layer — ingestion orchestrators" and
§RQ-8 for the LLMAdapter / container wiring, §RQ-15 for correction
injection timing, §RQ-16 for the tiered retry escalation, and
§"Multi-goal exercises" for the multi-goal flow.
"""
