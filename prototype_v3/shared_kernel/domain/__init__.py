"""shared_kernel/domain — Immutable generic value objects and solver primitives.

Subject-agnostic. Imported by path_discovery, llm_core (transitively),
and every subject_modules/<subject>/ tree. NEVER imports back from any
of those — enforced by tests/architecture/test_import_graph.py (PR-04b).

Files:
  value_object.py — marker base class
  exceptions.py   — PrototypeV3Error / InvariantViolation + 3 new exception types
  quantity_ref.py — scoped quantity reference (4 scope kinds, render/from_render)
  rule_variant.py — generic rule dataclass with tags forward-compat field
  solver_state.py — immutable known-quantity map with merge / signature
  numeric.py      — is_finite_number + quantities_equal (§IBD-4 hybrid tolerance)
"""

from prototype_v3.shared_kernel.domain.exceptions import (
    AmbiguousSymbol,
    ConfigurationError,
    InvariantViolation,
    PrototypeV3Error,
    UnknownSymbol,
)
from prototype_v3.shared_kernel.domain.numeric import (
    QUANTITY_ABS_TOL,
    QUANTITY_REL_TOL,
    is_finite_number,
    quantities_equal,
)
from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
from prototype_v3.shared_kernel.domain.rule_variant import ComputeFn, RuleVariant
from prototype_v3.shared_kernel.domain.solver_state import SolverState
from prototype_v3.shared_kernel.domain.value_object import ValueObject

__all__ = [
    "QUANTITY_ABS_TOL",
    "QUANTITY_REL_TOL",
    "AmbiguousSymbol",
    "ComputeFn",
    "ConfigurationError",
    "InvariantViolation",
    "PrototypeV3Error",
    "QuantityRef",
    "RuleVariant",
    "SolverState",
    "UnknownSymbol",
    "ValueObject",
    "is_finite_number",
    "quantities_equal",
]
