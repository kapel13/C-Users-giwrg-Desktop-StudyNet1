"""
interfaces/cli/evaluate_submission.py

CLI tool for student-submission evaluation — DEFERRED to v3.x.

Per pr-details PR-22 §2 + ARCHITECTURE.md §RQ-6: the v3.0 scope ships only
the teacher-side path-discovery flow (`generate_path_trees` CLI). Student-
side submission evaluation (matcher + recognizer Layer 4-5 cycle) is v3.x
scope and not implemented in v3.0.

PR-C2 (finding 8.5): converted from module-level `raise NotImplementedError`
to docstring-only deferral, matching the `llm_core/openai_adapter.py`
pattern. Importing this module is now a no-op; calling `main()` (if added
in v3.x) would do the actual work. Pre-PR-C2 the eager raise made the
module unimportable, which broke `python -m prototype_v3.interfaces.cli`
discovery and any tooling that walks the package.

When v3.x adds matcher implementation, populate this file with the actual
CLI entry point following the `generate_path_trees.py` pattern (argparse
+ try/except + exit codes 0/2/3).
"""
