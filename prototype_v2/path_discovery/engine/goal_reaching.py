"""Goal reaching helpers."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.state import State


def goal_reached(state: State, goal: QuantityRef) -> bool:
    """Return True when the goal quantity is already known."""

    return state.has(goal)
