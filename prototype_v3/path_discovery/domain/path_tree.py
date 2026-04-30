"""Collection of discovered teacher paths with dedup + saturation metadata.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/" +
§"Implications for v3.0" #2 (paths_saturated semantics).

`paths_saturated` is set by the BFS at exit:
  - True  when len(paths) == config.max_paths AND the queue was non-empty
          (the cap interrupted enumeration; the matcher MUST run off-tree
          fallback for this goal even on apparent matches).
  - False when the queue emptied (complete enumeration up to max_depth)
          or the BFS exited cleanly because no further work remained.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.path_discovery.domain.path import Path


@dataclass(frozen=True)
class PathTree:
    """Set of discovered solution paths for a single goal."""

    paths: tuple[Path, ...] = field(default_factory=tuple)
    dedup_activated: bool = False
    paths_saturated: bool = False
