"""Public DTOs for the student_input_parser bounded context."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RecognizedSurface:
    """A parser-local recognized student surface form."""

    surface_id: str
    normalized_text: str


@dataclass(frozen=True)
class ParsedPhysicsStep:
    """A parsed student line plus its bound scoped-physics interpretation."""

    index: int
    raw_text: str
    normalized_text: str
    recognized: bool
    recognition_mode: str = ""
    recognition_issue_code: str = ""
    interpreted_text: str = ""
    surface_id: str = ""
    variant_id: str = ""
    family: str = ""
    needs: tuple[str, ...] = field(default_factory=tuple)
    produces: str = ""
    canonical_variant_ids: tuple[str, ...] = field(default_factory=tuple)
    match_variant_ids: tuple[str, ...] = field(default_factory=tuple)
