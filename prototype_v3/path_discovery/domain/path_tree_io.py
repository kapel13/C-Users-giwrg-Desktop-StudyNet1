"""JSON persistence for PathTree.

Per ARCHITECTURE.md §"PathTree persistence format" + DF-3 (schema versioning)
+ PR-13c (schema bump v1 → v2: drop `dedup_activated`, add `rule_needs` per
step, add `dag` per path).

Wire schema (v2):
    {
      "schema_version": 2,
      "exercise_id": "<stable id>",
      "path_trees": {
        "alpha": {
          "paths": [{
            "steps": [{
              "variant_id": ..., "family": ..., "produced": ...,
              "produced_value": ..., "formula_text": ..., "tags": [...],
              "rule_needs": [...]
            }],
            "dag": {
              "rules": [...], "contributing_rules": [...],
              "dependencies": {variant_id: [deps]},
              "initial_inputs": [...]
            }
          }],
          "paths_saturated": false
        }
      }
    }

What is persisted (per PathStep): variant_id, family, produced (render
string), produced_value, formula_text, tags, rule_needs (PR-13c). Per Path:
the full PathDAG block. Per PathTree: paths + paths_saturated.

NOT persisted: compute_fn (Python callable, recompute via the
`variant_id → RuleVariant` lookup the matcher does anyway).

Schema versioning policy (DF-3):
  - v1 (PR-02..PR-12) and v2 (PR-13c) both supported on load.
  - v1 → v2 forward migration: silently drops `dedup_activated`. Steps
    that lack `rule_needs` are loaded with `rule_needs=()` (the matcher
    must look up the live RuleVariant by variant_id to get the real
    needs; this is the same step it does for compute_fn anyway). The
    `dag` field is loaded as None (the loader does NOT reconstruct it
    from initial_state + goal — those are not in the JSON envelope).
  - v3.0 always WRITES v2.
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

CURRENT_SCHEMA_VERSION = 2
SUPPORTED_SCHEMA_VERSIONS = frozenset({1, 2})


# ----------------------------------------------------------------------
# Dump (always emits v2)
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
        "initial_inputs": sorted(dag.initial_inputs),
    }


# ----------------------------------------------------------------------
# Load (accepts v1 and v2, returns post-PR-13c PathTree)
# ----------------------------------------------------------------------
def load_path_trees(blob: dict[str, Any]) -> dict[str, PathTree]:
    """Deserialize the canonical dict into a goal_id→PathTree map.

    Accepts both v1 (pre-PR-13c) and v2 (post-PR-13c) blobs. v1 blobs
    are migrated forward silently: `dedup_activated` is dropped, steps
    lack `rule_needs` (loaded as empty tuples), and the per-path `dag`
    is None (the matcher reconstructs it from the live rule library).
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

    return {goal_id: _load_tree(tree_blob) for goal_id, tree_blob in blob["path_trees"].items()}


def _load_tree(tree_blob: dict[str, Any]) -> PathTree:
    return PathTree(
        paths=tuple(_load_path(p) for p in tree_blob["paths"]),
        # `dedup_activated` (v1 only) silently dropped.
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
        initial_inputs=frozenset(dag_blob.get("initial_inputs", ())),
    )
