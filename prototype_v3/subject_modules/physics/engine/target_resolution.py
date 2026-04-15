"""
physics/engine/target_resolution.py

STATUS: STUDENT-SIDE — OUT OF SCOPE for prototype_v3.0 (teacher-side build).
SOURCE: prototype_v2/subject_modules/physics/engine/target_resolution.py (134 lines)

Defines `FamilyTargetResolution` and `resolve_family_target_alias()` —
translates student-facing target aliases (e.g. "v0", "u", "a", "t") to
canonical variant IDs within a resolved scenario. Consumed exclusively by:
  - submission_evaluation/**

v3.0 ships the teacher-side solver only. Alias resolution for student inputs
will be redesigned together with the student-side recognizer. The v2 approach
depends on `ExerciseContext` and scenario registry lookups — both removed in
v3 — so this file cannot be ported as-is even when the student side begins.

This stub is kept as a placeholder so the v3 directory tree mirrors v2's
shape; it must not be imported by any teacher-side code path.
"""
