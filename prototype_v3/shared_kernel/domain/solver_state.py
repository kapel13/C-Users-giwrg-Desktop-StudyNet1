"""Immutable solver state container.

Per ARCHITECTURE.md §"Core Data Structures" → SolverState + §RQ-3 +
PR-13e (`implied_keys` annotation for smart-givens preloading).

Renamed from v2's `State` for clarity. Holds the set of currently-known
quantities for the BFS. Frozen dataclass with structural-equality semantics:
two SolverStates with the same dict contents compare equal and produce the
same `signature()`.

`merge()` is used by the multi-goal orchestrator to layer per-goal
`extra_known` overrides on top of the shared base state without mutating
the original. Extras win on key collision — intentional override behaviour
for parameter-variation sub-questions; Stage 2 emits a warning when a
collision is detected but does NOT prevent the override.

`implied_keys` (PR-13e) annotates which entries in `quantities` were
preloaded by `givens_preloader` from regime tags or phase events (i.e.
implied givens — facts a student treats as auxiliary background, never
as derivation steps) vs facts read directly from `exercise.known`. The
BFS engine never reads this field; it is consumed at `Path.from_steps`
time to split `PathDAG.initial_inputs` into `explicit_inputs` and
`implied_inputs`. `with_quantity` always returns a state with the new
quantity NOT in `implied_keys` (newly produced quantities are
derivations, not implied givens).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from prototype_v3.shared_kernel.domain.quantity_ref import QuantityRef


@dataclass(frozen=True)
class SolverState:
    """Immutable map of QuantityRef → known float value."""

    quantities: Mapping[QuantityRef, float] = field(default_factory=dict)
    implied_keys: frozenset[QuantityRef] = field(default_factory=frozenset)  # PR-13e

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
        """Return a new SolverState that adds (or overwrites) a single quantity.

        `implied_keys` is preserved verbatim — newly produced quantities are
        BFS derivations, not implied givens, so they MUST NOT be added to
        the implied set even if the produced ref happens to match an existing
        implied key (which the BFS prevents anyway via state.has(produces)).
        """
        new_qs = dict(self.quantities)
        new_qs[ref] = value
        return SolverState(quantities=new_qs, implied_keys=self.implied_keys)

    def merge(self, extras: Mapping[str, float]) -> SolverState:
        """Layer per-goal `extra_known` on top of this state.

        `extras` keys are render strings (as authored by the LLM in
        `GoalSpec.extra_known`); we round-trip them through
        `QuantityRef.from_render` to convert to typed keys. Extras WIN on
        key collision — this is intentional behaviour for parameter-
        variation sub-questions (e.g. α with μ=0.3 vs β with μ=0.5).

        Per-goal extras are explicit givens from the exercise statement,
        NOT implied givens. So if an extra overrides a key that was
        previously implied (e.g. a regime preloaded `μ=0.3` and the goal
        spec overrides to `μ=0.5`), the override REMOVES the key from
        `implied_keys`: the new value is now explicit, and the matcher
        must treat student omission of it as a real error rather than
        an implicit auxiliary fact (post-implementation review finding
        1.6, closed by PR-A3).

        Other implied keys (those not overridden in `extras`) are
        preserved unchanged.
        """
        new_qs = dict(self.quantities)
        overridden_keys: set[QuantityRef] = set()
        for render_key, value in extras.items():
            ref = QuantityRef.from_render(render_key)
            new_qs[ref] = value
            overridden_keys.add(ref)
        return SolverState(
            quantities=new_qs,
            implied_keys=self.implied_keys - overridden_keys,
        )

    # ------------------------------------------------------------------
    # Identity / signature
    # ------------------------------------------------------------------
    def signature(self) -> str:
        """Deterministic identity string used for cycle-detection.

        Sorts entries by render string so two SolverStates with the same
        contents produce identical signatures regardless of insertion order.
        Renders values with full repr precision so close-but-not-equal
        floats remain distinguishable.

        `implied_keys` is intentionally NOT part of the signature — it is
        metadata for the matcher, not part of state identity. Two states
        with the same quantities but different implied_keys produce the
        same signature (BFS cycle detection sees them as identical).
        """
        rendered = sorted((q.render(), v) for q, v in self.quantities.items())
        return "|".join(f"{key}={value!r}" for key, value in rendered)
