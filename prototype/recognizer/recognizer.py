"""
SkillRecognizer — rule-based, deterministic recognition of student solution lines.

Takes multiline student text and produces a RecognitionResult with:
- Each line classified as formula / substitution / result / unknown
- Formula lines matched to exact SkillVariant.id values
- Substitution/result lines linked to their most recent formula
- variant_chain derived from matched formulas (debugging view)
- unknown_lines listing unrecognized line numbers

V1 limitations:
- Regex-based only, no symbolic parsing
- Only supports 1D kinematics + energy variants from skill_rules.py
- Substitution/result detection uses simple heuristics
- No OCR, no LLM fallback, no LaTeX parsing
"""

from __future__ import annotations

import re
from typing import Optional

from prototype.recognizer.models import (
    LINE_KIND_FORMULA,
    LINE_KIND_RESULT,
    LINE_KIND_SUBSTITUTION,
    LINE_KIND_UNKNOWN,
    STATUS_AMBIGUOUS,
    STATUS_LINKED,
    STATUS_MATCHED,
    STATUS_UNKNOWN,
    RecognitionResult,
    RecognizedStep,
    SkillPattern,
)
from prototype.recognizer.normalizer import normalize_line
from prototype.recognizer.pattern_registry import get_compiled_patterns


# ---------------------------------------------------------------------------
# Heuristic helpers
# ---------------------------------------------------------------------------

# A "numeric RHS" is: optional sign, digits, optional decimal, optional trailing unit text
_NUMERIC_VALUE_RE = re.compile(
    r"^[a-zA-Zα-ωΑ-Ω_0-9]+"       # LHS variable
    r"\s*=\s*"
    r"[-+]?\d+\.?\d*"               # numeric value
    r"(?:\s*[a-zA-Z/^0-9]+)?$"      # optional unit (² already normalized to ^2)
)

# A "numeric substitution" has = and the RHS contains at least one digit
# and at least one arithmetic operator or parenthesis
_SUBSTITUTION_RE = re.compile(
    r"^[a-zA-Zα-ωΑ-Ω_0-9]+"       # LHS variable
    r"\s*=\s*"
    r".*\d.*"                        # RHS has digits
)


def _extract_lhs_symbol(line: str) -> Optional[str]:
    """Extract the LHS symbol from a 'symbol = ...' line."""
    m = re.match(r"^([a-zA-Zα-ωΑ-Ω_]+[0-9]*)\s*=", line)
    if m:
        return m.group(1).strip()
    return None


def _is_numeric_result(line: str) -> bool:
    """Check if the line is 'symbol = <single numeric value>'."""
    return bool(_NUMERIC_VALUE_RE.match(line))


def _is_numeric_substitution(line: str) -> bool:
    """Check if the line is 'symbol = <expression with numbers>'."""
    if not _SUBSTITUTION_RE.match(line):
        return False
    # Must have at least one operator to not be just a plain assignment
    rhs = line.split("=", 1)[1] if "=" in line else ""
    has_operator = bool(re.search(r"[+\-*/^(]", rhs))
    has_digit = bool(re.search(r"\d", rhs))
    return has_operator and has_digit


def _normalize_symbol_to_canonical(sym: str) -> Optional[str]:
    """Map a student-written symbol to its canonical quantity name.

    Uses the synonym registry to resolve aliases.
    Case-insensitive for Latin characters to stay consistent with
    the IGNORECASE flag used in formula pattern matching.
    """
    from prototype.recognizer.pattern_registry import QUANTITY_SYNONYMS

    sym_lower = sym.lower()
    for qs in QUANTITY_SYNONYMS:
        for s in qs.synonyms:
            if s.lower() == sym_lower:
                return qs.canonical
    return None


# ---------------------------------------------------------------------------
# SkillRecognizer
# ---------------------------------------------------------------------------

