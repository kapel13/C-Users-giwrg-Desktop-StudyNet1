"""
One scoped rule application — a single step in a teacher solution path.

STATUS: EXTENDED in prototype_v3 (new `tags` field).

SOURCE: prototype_v2/path_discovery/domain/path_step.py

Shape (v3):
    @dataclass(frozen=True)
    class PathStep:
        variant_id: str
        family: str
        produced: QuantityRef
        produced_value: float
        formula_text: str = ""
        tags: tuple[str, ...] = ()       # ← NEW in v3

Tags propagation contract: the BFS engine, when firing a rule and
constructing a PathStep, copies `rule.tags` verbatim — no transformation,
no filtering. v3.0 always produces `tags=()` (no rule generator emits
tags). The propagation logic is unconditional so that future tagged
rules flow through without engine changes.

Why kept as a forward-compat field even though no v3.0 generator uses
it: retrofitting an extra field onto PathStep later would require
touching the BFS path_tree_builder, every persisted PathTree (B1
JSON schema), and every matcher consumer. Cost of adding now = one
field with default; cost of adding later = whole-codebase migration.
See ARCHITECTURE.md §"Forward-compat: rule and step tagging" and
§"Implications for v3.0" #3.

Import change (v2 → v3):
  # v2 — PathStep imported physics-coupled QuantityRef
  from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
  # v3 — PathStep uses generic shared_kernel primitive (subject-agnostic
  # solver, design goal #1, CI-enforced via test_import_graph.py Guard 1)
  from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef
"""
