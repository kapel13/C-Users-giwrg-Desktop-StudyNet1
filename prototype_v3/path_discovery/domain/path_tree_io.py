"""JSON persistence for PathTree.

Per ARCHITECTURE.md §"PathTree persistence format" + DF-3 (schema versioning)
+ PR-13c (schema v1 → v2: drop `dedup_activated`, add `rule_needs` per
step, add `dag` per path)
+ PR-13e (schema v2 → v3: split `dag.initial_inputs` into
`dag.explicit_inputs` + `dag.implied_inputs`)
+ PR-DAG-1 (schema v3 → v4: replace flat `rules` + `dependencies` with
rich `nodes` map of RuleNode + `consumes_from` per-edge labels).

Wire schema (v4):
    {
      "schema_version": 4,
      "exercise_id": "<stable id>",
      "path_trees": {
        "alpha": {
          "paths": [{
            "steps": [...],
            "dag": {
              "nodes": {
                "<rule_id>": {
                  "rule_id": "...", "family": "...", "formula_text": "...",
                  "role": "contributing" | "orphan",
                  "produces": "<render>", "consumes": [...],
                  "activation": {
                    "contributing_prereqs": [...], "orphan_prereqs": [...],
                    "explicit_inputs_needed": [...],
                    "implied_inputs_needed": [...],
                    "contributing_layer_min": 0
                  },
                  "alternative_activations": [{...}, ...],
                  "feeds_into": [...]
                }, ...
              },
              "contributing_rules": [...],
              "consumes_from": {"<rule_id>": {"<need>": "<producer_id>"}, ...},
              "explicit_inputs": [...], "implied_inputs": [...]
            }
          }],
          "paths_saturated": false
        }
      }
    }

Schema versioning policy (DF-3):
  - v1 (PR-02..PR-12), v2 (PR-13c), v3 (PR-13e), v4 (PR-DAG-1) all
    supported on load.
  - Cascade migration: v1 → v2 → v3 → v4, applied sequentially based on
    the blob's schema_version field.
  - v1 → v2: drops `dedup_activated`, defaults `rule_needs=()` per step,
    leaves `dag` absent → loader sets `dag=None`.
  - v2 → v3: each path's `dag.initial_inputs` is renamed to
    `dag.explicit_inputs` (verbatim copy), and `dag.implied_inputs`
    defaults to []. Conservative — legacy data is treated as all-explicit
    because pre-PR-13e there was no concept of implied givens.
  - v3 → v4: each path's `dag.rules` + `dag.dependencies` are rebuilt
    into `dag.nodes` (RuleNode map) + `dag.consumes_from` (per-edge
    labels). The parent path's `steps` array supplies per-rule `family`,
    `formula_text`, `produces`, and `rule_needs` for the RuleNode
    skeleton. ActivationContext routes are reconstructed from the legacy
    `dependencies` + `explicit_inputs` + `implied_inputs` fields.
    `contributing_layer_min` is conservatively set to 0 for every
    migrated node (the legacy wire format did not carry layer info; this
    is informational-only per §14.A spec).
  - v3.0 always WRITES v4.
  - Unknown version → raise InvariantViolation.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal, cast

from prototype_v3.path_discovery.domain.path import Path
from prototype_v3.path_discovery.domain.path_dag import (
    ActivationContext,
    PathDAG,
    RuleNode,
)
from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef

CURRENT_SCHEMA_VERSION = 4
SUPPORTED_SCHEMA_VERSIONS = frozenset({1, 2, 3, 4})


# ----------------------------------------------------------------------
# Dump (always emits v4)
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
        "nodes": {rid: _dump_rule_node(node) for rid, node in dag.nodes.items()},
        "contributing_rules": sorted(dag.contributing_rules),
        "consumes_from": {
            rid: dict(sorted(edges.items()))
            for rid, edges in dag.consumes_from.items()
        },
        "explicit_inputs": sorted(dag.explicit_inputs),
        "implied_inputs": sorted(dag.implied_inputs),
    }


def _dump_rule_node(node: RuleNode) -> dict[str, Any]:
    return {
        "rule_id": node.rule_id,
        "family": node.family,
        "formula_text": node.formula_text,
        "role": node.role,
        "produces": node.produces,
        "consumes": list(node.consumes),
        "activation": _dump_activation(node.activation),
        "alternative_activations": [
            _dump_activation(a) for a in node.alternative_activations
        ],
        "feeds_into": sorted(node.feeds_into),
    }


def _dump_activation(ac: ActivationContext) -> dict[str, Any]:
    return {
        "contributing_prereqs": sorted(ac.contributing_prereqs),
        "orphan_prereqs": sorted(ac.orphan_prereqs),
        "explicit_inputs_needed": sorted(ac.explicit_inputs_needed),
        "implied_inputs_needed": sorted(ac.implied_inputs_needed),
        "contributing_layer_min": ac.contributing_layer_min,
    }


# ----------------------------------------------------------------------
# Load (cascade migration v1 → v2 → v3 → v4)
# ----------------------------------------------------------------------
def load_path_trees(blob: dict[str, Any]) -> dict[str, PathTree]:
    """Deserialize the canonical dict into a goal_id→PathTree map.

    Cascade migration: v1 → v2 → v3 → v4 applied based on input
    schema_version.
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
        version = 3
    if version == 3:
        blob = _migrate_v3_to_v4(blob)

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


