"""
path_discovery/domain — Path, PathStep, PathTree models.

STATUS: EXTENDED in prototype_v3 (PathStep gets `tags` field;
PathTree gets `paths_saturated` field).

SOURCE: prototype_v2/path_discovery/domain/

What is NEW in v3:
  - PathStep.tags: tuple[str, ...] — forward-compat for matcher
    classifications (textbook_form, student_shortcut, skill:*).
    v3.0 always emits tags=(). See path_step.py docstring.
  - PathTree.paths_saturated: bool — True when max_paths cap was
    hit with non-empty queue. The matcher uses this to know whether
    a missing step is a real negative or a truncation.
  - path.py shape unchanged (only `steps: tuple[PathStep, ...]`).

Persistence (B1): see ARCHITECTURE.md §"PathTree persistence format"
for the JSON wire schema and `path_tree_io.py` loader sketch.

Subject-agnostic: all three classes use shared_kernel QuantityRef.
No physics imports. CI-enforced via test_import_graph.py Guard 1.
"""
