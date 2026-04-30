"""Shared value object helpers.

Marker base class for immutable value objects. Subclasses must use
@dataclass(frozen=True) so equality and hashing work without manual code.
Carried over verbatim from prototype_v2.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ValueObject:
    """Marker base class for immutable value objects."""
