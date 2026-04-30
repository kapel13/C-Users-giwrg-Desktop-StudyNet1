"""path_discovery/domain — Path, PathStep, PathTree, JSON persistence.

Subject-agnostic. Imported by the BFS engine and any matcher consumer.
NEVER imports from physics — enforced by tests/architecture/test_import_graph.py
Guard 1 (PR-04b).
"""

from prototype_v3.path_discovery.domain.path import Path
from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.path_discovery.domain.path_tree_io import (
    CURRENT_SCHEMA_VERSION,
    dump_path_trees,
    load_path_trees,
)

__all__ = [
    "CURRENT_SCHEMA_VERSION",
    "Path",
    "PathStep",
    "PathTree",
    "dump_path_trees",
    "load_path_trees",
]