def _migrate_v3_to_v4(blob: dict[str, Any]) -> dict[str, Any]:
    """v3 → v4 forward migration (PR-DAG-1).

    Each path's `dag` is rebuilt: legacy `rules` + `dependencies` are
    discarded in favor of `nodes` (RuleNode map) + `consumes_from`
    (per-rule edge labels). The migration uses the parent path's `steps`
    array to recover per-rule `family`, `formula_text`, `produces`, and
    `rule_needs` for the RuleNode skeleton — without these the migrated
    node would be incomplete. ActivationContext routes are reconstructed
    from legacy `dependencies` + `explicit_inputs` + `implied_inputs`.

    `contributing_layer_min` is conservatively set to 0 for all migrated
    nodes (the legacy wire format did not carry layer info; this is
    informational-only per §14.A spec).
    """
    new_path_trees: dict[str, Any] = {}
    for goal_id, tree_blob in blob["path_trees"].items():
        new_paths: list[dict[str, Any]] = []
        for path_blob in tree_blob.get("paths", ()):
            new_path_blob = dict(path_blob)
            if "dag" in path_blob:
                new_path_blob["dag"] = _migrate_dag_v3_to_v4(
                    path_blob["dag"], path_blob.get("steps", ())
                )
            new_paths.append(new_path_blob)
        new_path_trees[goal_id] = {
            **tree_blob,
            "paths": new_paths,
        }
    return {
        "schema_version": 4,
        "exercise_id": blob.get("exercise_id", ""),
        "path_trees": new_path_trees,
    }


