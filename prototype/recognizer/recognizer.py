"""
SkillRecognizer: deterministic recognition of student solution lines.

Takes multiline student text and produces a RecognitionResult with:
- Each line classified as formula / substitution / result / unknown
- Formula lines matched to exact SkillVariant.id values
- Substitution/result lines linked to their most recent formula
- variant_chain derived from matched formulas (debugging view)
- unknown_lines listing unrecognized line numbers

V1 limitations:
- Regex-first, with parser-assisted formula recognition for a narrow subset
- Supports the current kinematics, energy, and scalar-dynamics variants
- Substitution/result detection uses simple heuristics
- No OCR, no LLM fallback, no LaTeX parsing
"""

from __future__ import annotations

import re
from typing import Optional

from prototype.recognizer.matcher import match_parsed_equation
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
from prototype.recognizer.parser import is_equation_line, parse_equation_line
from prototype.recognizer.pattern_registry import get_compiled_patterns, get_quantity_symbol_candidates


# ---------------------------------------------------------------------------
# Heuristic helpers
# ---------------------------------------------------------------------------

# A "numeric RHS" is: optional sign, digits, optional decimal, optional trailing unit text
_NUMERIC_VALUE_RE = re.compile(
    r"^[a-zA-Zα-ωΑ-Ω_0-9]+"
    r"\s*=\s*"
    r"[-+]?\d+\.?\d*"
    r"(?:\s*[a-zA-Z/^0-9]+)?$"
)

# A "numeric substitution" has = and the RHS contains at least one digit
# and at least one arithmetic operator or parenthesis
_SUBSTITUTION_RE = re.compile(
    r"^[a-zA-Zα-ωΑ-Ω_0-9]+"
    r"\s*=\s*"
    r".*\d.*"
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
    rhs = line.split("=", 1)[1] if "=" in line else ""
    has_operator = bool(re.search(r"[+\-*/^(]", rhs))
    has_digit = bool(re.search(r"\d", rhs))
    return has_operator and has_digit


def _resolve_linked_symbol(
    sym: str,
    last_formula_by_produced: dict[str, int],
) -> tuple[str, int] | None:
    """Resolve one surface symbol to the most recent compatible formula target."""

    candidates = get_quantity_symbol_candidates(sym)
    if not candidates:
        return None

    ranked = [
        (candidate, last_formula_by_produced[candidate])
        for candidate in candidates
        if candidate in last_formula_by_produced
    ]
    if not ranked:
        return None

    return max(ranked, key=lambda item: item[1])


# ---------------------------------------------------------------------------
# SkillRecognizer
# ---------------------------------------------------------------------------


class SkillRecognizer:
    """Rule-based recognizer for student solution text."""

    def __init__(self) -> None:
        self._compiled = get_compiled_patterns()

    def recognize_text(self, text: str) -> RecognitionResult:
        """Recognize a multiline student solution."""

        raw_lines = text.split("\n")
        steps: list[RecognizedStep] = []

        # Maps canonical produced symbol -> line_no of the formula step.
        last_formula_by_produced: dict[str, int] = {}

        for i, raw in enumerate(raw_lines):
            line_no = i + 1
            stripped = raw.strip()
            if not stripped:
                continue

            normalized = normalize_line(stripped)

            # Parser-assisted path is attempted only for simple equation lines
            # and only wins on clean variant-level matches.
            parser_match = self._match_formula_with_parser(normalized)
            if parser_match is not None:
                step = self._make_matched_formula_step(
                    line_no=line_no,
                    raw_text=stripped,
                    normalized=normalized,
                    variant_id=parser_match[0],
                    skill_code=parser_match[1],
                    produced=parser_match[2],
                )
                steps.append(step)
                last_formula_by_produced[parser_match[2]] = line_no
                continue

            matches = self._match_formula(normalized)

            if len(matches) == 1:
                pattern = matches[0]
                step = self._make_matched_formula_step(
                    line_no=line_no,
                    raw_text=stripped,
                    normalized=normalized,
                    variant_id=pattern.variant_id,
                    skill_code=pattern.skill_code,
                    produced=pattern.produced,
                )
                steps.append(step)
                last_formula_by_produced[pattern.produced] = line_no

            elif len(matches) > 1:
                variant_ids = [m.variant_id for m in matches]
                steps.append(
                    RecognizedStep(
                        line_no=line_no,
                        raw_text=stripped,
                        normalized_text=normalized,
                        kind=LINE_KIND_FORMULA,
                        status=STATUS_AMBIGUOUS,
                        notes=f"ambiguous: {variant_ids}",
                    )
                )

            else:
                steps.append(
                    self._classify_non_formula(
                        line_no,
                        stripped,
                        normalized,
                        last_formula_by_produced,
                    )
                )

        variant_chain = [
            s.variant_id
            for s in steps
            if s.kind == LINE_KIND_FORMULA and s.status == STATUS_MATCHED and s.variant_id is not None
        ]
        unknown_lines = [s.line_no for s in steps if s.status == STATUS_UNKNOWN]

        return RecognitionResult(
            steps=steps,
            variant_chain=variant_chain,
            unknown_lines=unknown_lines,
        )

    def _match_formula(self, normalized: str) -> list[SkillPattern]:
        """Try to match a normalized line against all regex skill patterns."""

        matches: list[SkillPattern] = []
        for pattern, compiled_list in self._compiled:
            for regex in compiled_list:
                if regex.match(normalized):
                    matches.append(pattern)
                    break
        return matches

    def _match_formula_with_parser(self, normalized: str) -> tuple[str, str, str] | None:
        """Try parser-assisted matching for supported equation-line variants.

        Family-only, ambiguous, parse-failure, or no-match outcomes fall back to
        the existing regex formula recognizer.
        """

        if not is_equation_line(normalized):
            return None

        parsed = parse_equation_line(normalized)
        if not parsed.parsed_ok:
            return None

        match = match_parsed_equation(parsed)
        if (
            not match.matched
            or match.match_level != "variant"
            or match.variant_id is None
            or match.skill_code is None
            or match.produced is None
        ):
            return None

        return (match.variant_id, match.skill_code, match.produced)

    def _make_matched_formula_step(
        self,
        *,
        line_no: int,
        raw_text: str,
        normalized: str,
        variant_id: str,
        skill_code: str,
        produced: str,
    ) -> RecognizedStep:
        return RecognizedStep(
            line_no=line_no,
            raw_text=raw_text,
            normalized_text=normalized,
            kind=LINE_KIND_FORMULA,
            status=STATUS_MATCHED,
            variant_id=variant_id,
            skill_code=skill_code,
            produced=produced,
        )

    def _classify_non_formula(
        self,
        line_no: int,
        raw_text: str,
        normalized: str,
        last_formula_by_produced: dict[str, int],
    ) -> RecognizedStep:
        """Classify a line that did not match any formula path."""

        lhs = _extract_lhs_symbol(normalized)

        if lhs is not None:
            resolved = _resolve_linked_symbol(lhs, last_formula_by_produced)
            if resolved is not None:
                canonical, formula_line = resolved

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

                if _is_numeric_substitution(normalized):
                    return RecognizedStep(
                        line_no=line_no,
                        raw_text=raw_text,
                        normalized_text=normalized,
                        kind=LINE_KIND_SUBSTITUTION,
                        status=STATUS_LINKED,
                        produced=canonical,
                        linked_to_line=formula_line,
                    )

        return RecognizedStep(
            line_no=line_no,
            raw_text=raw_text,
            normalized_text=normalized,
            kind=LINE_KIND_UNKNOWN,
            status=STATUS_UNKNOWN,
        )
