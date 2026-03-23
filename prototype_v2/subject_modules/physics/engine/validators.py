"""Small validators for scoped physics values."""

from __future__ import annotations

import math


def is_finite_number(value: float) -> bool:
    """Return True when a computed value is finite."""

    return math.isfinite(value)
