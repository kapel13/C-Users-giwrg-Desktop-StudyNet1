"""One scoped rule application — a single step in a teacher solution path.

Per ARCHITECTURE.md §"PathStep / Path / PathTree — path_discovery/domain/" +
§"Forward-compat: rule and step tagging".

The new `tags` field is reserved for the future student-side matcher cycle
(v3.x). v3.0 emits no tags from any rule generator — every PathStep produced
by the BFS has `tags=()`. The BFS copies `rule.tags` verbatim when constructing
PathSteps; the propagation contract is unconditional so that future tagged
rules flow through without engine changes.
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
