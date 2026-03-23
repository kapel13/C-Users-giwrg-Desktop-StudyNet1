"""Path model."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.path_discovery.domain.path_step import PathStep


@dataclass(frozen=True)
class Path:
    """Ordered sequence of path steps."""

    steps: tuple[PathStep, ...] = field(default_factory=tuple)

    @property
    def signature(self) -> str:
        return " -> ".join(step.variant_id for step in self.steps)
