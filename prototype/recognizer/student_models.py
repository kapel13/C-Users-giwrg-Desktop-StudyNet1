"""
Student-side schema models for the recognizer pipeline.

These models are intentionally earlier/lower-level than the existing
RecognizedStep / RecognitionResult models:

- OCR and normalization produce raw/normalized student lines
- parser and canonicalizer enrich StudentStep instances
- rule matching later maps them into StudyNet rule families / variant ids

The current regex recognizer can keep using its existing models, while the
next parser-based recognizer iteration can build on these student-facing
schemas without coupling directly to path discovery structures.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


LINE_TYPE_EQUATION = "equation"
LINE_TYPE_SUBSTITUTION = "substitution"
LINE_TYPE_FINAL_RESULT = "final_result"
LINE_TYPE_TEXT = "text"
LINE_TYPE_UNKNOWN = "unknown"

VALID_LINE_TYPES = {
    LINE_TYPE_EQUATION,
    LINE_TYPE_SUBSTITUTION,
    LINE_TYPE_FINAL_RESULT,
    LINE_TYPE_TEXT,
    LINE_TYPE_UNKNOWN,
}


@dataclass
class StudentStep:
    """One student-written step/line as it moves through the recognition pipeline."""

    line_index: int
    raw_line: str
    normalized_line: str

    line_type: str = LINE_TYPE_UNKNOWN

    parsed_ok: bool = False
    parsed_equation: Optional[str] = None
    canonical_equation: Optional[str] = None

    symbols_found: tuple[str, ...] = ()
    canonical_symbols: tuple[str, ...] = ()

    matched_rule_id: Optional[str] = None
    matched_rule_family: Optional[str] = None

    confidence: Optional[float] = None
    notes: tuple[str, ...] = ()


@dataclass
class StudentAttempt:
    """Whole student attempt container for parser/canonicalizer/matcher output."""

    exercise_id: Optional[str]
    raw_text: str

    raw_lines: tuple[str, ...]
    normalized_lines: tuple[str, ...]

    steps: tuple[StudentStep, ...] = ()

    parse_notes: tuple[str, ...] = ()
    recognition_notes: tuple[str, ...] = ()

    linear_path_rule_ids: tuple[str, ...] = ()
    linear_path_families: tuple[str, ...] = ()

    confidence: Optional[float] = None
