"""
physics/engine/rule_selector.py

STATUS: STUDENT-SIDE — OUT OF SCOPE for prototype_v3.0 (teacher-side build).
SOURCE: prototype_v2/subject_modules/physics/engine/rule_selector.py (1211 lines)

This module defines `BoundStep` plus static binding tables (e.g.
`same_level_projectile_bindings()`, `vertical_throw_to_top_bindings()`) that map
student-recognized skill surfaces to canonical variant IDs and scoped quantity
bindings. It is consumed exclusively by the student-side pipeline:
  - submission_evaluation/engine/matching_engine.py
  - submission_evaluation/engine/trace_analysis.py
  - student_input_parser/engine/parsed_step_builder.py

v3.0 ships the teacher-side solver only. The student-side recognizer/matcher
will be redesigned once the teacher side is complete — the v2 approach (static
per-scenario binding tables) does not map onto v3's self-contained, per-body,
per-segment ParsedExercise model and will almost certainly be replaced rather
than ported line-for-line.

This stub is kept as a placeholder so the v3 directory tree mirrors v2's
shape; it must not be imported by any teacher-side code path. Any teacher-side
import of this module is a design bug.
"""
