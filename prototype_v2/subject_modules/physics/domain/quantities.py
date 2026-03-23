"""Helpers for building scoped physics quantities."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef


def gravity() -> QuantityRef:
    """Global gravity quantity."""

    return QuantityRef("g")


def body_constant(name: str, body: int) -> QuantityRef:
    """Create a body-scoped constant such as m_b1."""

    return QuantityRef(name=name, body=body)


def state(name: str, phase: str, body: int) -> QuantityRef:
    """Create a state-scoped quantity."""

    return QuantityRef(name=name, phase=phase, body=body)


def segment(name: str, start_phase: str, end_phase: str, body: int) -> QuantityRef:
    """Create a segment-scoped quantity."""

    return QuantityRef(name=name, phase=start_phase, end_phase=end_phase, body=body)
