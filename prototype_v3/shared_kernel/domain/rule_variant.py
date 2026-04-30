"""Generic rule dataclass for the v3 solver.

Per ARCHITECTURE.md §"Core Data Structures" → RuleVariant +
§"compute_fn kwargs convention" + §"Forward-compat: rule and step tagging".

Moved from v2's `physics/domain/rule_models.py` so the BFS engine can use
it without importing physics. Adds an optional `tags` field reserved for
the future student-side recognizer/matcher cycle (v3.x). v3.0 emits no
tags from any rule generator — every rule reaching the BFS has `tags=()`.

Rationale for adding `tags` now even with no consumer: retrofitting an
extra field onto `RuleVariant` later would require touching every rule
generator's constructor call (dozens of files) and break any persisted
PathTree that omitted the field. Cost of adding now = one default field;
cost of adding later = whole-codebase migration.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef

ComputeFn = Callable[..., float]


@dataclass(frozen=True)
class RuleVariant:
    """One deterministic, fully-scoped rule.

    Fields:
      id           — stable, deterministic across runs. Format
                     `family::scope-tuple::body` (per IBD-2's variant_id
                     stability contract). Used as `_derivation_fingerprint`
                     element and as the key in PathTree JSON persistence.
      family       — dotted family namespace (e.g. `kinematics.const_accel`,
                     `energy.mechanical_conservation`, `cross_body.composite_system_newton`).
      needs        — quantities that must be in `SolverState` before this
                     rule can fire.
      produces     — the quantity this rule emits (single output).
      compute_fn   — pure float-in/float-out callable. Called as
                     `compute_fn(**kw)`; kwargs convention below.
      formula_text — human-readable formula for UI/debug display.
      input_names  — kwargs convention selector. See "compute_fn kwargs
                     convention" below.
      tags         — forward-compat for matcher (v3.x). Always `()` in v3.0.
                     Propagated unchanged to PathStep.tags by the BFS.

    compute_fn kwargs convention:
      1. If `input_names` is non-empty, kwargs keys are exactly `input_names`
         (one per `needs` entry, same order). This is the convention used by
         every per-body rule generator (core_laws, dynamics_laws, energy_laws,
         inclined_plane_laws, structural_laws, derived_shortcuts, events).
      2. If `input_names` is empty, kwargs keys are `QuantityRef.render()`
         strings of the corresponding `needs` entries. Fallback used by
         multi-body rules (interaction_rules.composite_system_newton_rules)
         where the same symbol (e.g. `m`, `fx1`) appears for different
         bodies and a flat keyword would collide.

    A `RuleVariant` constructor must pick exactly one of the two — never
    mix. CI guard `tests/architecture/test_rule_kwargs_contract.py` (PR-23)
    asserts the invariant on every rule in the global library.
    """

    id: str
    family: str
    needs: tuple[QuantityRef, ...]
    produces: QuantityRef
    compute_fn: ComputeFn
    formula_text: str = ""
    input_names: tuple[str, ...] = ()
    tags: tuple[str, ...] = field(default_factory=tuple)
