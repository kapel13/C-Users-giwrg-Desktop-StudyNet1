"""One scoped rule application — a single step in a teacher solution path.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/" +
§"Forward-compat: rule and step tagging" + PR-13c (rule_needs propagation
for matcher-ready PathDAG construction).

Propagation contract:
  - `tags`: copied verbatim from `RuleVariant.tags` (PR-02). Empty in v3.0;
            populated by future student-side cycle.
  - `rule_needs`: copied verbatim from `RuleVariant.needs` (PR-13c). Lets
                  `Path.from_steps` build the DAG without re-looking-up the
                  rule library. Empty default keeps direct construction
                  (used in legacy unit tests) ergonomic.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v3.shared_kernel.domain import QuantityRef


@dataclass(frozen=True)
class PathStep:
    """One application of a rule along a teacher solution path."""

    variant_id: str
    family: str
    produced: QuantityRef
    produced_value: float
    formula_text: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)
    rule_needs: tuple[QuantityRef, ...] = field(default_factory=tuple)
