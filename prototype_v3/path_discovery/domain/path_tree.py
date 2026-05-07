"""Collection of discovered teacher paths with saturation metadata.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/" +
PR-13c (`dedup_activated` field DROPPED; eager dedup is unconditional now)
+ PR-BFS-1 (A′-alone at-finalization dedup; surfaces telemetry on collapsed
permutations + adversarial-input visited-set cap).

`paths_saturated` is set by the BFS at exit:
  - True  when len(paths) == config.max_paths AND the queue was non-empty
          (the cap interrupted enumeration; the matcher MUST run off-tree
          fallback for this goal even on apparent matches).
  - False when the queue emptied (complete enumeration up to max_depth)
          or the BFS exited cleanly because no further work remained.

Post-PR-BFS-1, `paths` carries one entry per unique
`frozenset(contributing_rules)` fingerprint — orphan permutations that
share the same contributing core collapse via `merge_dags()` into a
single enriched DAG. Three additional fields surface the algorithm's
behaviour:

  - `unique_cores_count`: distinct fingerprint count (== `len(paths)`).
    Equivalent to the legacy `len(paths)` semantic but named explicitly
    to disambiguate against pre-PR-BFS-1 callers expecting
    "raw permutation count".
  - `total_path_permutations_collapsed`: telemetry — how many
    finalizations landed on an existing fingerprint (i.e., would have
    been distinct entries pre-PR-BFS-1 but were merged in).
  - `states_saturated`: surfaces `len(visited_partial) >=
    config.max_total_states` cap event. Independent of `paths_saturated`;
    can fire even when the goal is not reached (adversarial input).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.path_discovery.domain.path import Path


@dataclass(frozen=True)
class PathTree:
    """Set of discovered solution paths for a single goal."""

    paths: tuple[Path, ...] = field(default_factory=tuple)
    paths_saturated: bool = False
    unique_cores_count: int = 0
    total_path_permutations_collapsed: int = 0
    states_saturated: bool = False
