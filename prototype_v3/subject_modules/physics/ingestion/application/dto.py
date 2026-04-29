"""
physics/ingestion/application/dto.py

Application-layer DTOs for the physics teacher-side ingestion pipeline.

STATUS: MODIFIED PORT from prototype_v2/llm_ingestion/application/dto.py
  v2: 135 lines, 8 dataclasses.
  v3: ~110 lines, 8 dataclasses
        (ExerciseCandidate removed; StatementGoalHint added for multi-goal).

v3 dataclasses (all @dataclass(frozen=True)):

    IngestionIssue(code, severity, field, message)
        One warning/error surfaced by the ingestion pipeline. Direct port —
        error reporting contract unchanged from v2.

    StatementSymbolHint(raw_symbol, normalized_symbol, role, recognized,
                       numeric_value=None, unit="")
        One extracted or normalized symbol hint (e.g. "v₀" → "vm|launch_0|b1",
        role="given"|"goal_target"|"extra_known", numeric_value=20.0,
        unit="m/s"). Used by the prompt_builder for correction-example
        lookup and by the CLI for human-readable reporting.

    StatementScenarioHint(raw_scenario_id, body_count=1, phase_count=0)
        Bare metadata about the recognized exercise shape. SLIMMED from v2:
        - REMOVED `resolved_scenario_id` — no scenario registry in v3.
        - REMOVED `used_registered_shape` — every exercise is parsed from
          scratch; no registered shapes to fall back on.
        - REMOVED `regime_segments_used` — regime segments are mandatory in
          v3 (they live on `ParsedExercise.body_timelines[i].segment_regimes`)
          rather than an optional hint.

    StatementGoalHint(id, label, quantity_hint, extra_known_hints=())
        ADDED in v3 for multi-goal support. Per-goal projection of
        ParsedExercise.goals[i] = GoalSpec for use in the snapshot:
        - id              — matches GoalSpec.id (e.g. "alpha", "beta")
        - label           — Greek free-form summary from GoalSpec.label
        - quantity_hint   — StatementSymbolHint of the goal's target
                            (role="goal_target", normalized to QuantityRef
                            render string)
        - extra_known_hints: tuple[StatementSymbolHint, ...] —
                            one hint per GoalSpec.extra_known entry, with
                            role="extra_known". Empty tuple for the typical
                            case where the goal does not override shared known.
        See ARCHITECTURE.md §"Multi-goal exercises" for the rationale.

    StatementExtractionSnapshot(scenario, givens=(), goals=(),
                                phase_events=(), regime_segments=(),
                                cot_reasoning="")
        Wrapped extraction snapshot exposed for diagnostics/debugging. v3
        changes vs v2:
        - REPLACED `goal: StatementSymbolHint | None` (singular) →
          `goals: tuple[StatementGoalHint, ...]`. Multi-goal support; one
          entry per sub-question. Single-question exercises produce a
          one-element tuple. Wire-breaking rename → contract bump v1 → v2.
        - `phase_events: tuple[PhysicsEvent, ...]` — typed via
          physics.domain.events.PhysicsEvent (APEX, GROUND_IMPACT,
          SAME_LEVEL — see ARCHITECTURE.md `events.py` spec; HORIZ_LAUNCH
          and FREE_FALL_DROP were removed, see §"v2 Reference Notes —
          Why HORIZ_LAUNCH and FREE_FALL_DROP are not in PhysicsEvent").
        - `regime_segments: tuple[SegmentRegime, ...]` — first-class
          tuple of ParsedExercise SegmentRegime records.
        - REMOVED `regime_derived_families: tuple[str, ...]` — v2 computed
          a global family-resolution list (root cause of the per-segment
          gating bug). v3 resolves per-segment inside
          skill_rules.all_physics_rules and is NOT exposed on the DTO.
        - ADDED `cot_reasoning: str = ""` — Step 1 free-text LLM reasoning,
          kept for debugging (an empty PathTree often correlates with a
          subtle CoT misreading of the statement). Empty in cached/fixture
          mode where Step 1 is skipped.

    PathPreparation(outcome_code, summary, parsed_exercise=None,
                    blocking_fields=(), warning_codes=())
        Downstream path-preparation metadata. v3 changes:
        - REMOVED `prepared_context: ExerciseContext` — ExerciseContext does
          not exist in v3 (exercises are self-contained; no context wrapper).
        - RENAMED `prepared_exercise: ExerciseDefinition` → `parsed_exercise:
          ParsedExercise` (see physics.domain.parsed_exercise).
        - REMOVED `scoped_path_used: bool` — v3 always uses scoped quantities.
        - `blocking_fields` is keyed by goal_id under the multi-goal model
          (per Stage 3 PreconditionReport.blocking_fields). Single-goal
          fixtures still produce a one-key dict.
        `outcome_code`: "ready" | "needs_review" | "weak" | "fallback" |
        "guarded" (see ARCHITECTURE.md Stage 3 outcome list).
        Property: `has_parsed_exercise` (was `has_prepared_exercise`).

    TeacherStatementIngestionResult(contract_version, outcome_code, summary,
                                   statement_text, extraction_snapshot,
                                   path_preparation,
                                   raw_extraction_payload="", issues=())
        Stable application contract for ingestion. v3 changes:
        - REMOVED `exercise_candidate: ExerciseCandidate` field (and the
          ExerciseCandidate dataclass itself). v3 has hard-fail semantics —
          either the pipeline yields a valid `ParsedExercise` on
          `path_preparation.parsed_exercise` or it emits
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
                                  path_trees)
        Stable application contract for the full ingestion → paths flow.
        v3 changes:
        - RENAMED `teacher_paths: PathTreeGenerationResult` (singular) →
          `path_trees: dict[str, PathTree]` keyed by goal_id. One PathTree
          per sub-question goal. Single-question exercises produce a
          one-key dict. Wire-breaking → contract bumps to v2:
          "teacher_statement_path_flow.v2".
        Properties unchanged: `is_usable`, `requires_review`,
        `has_parsed_exercise`. New property `goal_ids: tuple[str, ...]`
        returns sorted goal ids from path_trees.keys() for UI iteration.

Import changes (v2 → v3):
    ExerciseDefinition                       → REMOVED (replaced by ParsedExercise)
    ExerciseContext                          → REMOVED (no context wrapper in v3)
    ParsedExercise                           ← physics.domain.parsed_exercise
    GoalSpec                                 ← physics.domain.parsed_exercise (new)
    PhysicsEvent, SegmentRegime              ← physics.domain (events, parsed_exercise)
    PathTree                                 ← path_discovery.domain.path_tree

See ARCHITECTURE.md §"Application layer — ingestion orchestrators" for the
full DTO spec and v2 → v3 mapping table; §"Multi-goal exercises" for the
multi-goal rationale and per-goal data flow.
"""
