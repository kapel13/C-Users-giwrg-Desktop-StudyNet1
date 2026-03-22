"""
Parser-based line-to-rule matcher for student formula lines.

This is intentionally line-local only:
- parsed student formula line -> StudyNet rule identity

It does NOT yet perform:
- full solution trace construction
- teacher-vs-student path alignment
- checkpoint/state remapping
- DAG comparison
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from prototype.recognizer.canonical_rules import (
    CanonicalRuleFamily,
    CanonicalVariantTarget,
    get_parser_canonical_rule_families,
)
from prototype.recognizer.parser import (
    ALLOWED_SYMBOL_NAMES,
    ParsedEquationResult,
    canonical_equations_equivalent,
)
from prototype.recognizer.student_models import StudentStep


@dataclass(frozen=True)
class RuleMatchResult:
    matched: bool
    match_level: str
    variant_id: str | None = None
    skill_code: str | None = None
    produced: str | None = None
    notes: tuple[str, ...] = ()


def match_parsed_equation(parsed: ParsedEquationResult) -> RuleMatchResult:
    """Match one parsed/canonicalized equation line to a narrow StudyNet rule subset."""

    if not parsed.parsed_ok:
        return RuleMatchResult(
            matched=False,
            match_level="none",
            notes=("parsed equation is not valid",),
        )
    if parsed.parsed_equation is None or parsed.canonical_equation is None:
        return RuleMatchResult(
            matched=False,
            match_level="none",
            notes=("parsed equation is incomplete",),
        )

    family_matches = [
        family
        for family in get_parser_canonical_rule_families()
        if canonical_equations_equivalent(
            parsed.canonical_equation,
            family.relation.canonical_equation,
        )
    ]

    if not family_matches:
        return RuleMatchResult(
            matched=False,
            match_level="none",
            notes=("no parser rule match",),
        )

    if len(family_matches) > 1:
        skill_codes = tuple(family.skill_code for family in family_matches)
        return RuleMatchResult(
            matched=False,
            match_level="none",
            notes=(f"ambiguous parser family match: {skill_codes}",),
        )

    family = family_matches[0]
    isolated_symbol = _extract_isolated_target_symbol(parsed)
    variant = _variant_for_isolated_symbol(family, isolated_symbol)

    if variant is not None:
        return RuleMatchResult(
            matched=True,
            match_level="variant",
            variant_id=variant.variant_id,
            skill_code=family.skill_code,
            produced=variant.produced,
        )

    return RuleMatchResult(
        matched=True,
        match_level="family",
        skill_code=family.skill_code,
        notes=("relation-level family match without isolated target",),
    )


def apply_rule_match_to_step(step: StudentStep, match: RuleMatchResult) -> StudentStep:
    """Populate StudentStep rule-match fields from a RuleMatchResult."""

    step.matched_rule_id = match.variant_id
    step.matched_rule_family = match.skill_code
    return step


def _extract_isolated_target_symbol(parsed: ParsedEquationResult) -> str | None:
    """Return the clearly isolated canonical quantity on either side, if any."""

    lhs = parsed.lhs_text.strip() if parsed.lhs_text is not None else ""
    rhs = parsed.rhs_text.strip() if parsed.rhs_text is not None else ""

    lhs_isolated = _extract_plain_or_squared_symbol(lhs)
    rhs_isolated = _extract_plain_or_squared_symbol(rhs)

    # For school-style identity relations like "N = w", both sides are isolated.
    # In that case prefer the LHS as the student's explicit solved target.
    if lhs_isolated is not None and rhs_isolated is not None:
        return lhs_isolated

    isolated = tuple(sym for sym in (lhs_isolated, rhs_isolated) if sym is not None)
    if len(isolated) != 1:
        return None
    return isolated[0]


def _extract_plain_or_squared_symbol(text: str) -> str | None:
    if text in ALLOWED_SYMBOL_NAMES:
        return text

    squared = re.fullmatch(r"([A-Za-z_][A-Za-z_0-9]*)\^2", text)
    if squared is None:
        return None

    symbol = squared.group(1)
    return symbol if symbol in ALLOWED_SYMBOL_NAMES else None


def _variant_for_isolated_symbol(
    family: CanonicalRuleFamily,
    isolated_symbol: str | None,
) -> CanonicalVariantTarget | None:
    if isolated_symbol is None:
        return None

    matches = [variant for variant in family.variants if variant.produced == isolated_symbol]
    if len(matches) != 1:
        return None
    return matches[0]
