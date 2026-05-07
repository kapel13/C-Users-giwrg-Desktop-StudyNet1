"""Helper for wrapping discovered paths into a PathTree.

Per ARCHITECTURE.md §"PathStep / Path / PathTree".

Trivial; lives in its own file to mirror v2's layout and to give the BFS
engine a single import-point if more bookkeeping is added later (e.g. a
post-process that sorts paths or annotates them with bucket labels).

PR-13c: `dedup_activated` parameter dropped — eager dedup is unconditional.
PR-BFS-1: surfaces 3 new fields (unique_cores_count,
total_path_permutations_collapsed, states_saturated) for at-finalization
A′ telemetry.
"""

from __future__ import annotations

from prototype_v3.path_discovery.domain import Path, PathTree


def build_path_tree(
    paths: list[Path],
    *,
    paths_saturated: bool,
    unique_cores_count: int = 0,
    total_path_permutations_collapsed: int = 0,
    states_saturated: bool = False,
) -> PathTree:
    """Wrap a list of discovered paths into an immutable PathTree.

    Post-PR-BFS-1 the BFS passes the at-finalization telemetry counters
    explicitly. Pre-PR-BFS-1 callers (none on the live tree, but possible
    via tests / spike scripts) get default zero / False — preserves
    backward-compat for synthetic constructions.
    """
    return PathTree(
        paths=tuple(paths),
        paths_saturated=paths_saturated,
        unique_cores_count=unique_cores_count,
        total_path_permutations_collapsed=total_path_permutations_collapsed,
        states_saturated=states_saturated,
    )
