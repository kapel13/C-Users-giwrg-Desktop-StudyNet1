"""Scoped quantity references for the new physics core."""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation
from prototype_v2.shared_kernel.domain.value_object import ValueObject


@dataclass(frozen=True)
class QuantityRef(ValueObject):
    """Reference to a global, state, or segment quantity."""

    name: str
    phase: str | None = None
    body: int | None = None
    end_phase: str | None = None

    def __post_init__(self) -> None:
        if not self.name:
            raise InvariantViolation("QuantityRef.name must not be empty")
        if self.end_phase is not None and self.phase is None:
            raise InvariantViolation("Segment quantities need both phase and end_phase")
        if self.phase is not None and self.body is None:
            raise InvariantViolation("Scoped quantities need a body index")
        if self.body is not None and self.body <= 0:
            raise InvariantViolation("body index must be positive")
        if self.phase is None and self.end_phase is not None:
            raise InvariantViolation("Global/body constants cannot carry end_phase scope")

    @property
    def is_global(self) -> bool:
        return self.phase is None and self.end_phase is None and self.body is None

    @property
    def is_body_constant(self) -> bool:
        return self.phase is None and self.end_phase is None and self.body is not None

    @property
    def is_segment(self) -> bool:
        return self.end_phase is not None

    def render(self) -> str:
        """Render a stable debug id."""

        if self.is_global:
            return self.name
        if self.is_body_constant:
            return f"{self.name}_b{self.body}"
        if self.is_segment:
            return f"{self.name}_{self.phase}_{self.end_phase}_b{self.body}"
        return f"{self.name}_{self.phase}_b{self.body}"
