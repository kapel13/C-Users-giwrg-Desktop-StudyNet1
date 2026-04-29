"""
physics/engine — Physics-specific utilities (mixed teacher / student-side).

STATUS: SPLIT in prototype_v3 — this directory holds three files with
different scopes:

  validators.py          TEACHER-SIDE — direct port from v2.
                         is_finite_number() wraps math.isfinite. Used
                         by the BFS engine to reject NaN/Inf compute_fn
                         outputs. Tiny module, ~12 lines.

  rule_selector.py       STUDENT-SIDE — OUT OF SCOPE for v3.0.
                         v2: 1211 lines of scenario-specific binding
                         tables mapping recognized skill surfaces to
                         canonical variant IDs. Cannot be ported as-is
                         (depends on the v2 scenario registry that no
                         longer exists). Will be redesigned from
                         scratch in the student-side cycle (RQ-6).
                         The v3.0 teacher build MUST NOT import this
                         file — CI guard test_import_graph.py Guard 3
                         enforces.

  target_resolution.py   STUDENT-SIDE — OUT OF SCOPE for v3.0.
                         v2: 134 lines of alias translation for
                         student inputs (FamilyTargetResolution,
                         resolve_family_target_alias). Same
                         deferred-redesign status as rule_selector.py.

SOURCE: prototype_v2/subject_modules/physics/engine/

The two student-side stubs are kept as placeholders so the v3 directory
tree mirrors v2's shape, with their docstrings clearly marking the
out-of-scope status. Any teacher-side import of either is a design bug
(CI-enforced).

See ARCHITECTURE.md §`subject_modules/physics/engine/ — numeric and
student-side stubs` for the scope split.
"""
