"""Ordered sequence of PathStep objects representing one teacher solution.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/"
+ PR-13c (PathDAG metadata, eagerly built via `Path.from_steps`).

Two construction paths:
  - `Path.from_steps(steps, initial_state, goal)`: canonical, used by the BFS
    engine. Eagerly builds the `PathDAG` from the path's steps + initial
    state + goal.
  - `Path(steps=...)`: direct dataclass construction. Leaves `dag=None`. Used
    only by legacy unit tests of unrelated machinery; production callers go
    through `from_steps`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.path_discovery.domain.path_dag import PathDAG, build_dag
from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.shared_kernel.domain import QuantityRef, SolverState


@dataclass(frozen=True)
class Path:
    """Immutable ordered tuple of PathSteps."""

    steps: tuple[PathStep, ...] = field(default_factory=tuple)
    dag: PathDAG | None = None

    @property
    def signature(self) -> str:
        """Display-only signature: variant ids joined by `->`. NOT used for
        cycle detection or dedup — the BFS uses derivation fingerprints
        (frozenset of variant_ids), which are order-independent.
        """
        return " -> ".join(step.variant_id for step in self.steps)

    @classmethod
    def from_steps(
        cls,
        steps: tuple[PathStep, ...],
        initial_state: SolverState,
        goal: QuantityRef,
    ) -> Path:
        """Construct a Path with its DAG eagerly computed.

        The BFS engine always uses this constructor. The DAG carries the
        partial-order metadata that the future student-side matcher (Layer
        4-5) consumes — see ARCHITECTURE.md §"PathDAG" for the contract.
        """
        return cls(steps=steps, dag=build_dag(steps, initial_state, goal))
