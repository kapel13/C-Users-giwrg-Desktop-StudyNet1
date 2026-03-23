"""Runtime settings for the prototype_v2 scaffold."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BootstrapSettings:
    """Minimal runtime settings for local prototype execution."""

    debug: bool = True
    max_depth: int = 10
    max_paths: int = 80
