"""Generic normalized student-step contract."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StudentStep:
    """One raw/normalized line of student work."""

    index: int
    raw_text: str
    normalized_text: str
