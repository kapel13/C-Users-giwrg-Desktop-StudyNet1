"""
physics/ingestion/application/use_cases/generate_paths_from_statement.py

Teacher-side orchestrator — CACHED / FIXTURE mode.

Takes a statement text plus an already-extracted LLM JSON payload and runs
the deterministic downstream flow (ingestion → BFS → path tree → composed
result). No LLM call is made; this is the entry point used by the test
suite and by any caller that already has a cached extraction.

STATUS: MODIFIED PORT from
    prototype_v2/llm_ingestion/application/use_cases/
      generate_teacher_paths_from_statement.py  (90 lines).
v3 estimated size: ~85 lines.

Renamed from `generate_teacher_paths_from_statement` (v2) to drop the
redundant "teacher_" prefix — v3 has an explicit "student side is separate"
convention, so every use case here is already teacher-side by location.

v3 signature:

    def generate_paths_from_statement(
        statement_text: str,
        extraction_payload: str,
        *,
        container: dict,
        discovery_config: DiscoveryConfig | None = None,
    ) -> TeacherStatementPathFlowResult

Arguments:
    statement_text      The original Greek statement. Carried through for
                        diagnostics/issues attribution.
    extraction_payload  Pre-computed LLM JSON string (fixture or cached).
                        Fed directly into the structured parse step.
    container           From bootstrap.build_container(). Supplies
                        llm_adapter (unused here — see below — but required
                        by the shared `ingest_statement` signature) and
                        correction_store.
    discovery_config    Optional DiscoveryConfig override for BFS
                        (max_depth, max_paths, max_total_states — see
                        path_discovery/engines/numerical_bfs/discovery_engine.py;
                        max_queue_size was dropped in PR-13c). Default
                        comes from the container.

Control flow:

    1. ingestion = ingest_statement(
           statement_text,
           extraction_payload=extraction_payload,
           container=container,
           skip_cot=True,          # CACHED path: Step 1 CoT is skipped
       )
       — `skip_cot=True` bypasses the Step 1 free-text CoT LLM call and
         feeds `extraction_payload` directly into the Step 2 structured
         parser (which in cached mode is just `StatementExtraction.
         model_validate_json(extraction_payload)` — no LLM call either).
         Per decision record: cached mode is deterministic and test-
         friendly, so it pays zero LLM cost. Consistency validation of
         fixture ↔ statement is a separate offline tool, not part of
         the hot path.

    2. path_generation_executed = (
           ingestion.path_preparation.parsed_exercise is not None
           and ingestion.path_preparation.outcome_code != "guarded"
       )

    3. path_trees: dict[str, PathTree] = generate_path_trees(
           ingestion.path_preparation.parsed_exercise,
           config=discovery_config,
       ) if path_generation_executed else {}
       — generate_path_trees runs ONE BFS per goal in
         parsed_exercise.goals (multi-goal model — see ARCHITECTURE.md
         §"Multi-goal exercises" and §RQ-7). Returns dict keyed by goal_id.
         When path_generation_executed is False (guarded outcome), an empty
         dict is returned; downstream consumers check len(path_trees) > 0
         before per-goal iteration.

    4. Compose outcome_code via _flow_outcome_code(...) and human-readable
       summary via _summary(...). Both helpers are copied from v2 and
       unchanged in logic — they embody the
       "teacher_statement_path_flow.v2" contract (bumped from v1 in the
       multi-goal migration: see ARCHITECTURE.md §"Multi-goal exercises"
       and the DTO change table for the full delta).

    5. return TeacherStatementPathFlowResult(
           contract_version="teacher_statement_path_flow.v2",
           outcome_code=...,
           summary=...,
           path_generation_executed=path_generation_executed,
           ingestion=ingestion,
           path_trees=path_trees,           # dict[goal_id, PathTree] from generate_path_trees
       )

Outcome-code state machine (multi-goal aware, see ARCHITECTURE.md Stage 3):
    ready          all goals reachable, no warnings; ≥1 path per goal in
                   path_trees[goal.id].paths.
    needs_review   all goals reachable, but soft warnings present
                   (e.g. empty_rule_set, collision_out_of_scope_v3).
                   path_trees populated; teacher UI shows the review banner.
    weak           reserved (no Stage 3 path emits it in v3.0 multi-goal mode).
    fallback       at least one goal unreachable (per_goal_outcome contains
                   "fallback" entries). path_trees still populated for every
                   goal; unreachable goals get empty PathTree(paths=()).
    guarded        Stage 1/2 unrecoverable failure; BFS not executed;
                   path_trees={}. path_generation_executed=False.

Import changes (v2 → v3):
    ingest_exercise_statement              → ingest_statement
    generate_teacher_paths                 → generate_path_trees (returns dict)
    ExerciseDefinition-typed prepared_*    → ParsedExercise-typed parsed_exercise
    teacher_paths: PathTreeGenerationResult → path_trees: dict[str, PathTree]
    max_paths, max_depth kwargs            → single DiscoveryConfig kwarg

See ARCHITECTURE.md §"Application layer — ingestion orchestrators" for the
full orchestrator spec and the cached vs live mode distinction; §"Multi-goal
exercises" for the per-goal flow rationale; §RQ-7 for the
generate_path_trees pseudocode.
"""