class SkillRecognizer:
    """Rule-based recognizer for student solution text.

    Usage:
        recognizer = SkillRecognizer()
        result = recognizer.recognize_text(student_text)
    """

    def __init__(self) -> None:
        self._compiled = get_compiled_patterns()

    def recognize_text(self, text: str) -> RecognitionResult:
        """Recognize a multiline student solution.

        Returns a RecognitionResult with classified steps, variant_chain,
        and unknown line numbers.
        """
        raw_lines = text.split("\n")
        steps: list[RecognizedStep] = []

        # Track the most recent matched formula per produced symbol
        # Maps canonical produced symbol → line_no of the formula step
        last_formula_by_produced: dict[str, int] = {}

        for i, raw in enumerate(raw_lines):
            line_no = i + 1  # 1-based
            stripped = raw.strip()

            # Skip blank lines entirely
            if not stripped:
                continue

            normalized = normalize_line(stripped)

            # Try formula matching first
            matches = self._match_formula(normalized)

            if len(matches) == 1:
                # Exactly one match — confident formula
                pattern = matches[0]
                step = RecognizedStep(
                    line_no=line_no,
                    raw_text=stripped,
                    normalized_text=normalized,
                    kind=LINE_KIND_FORMULA,
                    status=STATUS_MATCHED,
                    variant_id=pattern.variant_id,
                    skill_code=pattern.skill_code,
                    produced=pattern.produced,
                )
                steps.append(step)
                last_formula_by_produced[pattern.produced] = line_no

            elif len(matches) > 1:
                # Multiple matches — ambiguous
                variant_ids = [m.variant_id for m in matches]
                step = RecognizedStep(
                    line_no=line_no,
                    raw_text=stripped,
                    normalized_text=normalized,
                    kind=LINE_KIND_FORMULA,
                    status=STATUS_AMBIGUOUS,
                    notes=f"ambiguous: {variant_ids}",
                )
                steps.append(step)

            else:
                # No formula match — try substitution/result linking
                step = self._classify_non_formula(
                    line_no, stripped, normalized,
                    last_formula_by_produced,
                )
                steps.append(step)

        # Build derived views
        variant_chain = [
            s.variant_id for s in steps
            if s.kind == LINE_KIND_FORMULA and s.status == STATUS_MATCHED
            and s.variant_id is not None
        ]
        unknown_lines = [
            s.line_no for s in steps
            if s.status == STATUS_UNKNOWN
        ]

        return RecognitionResult(
            steps=steps,
            variant_chain=variant_chain,
            unknown_lines=unknown_lines,
        )

    def _match_formula(self, normalized: str) -> list[SkillPattern]:
        """Try to match a normalized line against all skill patterns.

        Returns list of matching SkillPatterns (0, 1, or more).
        """
        matches: list[SkillPattern] = []
        for pattern, compiled_list in self._compiled:
            for regex in compiled_list:
                if regex.match(normalized):
                    matches.append(pattern)
                    break  # one match per pattern is enough
        return matches

    def _classify_non_formula(
        self,
        line_no: int,
        raw_text: str,
        normalized: str,
        last_formula_by_produced: dict[str, int],
    ) -> RecognizedStep:
        """Classify a line that didn't match any formula pattern.

        Tries substitution and result linking, falls back to unknown.
        """
        lhs = _extract_lhs_symbol(normalized)

        if lhs is not None:
            canonical = _normalize_symbol_to_canonical(lhs)
            if canonical and canonical in last_formula_by_produced:
                formula_line = last_formula_by_produced[canonical]

                if _is_numeric_result(normalized):
                    return RecognizedStep(
                        line_no=line_no,
                        raw_text=raw_text,
                        normalized_text=normalized,
                        kind=LINE_KIND_RESULT,
                        status=STATUS_LINKED,
                        produced=canonical,
                        linked_to_line=formula_line,
                    )
                elif _is_numeric_substitution(normalized):
                    return RecognizedStep(
                        line_no=line_no,
                        raw_text=raw_text,
                        normalized_text=normalized,
                        kind=LINE_KIND_SUBSTITUTION,
                        status=STATUS_LINKED,
                        produced=canonical,
                        linked_to_line=formula_line,
                    )

        # Nothing recognized
        return RecognizedStep(
            line_no=line_no,
            raw_text=raw_text,
            normalized_text=normalized,
            kind=LINE_KIND_UNKNOWN,
            status=STATUS_UNKNOWN,
        )
