"""JSON persistence for PathTree.

Per ARCHITECTURE.md §"PathTree persistence format" + DF-3 (schema versioning).

Wire schema (one file per exercise):
    {
      "schema_version": 1,
      "exercise_id": "<stable id>",
      "path_trees": {
        "alpha": {"paths": [...], "dedup_activated": false, "paths_saturated": false},
        "beta":  {...}
      }
    }

What is persisted (per PathStep): variant_id, family, produced (render string),
produced_value, formula_text, tags. NOT persisted: compute_fn, needs (both
recomputed via `all_rules_for_exercise(exercise)` at matcher-load time —
see §"Persistence policy" in the Teacher → Matcher Contract).

Schema versioning policy (DF-3):
  - Sequential int. v3.0 ships at version 1.
  - Field add-without-rename → no version bump (loader uses .get() with default).
  - Field rename or restructure → bump and write a `_migrate_vN_to_vN+1` chain.
  - Unknown version → raise InvariantViolation (no silent acceptance).

Forward-compat tolerance: missing `paths_saturated` / `dedup_activated` keys
default to False (lets pre-finalization fixtures round-trip without bumping
the schema). Unknown schema_version values, by contrast, raise — only
missing-field tolerance is granted.
"""

from __future__ import annotations

from typing import Any

from prototype_v3.path_discovery.domain.path import Path
from prototype_v3.path_discovery.domain.path_step import PathStep
from prototype_v3.path_discovery.domain.path_tree import PathTree
from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef

CURRENT_SCHEMA_VERSION = 1


# ----------------------------------------------------------------------
# Dump
# ----------------------------------------------------------------------
def dump_path_trees(
    *,
    exercise_id: str,
    path_trees: dict[str, PathTree],
) -> dict[str, Any]:
    """Serialize a goal_id→PathTree map into the canonical JSON-ready dict.

    The output is a plain dict suitable for `json.dump`. Round-trips through
    `load_path_trees` (with the right rule_library) reproduce identical
    PathTrees up to QuantityRef.from_render(produced)'s deterministic parsing.
    """
    return {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "exercise_id": exercise_id,
        "path_trees": {
            goal_id: _dump_tree(tree) for goal_id, tree in path_trees.items()
        },
    }


def _dump_tree(tree: PathTree) -> dict[str, Any]:
    return {
        "paths": [_dump_path(p) for p in tree.paths],
        "dedup_activated": tree.dedup_activated,
        "paths_saturated": tree.paths_saturated,
    }


def _dump_path(path: Path) -> dict[str, Any]:
    return {"steps": [_dump_step(s) for s in path.steps]}


def _dump_step(step: PathStep) -> dict[str, Any]:
    return {
        "variant_id": step.variant_id,
        "family": step.family,
        "produced": step.produced.render(),
        "produced_value": step.produced_value,
        "formula_text": step.formula_text,
        "tags": list(step.tags),
    }


# ----------------------------------------------------------------------
# Load
# ----------------------------------------------------------------------
def load_path_trees(blob: dict[str, Any]) -> dict[str, PathTree]:
    """Deserialize the canonical dict into a goal_id→PathTree map.

    Note: v3.0 does NOT need the rule_library at load time because PathStep
    persists everything required to reconstruct the step (variant_id, family,
    produced render, value, formula, tags). The matcher (v3.x) will additionally
    look up the live `RuleVariant` (with its compute_fn) by variant_id from
    `all_rules_for_exercise(exercise)` for off-tree fallback evaluation —
    that's an extra step, not a load-time requirement.
    """
    if not isinstance(blob, dict):
        raise InvariantViolation("PathTree blob must be a dict")
    if "schema_version" not in blob:
        raise InvariantViolation("PathTree blob missing 'schema_version'")
    version = blob["schema_version"]
    if version != CURRENT_SCHEMA_VERSION:
        raise InvariantViolation(
            f"Unknown PathTree schema_version: {version!r} "
            f"(loader supports {CURRENT_SCHEMA_VERSION})"
        )
    if "path_trees" not in blob or not isinstance(blob["path_trees"], dict):
        raise InvariantViolation("PathTree blob missing 'path_trees' dict")

    return {
        goal_id: _load_tree(tree_blob)
        for goal_id, tree_blob in blob["path_trees"].items()
    }


def _load_tree(tree_blob: dict[str, Any]) -> PathTree:
    return PathTree(
        paths=tuple(_load_path(p) for p in tree_blob["paths"]),
        dedup_activated=tree_blob.get("dedup_activated", False),
        paths_saturated=tree_blob.get("paths_saturated", False),
    )


def _load_path(path_blob: dict[str, Any]) -> Path:
    return Path(steps=tuple(_load_step(s) for s in path_blob["steps"]))


def _load_step(step_blob: dict[str, Any]) -> PathStep:
    return PathStep(
        variant_id=step_blob["variant_id"],
        family=step_blob["family"],
        produced=QuantityRef.from_render(step_blob["produced"]),
        produced_value=step_blob["produced_value"],
        formula_text=step_blob.get("formula_text", ""),
        tags=tuple(step_blob.get("tags", ())),
    )
