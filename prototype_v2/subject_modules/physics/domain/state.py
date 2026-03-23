"""Scoped state container for the new physics core."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef


@dataclass(frozen=True)
class State:
    """Known quantities at a point in the scoped solver."""

    quantities: dict[QuantityRef, float] = field(default_factory=dict)

    def has(self, ref: QuantityRef) -> bool:
        return ref in self.quantities

    def has_all(self, refs: tuple[QuantityRef, ...]) -> bool:
        return all(ref in self.quantities for ref in refs)

    def get(self, ref: QuantityRef) -> float:
        return self.quantities[ref]

    def with_quantity(self, ref: QuantityRef, value: float) -> "State":
        return State(quantities={**self.quantities, ref: value})

    def signature(self) -> str:
        """Stable signature used for cycle detection."""

        def _normalize(value: float) -> str:
            if abs(value) < 1e-12:
                value = 0.0
            return f"{value:.12g}"

        return "|".join(
            f"{ref.render()}={_normalize(self.quantities[ref])}"
            for ref in sorted(self.quantities, key=lambda item: item.render())
        )
