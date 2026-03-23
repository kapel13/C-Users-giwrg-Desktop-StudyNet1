"""Path step model."""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef


@dataclass(frozen=True)
class PathStep:
    """One scoped rule application."""

    variant_id: str
    family: str
    produced: QuantityRef
    produced_value: float
    formula_text: str = ""
