"""
DTOs and outcome codes for teacher path generation results.

STATUS: MODIFIED PORT from prototype_v2.
SOURCE: prototype_v2/path_discovery/application/dto.py

v3 changes (multi-goal migration, commit cdbc7e9):
  - The result DTO carries `path_trees: dict[str, PathTree]` (keyed by
    goal_id) instead of a single PathTree. One tree per GoalSpec from
    ParsedExercise.goals; see ARCHITECTURE.md §"Multi-goal exercises"
    and the DTO change table in §"Application layer — ingestion
    orchestrators".
  - `paths_saturated` is per-tree (per-goal); the matcher reads it
    via `path_trees[goal_id].paths_saturated`. Saturation in one
    goal's tree is independent of others.
  - Outcome code semantics (multi-goal aware): see ARCHITECTURE.md
    §"Stage 3" → outcome list and `_classify_outcome`. Aggregate
    worst-case rule applies; per-goal granularity is preserved in
    PreconditionReport.per_goal_outcome upstream.
  - Outcome `weak` is reserved for forward-compat (no Stage 3 path
    emits it in v3.0 multi-goal mode — every goal is either ready or
    fallback, so the weak middle ground disappears as a Stage 3 signal).

Contains:
  TeacherPathGenerationOutcomeCode  enum: READY | NEEDS_REVIEW | WEAK | FALLBACK | GUARDED
                                    (NEEDS_REVIEW added in v3 — see Stage 3 outcome list)
  TeacherPathPreparationStatus      enum: aligned with the outcome code set
  TeacherPathGenerationIssue        (code, message, severity)
  TeacherPathPreview                (index, step_count, summary, goal_id)
                                    — goal_id field added in v3 so the UI can
                                    display "preview of α's path #2" etc.
  TeacherPathGenerationResult       stable application-facing result contract;
                                    carries dict[goal_id, PathTree]
"""
