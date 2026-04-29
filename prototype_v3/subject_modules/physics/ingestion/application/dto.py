"""
physics/ingestion/application/dto.py

Application-layer DTOs for the physics teacher-side ingestion pipeline.

STATUS: MODIFIED PORT from prototype_v2/llm_ingestion/application/dto.py
  v2: 135 lines, 8 dataclasses.
  v3: ~90 lines, 7 dataclasses (ExerciseCandidate removed).

v3 dataclasses (all @dataclass(frozen=True)):

    IngestionIssue(code, severity, field, message)
        One warning/error surfaced by the ingestion pipeline. Direct port —
        error reporting contract unchanged from v2.

    StatementSymbolHint(raw_symbol, normalized_symbol, role, recognized,
                       numeric_value=None, unit="")
        One extracted or normalized symbol hint (e.g. "v₀" → "vm_p0_body1",
        role="given"|"goal", numeric_value=20.0, unit="m/s"). Used by the
        prompt_builder for correction-example lookup and by the CLI for
        human-readable reporting.

    StatementScenarioHint(raw_scenario_id, body_count=1, phase_count=0)
        Bare metadata about the recognized exercise shape. SLIMMED from v2:
        - REMOVED `resolved_scenario_id` — no scenario registry in v3.
        - REMOVED `used_registered_shape` — every exercise is parsed from
          scratch; no registered shapes to fall back on.
        - REMOVED `regime_segments_used` — regime segments are mandatory in
          v3 (they live on `ParsedExercise.bodies[i].timeline.segment_regimes`)
          rather than an optional hint.

    StatementExtractionSnapshot(scenario, givens=(), goal=None,
                                phase_events=(), regime_segments=(),
                                cot_reasoning="")
        Wrapped extraction snapshot exposed for diagnostics/debugging. v3
        changes vs v2:
        - `phase_events: tuple[PhysicsEvent, ...]` — now typed via
          physics.domain.events.PhysicsEvent (APEX, GROUND_IMPACT, etc.),
          not bare tuples as in v2.
        - `regime_segments: tuple[SegmentRegime, ...]` — now a first-class
          tuple of ParsedExercise.SegmentRegime records.
        - REMOVED `regime_derived_families: tuple[str, ...]` — v2 computed a
          global family-resolution list (root cause of the per-segment
          gating bug). In v3 this happens per-segment inside
          skill_rules.all_physics_rules and is NOT exposed on the DTO.
        - ADDED `cot_reasoning: str = ""` — the free-text reasoning the LLM
          produced in Step 1 of the two-step ingestion call. Kept on the
          snapshot for debugging (when the solver finds no path, the CoT
          often reveals an LLM misreading of the statement). Empty in
          cached/fixture mode where Step 1 is skipped (see `skip_cot` on
          ingest_statement).

    PathPreparation(outcome_code, summary, parsed_exercise=None,
                    blocking_fields=(), warning_codes=())
        Downstream path-preparation metadata. v3 changes:
        - REMOVED `prepared_context: ExerciseContext` — ExerciseContext does
          not exist in v3 (exercises are self-contained; no context wrapper).
        - RENAMED `prepared_exercise: ExerciseDefinition` → `parsed_exercise:
          ParsedExercise` (see physics.domain.parsed_exercise).
        - REMOVED `scoped_path_used: bool` — v3 always uses scoped quantities.
        `outcome_code`: "ready" | "guarded" | "fallback".
        Property: `has_parsed_exercise` (was `has_prepared_exercise`).

    TeacherStatementIngestionResult(contract_version, outcome_code, summary,
                                   statement_text, extraction_snapshot,
                                   path_preparation,
                                   raw_extraction_payload="", issues=())
        Stable application contract for ingestion. v3 changes:
        - REMOVED `exercise_candidate: ExerciseCandidate` field (and the
          ExerciseCandidate dataclass itself). Per CD-resolved decision: v3
          has hard-fail semantics — either the pipeline yields a valid
          `ParsedExercise` on `path_preparation.parsed_exercise` or it emits
          `IngestionIssue(severity="error")` entries on `issues`. The v2
          half-ready `ExerciseCandidate` path was rarely useful and leaked
          LLM error states into downstream code.
        - `contract_version` is "teacher_statement_ingestion.v2" — the
          ParsedExercise.unknown → goals: list[GoalSpec] schema migration
          and the StatementExtractionSnapshot.goal (singular) → goals
          (tuple) reshape are wire-breaking field renames, so the contract
          bumps from v1 to v2. ExerciseCandidate was removed in the same
          cycle; consumers read parsed_exercise + goals directly.
        Properties preserved: `is_usable`, `requires_review`,
        `path_generation_ready`.

    TeacherStatementPathFlowResult(contract_version, outcome_code, summary,
                                  path_generation_executed, ingestion,
                                  teacher_paths)
        Stable application contract for the full ingestion → paths flow.
        `teacher_paths: PathTreeGenerationResult` (was
        `TeacherPathGenerationResult` — renamed in path_discovery/application
        /dto.py as part of the v3 rename to path_tree terminology).
        Properties unchanged: `is_usable`, `requires_review`,
        `has_parsed_exercise`.

Import changes (v2 → v3):
    ExerciseDefinition                       → REMOVED (replaced by ParsedExercise)
    ExerciseContext                          → REMOVED (no context wrapper in v3)
    ParsedExercise                           ← physics.domain.parsed_exercise
    PhysicsEvent, SegmentRegime              ← physics.domain (events, parsed_exercise)
    PathTreeGenerationResult                 ← path_discovery.application.dto

See ARCHITECTURE.md §"Application layer — ingestion orchestrators" for the
full DTO spec and the mapping between v2 and v3 concepts.
"""
