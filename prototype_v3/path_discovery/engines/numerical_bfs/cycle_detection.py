"""Cycle detection helper for the BFS engine.

Per ARCHITECTURE.md §"Cycle detection — derivation fingerprint, not state signature".

The fingerprint compares **the set of rule IDs already applied along the path**,
not the resulting state's quantities. Properties:

- Two paths reaching identical states via DIFFERENT rule chains are treated
  as DISTINCT (this is the explicit path multiplicity the system is built
  for — pedagogical diversity).
- Two paths applying the SAME set of rules in different order are treated
  as EQUIVALENT (logically the same derivation).

The frozenset is computed from `step.variant_id` only — `produced_value`,
`formula_text`, and `tags` do not participate. Variant IDs are stable
across runs (per the variant_id stability contract in §"PathTree
persistence format"), so the fingerprint is deterministic.
"""

from __future__ import annotations

from prototype_v3.path_discovery.domain import PathStep


def derivation_fingerprint(steps: tuple[PathStep, ...]) -> frozenset[str]:
    """Return the order-independent fingerprint for a path's step sequence."""
    return frozenset(step.variant_id for step in steps)
