"""Helpers for wrapping discovered paths."""

from __future__ import annotations

from prototype_v2.path_discovery.domain.path import Path
from prototype_v2.path_discovery.domain.path_tree import PathTree


def build_path_tree(paths: list[Path]) -> PathTree:
    """Build a path tree from discovered paths."""

    return PathTree(paths=tuple(paths))
