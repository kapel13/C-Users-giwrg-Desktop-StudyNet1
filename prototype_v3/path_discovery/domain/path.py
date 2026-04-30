"""Ordered sequence of PathStep objects representing one teacher solution.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/".
Carried over verbatim from v2.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.path_discovery.domain.path_step import PathStep


@dataclass(frozen=True)
class Path:
    """Immutable ordered tuple of PathSteps."""

    steps: tuple[PathStep, ...] = field(default_factory=tuple)

    @property
    def signature(self) -> str:
        """Display-only signature: variant ids joined by `->`. NOT used for
        cycle detection or dedup — the BFS uses derivation fingerprints
        (frozenset of variant_ids), which are order-independent.
        """
        return " -> ".join(step.variant_id for step in self.steps)
