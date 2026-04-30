"""Helper for wrapping discovered paths into a PathTree.

Per ARCHITECTURE.md §"PathStep / Path / PathTree".

Trivial; lives in its own file to mirror v2's layout and to give the BFS
engine a single import-point if more bookkeeping is added later (e.g. a
post-process that sorts paths or annotates them with bucket labels).
"""

from __future__ import annotations

from prototype_v3.path_discovery.domain import Path, PathTree


def build_path_tree(
    paths: list[Path],
    *,
    dedup_activated: bool,
    paths_saturated: bool,
) -> PathTree:
    """Wrap a list of discovered paths into an immutable PathTree."""
    return PathTree(
        paths=tuple(paths),
        dedup_activated=dedup_activated,
        paths_saturated=paths_saturated,
    )
