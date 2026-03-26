"""Path tree result model."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.path_discovery.domain.path import Path


@dataclass(frozen=True)
class PathTree:
    """Minimal teacher path tree result."""

    paths: tuple[Path, ...] = field(default_factory=tuple)
    dedup_activated: bool = False
