"""Shared rule dataclasses for the scoped physics core."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef

ComputeFn = Callable[..., float]


@dataclass(frozen=True)
class RuleVariant:
    """One deterministic scoped rule."""

    id: str
    family: str
    needs: tuple[QuantityRef, ...]
    produces: QuantityRef
    compute_fn: ComputeFn
    formula_text: str = ""
    input_names: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.input_names and len(self.input_names) != len(self.needs):
            raise ValueError("input_names must align 1:1 with needs")
