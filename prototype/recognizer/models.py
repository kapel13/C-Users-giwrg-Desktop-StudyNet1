"""
Dataclasses for the recognizer layer.

These are independent from the path_discovery models — the recognizer
produces RecognizedSteps from student text, the discovery engine produces
PathSteps from BFS exploration. The matching layer will bridge them later.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# Line classification kinds
# ---------------------------------------------------------------------------

LINE_KIND_FORMULA = "formula"
LINE_KIND_SUBSTITUTION = "substitution"
LINE_KIND_RESULT = "result"
LINE_KIND_UNKNOWN = "unknown"

VALID_KINDS = {LINE_KIND_FORMULA, LINE_KIND_SUBSTITUTION, LINE_KIND_RESULT, LINE_KIND_UNKNOWN}

# ---------------------------------------------------------------------------
# Step statuses
# ---------------------------------------------------------------------------

STATUS_MATCHED = "matched"
STATUS_LINKED = "linked"
STATUS_UNKNOWN = "unknown"
STATUS_AMBIGUOUS = "ambiguous"

VALID_STATUSES = {STATUS_MATCHED, STATUS_LINKED, STATUS_UNKNOWN, STATUS_AMBIGUOUS}


# ---------------------------------------------------------------------------
# Synonym registry entry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class QuantitySynonym:
    """Maps a canonical quantity symbol to its recognized synonyms."""
    canonical: str
    synonyms: tuple[str, ...]


# ---------------------------------------------------------------------------
# Skill pattern entry
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SkillPattern:
    """One recognizable formula pattern mapped to a SkillVariant.id."""
    variant_id: str          # must match SkillVariant.id exactly
    skill_code: str          # e.g. "kinematics.velocity"
    produced: str            # canonical quantity produced, e.g. "t"
    canonical_form: str      # human-readable, e.g. "t = (v - v0) / a"
    patterns: tuple[str, ...]  # regex patterns (pre-expansion)


# ---------------------------------------------------------------------------
# Recognition output
# ---------------------------------------------------------------------------

@dataclass
class RecognizedStep:
    """One classified line from the student's solution."""
    line_no: int             # original 1-based line number in input
    raw_text: str            # original text before normalization
    normalized_text: str     # after normalization
    kind: str                # formula | substitution | result | unknown
    status: str              # matched | linked | unknown | ambiguous
    variant_id: Optional[str] = None
    skill_code: Optional[str] = None
    produced: Optional[str] = None
    linked_to_line: Optional[int] = None  # line_no of the formula this links to
    notes: str = ""


@dataclass
class RecognitionResult:
    """Complete recognition output for a student solution."""
    steps: list[RecognizedStep] = field(default_factory=list)
    variant_chain: list[str] = field(default_factory=list)
    unknown_lines: list[int] = field(default_factory=list)
