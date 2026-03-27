"""Relation specs for cross-body constraints."""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation


_STATE_RELATION_KINDS = frozenset({"same_x", "same_y"})
_SEGMENT_RELATION_KINDS = frozenset({"same_dt"})
SUPPORTED_RELATION_KINDS = _STATE_RELATION_KINDS | _SEGMENT_RELATION_KINDS


@dataclass(frozen=True)
class RelationSpec:
    """One cross-body equality constraint.

    State-scoped (same_x, same_y): bodies share a coordinate at a phase.
    Segment-scoped (same_dt): bodies share a time interval over a segment.
    """

    kind: str
    body_a: int
    body_b: int
    phase: str         # state: where equality holds; segment: start phase
    end_phase: str = ""  # segment: end phase (required for same_dt)

    def __post_init__(self) -> None:
        if self.kind not in SUPPORTED_RELATION_KINDS:
            raise InvariantViolation(f"Unsupported relation kind: {self.kind}")
        if self.body_a <= 0 or self.body_b <= 0:
            raise InvariantViolation("Relation body indices must be positive")
        if self.body_a == self.body_b:
            raise InvariantViolation("Relation must connect distinct bodies")
        if not self.phase:
            raise InvariantViolation("Relation phase must not be empty")
        if self.kind in _SEGMENT_RELATION_KINDS and not self.end_phase:
            raise InvariantViolation(
                f"Segment relation '{self.kind}' requires end_phase"
            )
        if self.kind in _STATE_RELATION_KINDS and self.end_phase:
            raise InvariantViolation(
                f"State relation '{self.kind}' must not have end_phase"
            )
