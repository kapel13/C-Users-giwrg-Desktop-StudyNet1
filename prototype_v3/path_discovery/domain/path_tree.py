"""
Collection of discovered teacher paths with dedup metadata.

STATUS: EXTENDED in prototype_v3 (new `paths_saturated` field).

SOURCE: prototype_v2/path_discovery/domain/path_tree.py

Shape (v3):
    @dataclass(frozen=True)
    class PathTree:
        paths: tuple[Path, ...] = field(default_factory=tuple)
        dedup_activated: bool = False
        paths_saturated: bool = False    # ← NEW in v3

`paths_saturated` semantics:
  - True when len(paths) == config.max_paths AND the BFS queue was
    non-empty at exit (i.e. there were more candidate paths to
    explore but the cap stopped enumeration).
  - False when the BFS exited because the queue emptied (complete
    enumeration up to max_depth) or the goal was reached and no
    further exploration was requested.

Operational role: the future matcher uses this flag, per goal, to
decide whether "this student step does not appear in the path tree"
is a real negative or a possible truncation. When saturated, the
matcher MUST run the off-tree fallback even on apparent matches.
See ARCHITECTURE.md §"Implications for v3.0" #2.

Persistence (B1 — RESOLVED): PathTree is serialized as JSON keyed by
variant_id. See ARCHITECTURE.md §"PathTree persistence format" for
the wire schema and loader sketch (`path_discovery/domain/path_tree_io.py`).
"""
