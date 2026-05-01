"""JSON persistence for PathTree.

Per ARCHITECTURE.md §"PathTree persistence format" + DF-3 (schema versioning)
+ PR-13c (schema v1 → v2: drop `dedup_activated`, add `rule_needs` per
step, add `dag` per path)
+ PR-13e (schema v2 → v3: split `dag.initial_inputs` into
`dag.explicit_inputs` + `dag.implied_inputs`).

Wire schema (v3):
    {
      "schema_version": 3,
      "exercise_id": "<stable id>",
      "path_trees": {
        "alpha": {
          "paths": [{
            "steps": [...],
            "dag": {
              "rules": [...],
              "contributing_rules": [...],
              "dependencies": {...},
              "explicit_inputs": [...],
              "implied_inputs": [...]
            }
          }],
          "paths_saturated": false
        }
      }
    }

Schema versioning policy (DF-3):
  - v1 (PR-02..PR-12), v2 (PR-13c), and v3 (PR-13e) all supported on load.
  - Cascade migration: v1 → v2 → v3, applied sequentially based on the
    blob's schema_version field.
  - v1 → v2: drops `dedup_activated`, defaults `rule_needs=()` per step,
    leaves `dag` absent → loader sets `dag=None`.
  - v2 → v3: each path's `dag.initial_inputs` is renamed to
    `dag.explicit_inputs` (verbatim copy), and `dag.implied_inputs`
    defaults to []. Conservative — legacy data is treated as all-explicit
    because pre-PR-13e there was no concept of implied givens.
  - v3.0 always WRITES v3.
  - Unknown version → raise InvariantViolation.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from prototype_v3.path_discovery.domain.path import Path
from prototype_v3.path_discovery.domain.path_dag import PathDAG
from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef

CURRENT_SCHEMA_VERSION = 3
SUPPORTED_SCHEMA_VERSIONS = frozenset({1, 2, 3})


# ----------------------------------------------------------------------
# Dump (always emits v3)
# ----------------------------------------------------------------------
def dump_path_trees(
    *,
    exercise_id: str,
    path_trees: dict[str, PathTree],
) -> dict[str, Any]:
    """Serialize a goal_id→PathTree map into the canonical JSON-ready dict."""
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "exercise_id": exercise_id,
        "path_trees": {goal_id: _dump_tree(tree) for goal_id, tree in path_trees.items()},
    }


def _dump_tree(tree: PathTree) -> dict[str, Any]:
    return {
        "paths": [_dump_path(p) for p in tree.paths],
        "paths_saturated": tree.paths_saturated,
    }


def _dump_path(path: Path) -> dict[str, Any]:
    blob: dict[str, Any] = {"steps": [_dump_step(s) for s in path.steps]}
    if path.dag is not None:
        blob["dag"] = _dump_dag(path.dag)
    return blob


def _dump_step(step: PathStep) -> dict[str, Any]:
    return {
        "variant_id": step.variant_id,
        "family": step.family,
        "produced": step.produced.render(),
        "produced_value": step.produced_value,
        "formula_text": step.formula_text,
        "tags": list(step.tags),
        "rule_needs": [ref.render() for ref in step.rule_needs],
    }


def _dump_dag(dag: PathDAG) -> dict[str, Any]:
    return {
        "rules": sorted(dag.rules),
        "contributing_rules": sorted(dag.contributing_rules),
        "dependencies": {variant_id: sorted(deps) for variant_id, deps in dag.dependencies.items()},
        "explicit_inputs": sorted(dag.explicit_inputs),
        "implied_inputs": sorted(dag.implied_inputs),
    }


# ----------------------------------------------------------------------
# Load (cascade migration v1 → v2 → v3)
# ----------------------------------------------------------------------
def load_path_trees(blob: dict[str, Any]) -> dict[str, PathTree]:
    """Deserialize the canonical dict into a goal_id→PathTree map.

    Cascade migration: v1 → v2 → v3 applied based on input schema_version.
    """
    if not isinstance(blob, dict):
        raise InvariantViolation("PathTree blob must be a dict")
    if "schema_version" not in blob:
        raise InvariantViolation("PathTree blob missing 'schema_version'")
    version = blob["schema_version"]
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise InvariantViolation(
            f"Unknown PathTree schema_version: {version!r} "
            f"(loader supports {sorted(SUPPORTED_SCHEMA_VERSIONS)})"
        )
    if "path_trees" not in blob or not isinstance(blob["path_trees"], dict):
        raise InvariantViolation("PathTree blob missing 'path_trees' dict")

    if version == 1:
        blob = _migrate_v1_to_v2(blob)
        version = 2
    if version == 2:
        blob = _migrate_v2_to_v3(blob)

    return {goal_id: _load_tree(tree_blob) for goal_id, tree_blob in blob["path_trees"].items()}


# ----------------------------------------------------------------------
# Migrations
# ----------------------------------------------------------------------
def _migrate_v1_to_v2(blob: dict[str, Any]) -> dict[str, Any]:
    """v1 → v2 forward migration.

    - Drops `dedup_activated` field per tree (silently ignored).
    - Steps lacking `rule_needs` get `rule_needs=[]` injected.
    - `dag` field per path stays absent → loader sets `dag=None`.
    """
    new_path_trees: dict[str, Any] = {}
    for goal_id, tree_blob in blob["path_trees"].items():
        new_paths: list[dict[str, Any]] = []
        for path_blob in tree_blob.get("paths", ()):
            new_steps = [
                {**step_blob, "rule_needs": step_blob.get("rule_needs", [])}
                for step_blob in path_blob.get("steps", ())
            ]
            new_path_blob: dict[str, Any] = {"steps": new_steps}
            if "dag" in path_blob:
                new_path_blob["dag"] = path_blob["dag"]
            new_paths.append(new_path_blob)
        new_path_trees[goal_id] = {
            "paths": new_paths,
            "paths_saturated": tree_blob.get("paths_saturated", False),
        }
    return {
        "schema_version": 2,
        "exercise_id": blob.get("exercise_id", ""),
        "path_trees": new_path_trees,
    }


def _migrate_v2_to_v3(blob: dict[str, Any]) -> dict[str, Any]:
    """v2 → v3 forward migration.

    For each path's `dag` (when present), the legacy `initial_inputs` field
    is renamed to `explicit_inputs` (verbatim) and `implied_inputs`
    defaults to []. Conservative: legacy v2 data is assumed all-explicit
    because pre-PR-13e there was no concept of implied givens.
    """
    new_path_trees: dict[str, Any] = {}
    for goal_id, tree_blob in blob["path_trees"].items():
        new_paths: list[dict[str, Any]] = []
        for path_blob in tree_blob.get("paths", ()):
            new_path_blob = dict(path_blob)
            if "dag" in path_blob:
                old_dag = path_blob["dag"]
                new_dag = dict(old_dag)
                if "initial_inputs" in old_dag and "explicit_inputs" not in old_dag:
                    new_dag["explicit_inputs"] = old_dag["initial_inputs"]
                    new_dag.pop("initial_inputs", None)
                # implied_inputs defaults to [] if not present
                new_dag.setdefault("implied_inputs", [])
                new_dag.setdefault("explicit_inputs", [])
                new_path_blob["dag"] = new_dag
            new_paths.append(new_path_blob)
        new_path_trees[goal_id] = {
            **tree_blob,
            "paths": new_paths,
        }
    return {
        "schema_version": 3,
        "exercise_id": blob.get("exercise_id", ""),
        "path_trees": new_path_trees,
    }


# ----------------------------------------------------------------------
# v3 parsing helpers
# ----------------------------------------------------------------------
def _load_tree(tree_blob: dict[str, Any]) -> PathTree:
    return PathTree(
        paths=tuple(_load_path(p) for p in tree_blob["paths"]),
        paths_saturated=tree_blob.get("paths_saturated", False),
    )


def _load_path(path_blob: dict[str, Any]) -> Path:
    steps = tuple(_load_step(s) for s in path_blob["steps"])
    dag_blob = path_blob.get("dag")
    dag = _load_dag(dag_blob) if dag_blob is not None else None
    return Path(steps=steps, dag=dag)


def _load_step(step_blob: dict[str, Any]) -> PathStep:
    return PathStep(
        variant_id=step_blob["variant_id"],
        family=step_blob["family"],
        produced=QuantityRef.from_render(step_blob["produced"]),
        produced_value=step_blob["produced_value"],
        formula_text=step_blob.get("formula_text", ""),
        tags=tuple(step_blob.get("tags", ())),
        rule_needs=tuple(QuantityRef.from_render(r) for r in step_blob.get("rule_needs", ())),
    )


def _load_dag(dag_blob: Mapping[str, Any]) -> PathDAG:
    deps_blob = dag_blob.get("dependencies", {})
    dependencies = {variant_id: frozenset(deps) for variant_id, deps in deps_blob.items()}
    return PathDAG(
        rules=frozenset(dag_blob.get("rules", ())),
        contributing_rules=frozenset(dag_blob.get("contributing_rules", ())),
        dependencies=dependencies,
        explicit_inputs=frozenset(dag_blob.get("explicit_inputs", ())),
        implied_inputs=frozenset(dag_blob.get("implied_inputs", ())),
    )