def _migrate_dag_v3_to_v4(
    old_dag: Mapping[str, Any],
    steps: list[dict[str, Any]] | tuple[dict[str, Any], ...],
) -> dict[str, Any]:
    """Per-dag v3 → v4 sub-migration. Pure helper for `_migrate_v3_to_v4`."""
    rules = old_dag.get("rules", [])
    contributing_rules = set(old_dag.get("contributing_rules", []))
    dependencies = old_dag.get("dependencies", {})
    explicit_inputs = set(old_dag.get("explicit_inputs", []))
    implied_inputs = set(old_dag.get("implied_inputs", []))

    step_by_id: dict[str, dict[str, Any]] = {
        s["variant_id"]: s for s in steps if "variant_id" in s
    }
    produced_by: dict[str, str] = {
        s["produced"]: s["variant_id"]
        for s in steps
        if "produced" in s and "variant_id" in s
    }

    nodes: dict[str, dict[str, Any]] = {}
    consumes_from: dict[str, dict[str, str]] = {}

    for rid in rules:
        step = step_by_id.get(rid)
        if step is None:
            # Defensive: rule_id present in v3 dag but not in steps array.
            # Skip rather than emit a half-built RuleNode.
            continue
        needs = list(step.get("rule_needs", []))
        per_rule_edges: dict[str, str] = {}
        for need_key in needs:
            if need_key in produced_by:
                per_rule_edges[need_key] = produced_by[need_key]
        consumes_from[rid] = per_rule_edges

        deps = list(dependencies.get(rid, []))
        cont_prereqs = sorted(p for p in deps if p in contributing_rules)
        orph_prereqs = sorted(p for p in deps if p not in contributing_rules)
        explicit_needed = sorted(
            k for k in needs if k not in per_rule_edges and k in explicit_inputs
        )
        implied_needed = sorted(
            k for k in needs if k not in per_rule_edges and k in implied_inputs
        )

        nodes[rid] = {
            "rule_id": rid,
            "family": step.get("family", ""),
            "formula_text": step.get("formula_text", ""),
            "role": "contributing" if rid in contributing_rules else "orphan",
            "produces": step.get("produced", ""),
            "consumes": needs,
            "activation": {
                "contributing_prereqs": cont_prereqs,
                "orphan_prereqs": orph_prereqs,
                "explicit_inputs_needed": explicit_needed,
                "implied_inputs_needed": implied_needed,
                "contributing_layer_min": 0,
            },
            "alternative_activations": [],
            "feeds_into": [],  # populated below
        }

    feeds_into: dict[str, set[str]] = {rid: set() for rid in nodes}
    for consumer_rid, edges in consumes_from.items():
        for producer_rid in edges.values():
            if producer_rid in feeds_into:
                feeds_into[producer_rid].add(consumer_rid)
    for rid, fset in feeds_into.items():
        nodes[rid]["feeds_into"] = sorted(fset)

    return {
        "nodes": nodes,
        "contributing_rules": sorted(contributing_rules),
        "consumes_from": {rid: dict(edges) for rid, edges in consumes_from.items()},
        "explicit_inputs": sorted(explicit_inputs),
        "implied_inputs": sorted(implied_inputs),
    }


# ----------------------------------------------------------------------
# v4 parsing helpers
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
    nodes_blob = dag_blob.get("nodes", {})
    consumes_from_blob = dag_blob.get("consumes_from", {})
    nodes = {rid: _load_rule_node(node_blob) for rid, node_blob in nodes_blob.items()}
    consumes_from = {rid: dict(edges) for rid, edges in consumes_from_blob.items()}
    return PathDAG(
        nodes=nodes,
        contributing_rules=frozenset(dag_blob.get("contributing_rules", ())),
        consumes_from=consumes_from,
        explicit_inputs=frozenset(dag_blob.get("explicit_inputs", ())),
        implied_inputs=frozenset(dag_blob.get("implied_inputs", ())),
    )


def _load_rule_node(node_blob: Mapping[str, Any]) -> RuleNode:
    role = node_blob.get("role", "contributing")
    return RuleNode(
        rule_id=node_blob["rule_id"],
        family=node_blob.get("family", ""),
        formula_text=node_blob.get("formula_text", ""),
        role=cast("Literal['contributing', 'orphan']", role),
        produces=node_blob.get("produces", ""),
        consumes=tuple(node_blob.get("consumes", ())),
        activation=_load_activation(node_blob["activation"]),
        alternative_activations=tuple(
            _load_activation(a) for a in node_blob.get("alternative_activations", ())
        ),
        feeds_into=frozenset(node_blob.get("feeds_into", ())),
    )


def _load_activation(blob: Mapping[str, Any]) -> ActivationContext:
    return ActivationContext(
        contributing_prereqs=frozenset(blob.get("contributing_prereqs", ())),
        orphan_prereqs=frozenset(blob.get("orphan_prereqs", ())),
        explicit_inputs_needed=frozenset(blob.get("explicit_inputs_needed", ())),
        implied_inputs_needed=frozenset(blob.get("implied_inputs_needed", ())),
        contributing_layer_min=blob.get("contributing_layer_min", 0),
    )
