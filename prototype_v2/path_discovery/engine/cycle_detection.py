"""Cycle detection helpers for path discovery."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.state import State


def state_signature(state: State) -> str:
    """Return the stable state signature."""

    return state.signature()
