"""Immutable solver state container.

Per ARCHITECTURE.md §"Core Data Structures" → SolverState + §RQ-3.

Renamed from v2's `State` for clarity. Holds the set of currently-known
quantities for the BFS. Frozen dataclass with structural-equality semantics:
two SolverStates with the same dict contents compare equal and produce the
same `signature()`.

`merge()` is used by the multi-goal orchestrator to layer per-goal
`extra_known` overrides on top of the shared base state without mutating
the original. Extras win on key collision — intentional override behaviour
for parameter-variation sub-questions; Stage 2 emits a warning when a
collision is detected but does NOT prevent the override.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef


@dataclass(frozen=True)
class SolverState:
    """Immutable map of QuantityRef → known float value."""

    quantities: Mapping[QuantityRef, float] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Membership
    # ------------------------------------------------------------------
    def has(self, ref: QuantityRef) -> bool:
        return ref in self.quantities

    def has_all(self, refs: tuple[QuantityRef, ...]) -> bool:
        return all(r in self.quantities for r in refs)

    def get(self, ref: QuantityRef) -> float:
        return self.quantities[ref]

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def with_quantity(self, ref: QuantityRef, value: float) -> SolverState:
        """Return a new SolverState that adds (or overwrites) a single quantity."""
        new_qs = dict(self.quantities)
        new_qs[ref] = value
        return SolverState(quantities=new_qs)

    def merge(self, extras: Mapping[str, float]) -> SolverState:
        """Layer per-goal `extra_known` on top of this state.

        `extras` keys are render strings (as authored by the LLM in
        `GoalSpec.extra_known`); we round-trip them through
        `QuantityRef.from_render` to convert to typed keys. Extras WIN on
        key collision — this is intentional behaviour for parameter-
        variation sub-questions (e.g. α with μ=0.3 vs β with μ=0.5).
        """
        new_qs = dict(self.quantities)
        for render_key, value in extras.items():
            new_qs[QuantityRef.from_render(render_key)] = value
        return SolverState(quantities=new_qs)

    # ------------------------------------------------------------------
    # Identity / signature
    # ------------------------------------------------------------------
    def signature(self) -> str:
        """Deterministic identity string used for cycle-detection.

        Sorts entries by render string so two SolverStates with the same
        contents produce identical signatures regardless of insertion order.
        Renders values with full repr precision so close-but-not-equal
        floats remain distinguishable.
        """
        rendered = sorted((q.render(), v) for q, v in self.quantities.items())
        return "|".join(f"{key}={value!r}" for key, value in rendered)
