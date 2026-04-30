"""shared_kernel/domain — Immutable generic value objects and solver primitives.

Subject-agnostic. Imported by path_discovery, llm_core (transitively),
and every subject_modules/<subject>/ tree. NEVER imports back from any
of those — enforced by tests/architecture/test_import_graph.py (PR-04b).

Files:
  value_object.py — marker base class
  exceptions.py   — PrototypeV3Error / InvariantViolation
  quantity_ref.py — scoped quantity reference (4 scope kinds, render/from_render)
  rule_variant.py — generic rule dataclass with tags forward-compat field
  solver_state.py — immutable known-quantity map with merge / signature
"""

from prototype_v3.shared_kernel.domain.exceptions import (
    InvariantViolation,
    PrototypeV3Error,
)
from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
from prototype_v3.shared_kernel.domain.rule_variant import ComputeFn, RuleVariant
from prototype_v3.shared_kernel.domain.solver_state import SolverState
from prototype_v3.shared_kernel.domain.value_object import ValueObject

__all__ = [
    "ComputeFn",
    "InvariantViolation",
    "PrototypeV3Error",
    "QuantityRef",
    "RuleVariant",
    "SolverState",
    "ValueObject",
]
