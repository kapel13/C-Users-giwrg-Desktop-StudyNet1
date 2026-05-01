"""Collection of discovered teacher paths with saturation metadata.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/" +
PR-13c (`dedup_activated` field DROPPED; eager dedup is unconditional now).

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
    paths_saturated: bool = False
