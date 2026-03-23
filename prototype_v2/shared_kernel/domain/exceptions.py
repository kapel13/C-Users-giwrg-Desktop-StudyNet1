"""Shared exceptions for prototype_v2."""

from __future__ import annotations


class PrototypeV2Error(Exception):
    """Base exception for prototype_v2."""


class InvariantViolation(PrototypeV2Error):
    """Raised when a value object or entity invariant is broken."""
