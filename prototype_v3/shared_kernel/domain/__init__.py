"""shared_kernel/domain — Immutable generic value objects and solver primitives.

Subject-agnostic. Imported by path_discovery, llm_core (transitively),
and every subject_modules/<subject>/ tree. NEVER imports back from any
of those — enforced by tests/architecture/test_import_graph.py (PR-04b).

Files:
  value_object.py            — marker base class
  exceptions.py              — PrototypeV3Error / InvariantViolation + 3 more
  quantity_ref.py            — scoped quantity reference (4 scope kinds)
  rule_variant.py            — generic rule dataclass with tags forward-compat
  solver_state.py            — immutable known-quantity map with merge / signature
  numeric.py                 — finiteness, hybrid-tolerance equality, safe_div
  compute_fn_factories.py    — closure factories for variable-arity rule sums
"""

from prototype_v3.shared_kernel.domain.compute_fn_factories import (
    make_signed_solve_fn,
    make_signed_sum_fn,
    make_unsigned_solve_fn,
    make_unsigned_sum_fn,
)
from prototype_v3.shared_kernel.domain.exceptions import (
    AmbiguousSymbol,
    ConfigurationError,
    InvariantViolation,
    PrototypeV3Error,
    RuleSkipped,
    ScopeMismatch,
    UnknownSymbol,
)
from prototype_v3.shared_kernel.domain.numeric import (
    DIVISION_ZERO_GUARD,
    QUANTITY_ABS_TOL,
    QUANTITY_REL_TOL,
    is_finite_number,
    quantities_equal,
    safe_div,
)
from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
from prototype_v3.shared_kernel.domain.rule_variant import ComputeFn, RuleVariant
from prototype_v3.shared_kernel.domain.solver_state import SolverState
from prototype_v3.shared_kernel.domain.value_object import ValueObject

__all__ = [
    "DIVISION_ZERO_GUARD",
    "QUANTITY_ABS_TOL",
    "QUANTITY_REL_TOL",
    "AmbiguousSymbol",
    "ComputeFn",
    "ConfigurationError",
    "InvariantViolation",
    "PrototypeV3Error",
    "QuantityRef",
    "RuleSkipped",
    "RuleVariant",
    "ScopeMismatch",
    "SolverState",
    "UnknownSymbol",
    "ValueObject",
    "is_finite_number",
    "make_signed_solve_fn",
    "make_signed_sum_fn",
    "make_unsigned_solve_fn",
    "make_unsigned_sum_fn",
    "quantities_equal",
    "safe_div",
]
