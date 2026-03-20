"""
Formula-block builder for student solution recognition.

This layer groups contiguous student lines under matched formula steps and
infers the effective solved variant at block level.

Why this exists:
- a student's first formula line may match one variant surface form
- but the subsequent substitution/result lines may reveal that they actually
  solved for a different quantity in the same family

Example:
    v = v0 + a*t
    5 = v0 + 3*1
    2 = v0

The formula line itself looks like kin_vel_solve_v, but the block's final
isolated target is v0, so the effective variant is kin_vel_solve_v0.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from prototype.path_discovery.skill_rules import get_all_skill_variants
from prototype.recognizer.models import (
    LINE_KIND_FORMULA,
    LINE_KIND_RESULT,
    LINE_KIND_SUBSTITUTION,
    STATUS_LINKED,
    STATUS_MATCHED,
    RecognitionResult,
    RecognizedStep,
)
from prototype.recognizer.pattern_registry import QUANTITY_SYNONYMS


_ISOLATED_SYMBOL_RE = re.compile(r"^[A-Za-zα-ωΑ-Ω_Δ]+[0-9]*$")
_SYMBOL_TOKEN_RE = re.compile(r"[A-Za-zα-ωΑ-Ω_Δ]+[0-9]*")


@dataclass(frozen=True)
class FormulaBlock:
    formula_line_no: int
    line_nos: tuple[int, ...]
    steps: tuple[RecognizedStep, ...]
    skill_code: str
    base_variant_id: str
    base_produced: str | None
    effective_variant_id: str
    effective_produced: str | None
    notes: tuple[str, ...] = ()


def build_formula_blocks(result: RecognitionResult) -> tuple[FormulaBlock, ...]:
    """Group student lines into conceptual formula blocks.

    Conservative same-family rewrite merging is supported:
    - if a matched formula is followed by another matched formula in the same
      family
    - and the first one has not yet formed its own solve trail
    then the later formula becomes the active solve form for the same block.
    """

    steps = list(result.steps)
    blocks: list[FormulaBlock] = []
    idx = 0

    while idx < len(steps):
        step = steps[idx]
        if not _is_formula_block_start(step):
            idx += 1
            continue

        active_formula_idx, next_formula_idx = _resolve_block_span(steps, idx)
        active_formula = steps[active_formula_idx]
        block_steps = tuple(steps[idx:next_formula_idx])
        effective_variant_id, effective_produced, notes = _infer_effective_variant(
            block_steps,
            active_formula,
        )

        blocks.append(
            FormulaBlock(
                formula_line_no=active_formula.line_no,
                line_nos=tuple(s.line_no for s in block_steps),
                steps=block_steps,
                skill_code=active_formula.skill_code or "",
                base_variant_id=active_formula.variant_id or "",
                base_produced=active_formula.produced,
                effective_variant_id=effective_variant_id,
                effective_produced=effective_produced,
                notes=notes,
            )
        )

        idx = next_formula_idx

    return tuple(blocks)


def _is_formula_block_start(step: RecognizedStep) -> bool:
    return step.kind == LINE_KIND_FORMULA and step.status == STATUS_MATCHED and step.variant_id is not None


def _find_next_formula_start_index(steps: list[RecognizedStep], start_index: int) -> int:
    for idx in range(start_index, len(steps)):
        if _is_formula_block_start(steps[idx]):
            return idx
    return len(steps)


def _resolve_block_span(steps: list[RecognizedStep], start_index: int) -> tuple[int, int]:
    """Return (active_formula_idx, block_end_idx) for one conceptual block."""

    active_formula_idx = start_index
    scan_index = start_index + 1

    while scan_index < len(steps):
        if not _is_formula_block_start(steps[scan_index]):
            scan_index += 1
            continue

        current_formula = steps[active_formula_idx]
        next_formula = steps[scan_index]
        if (
            next_formula.skill_code == current_formula.skill_code
            and not _has_completed_solve_trail(steps, active_formula_idx, scan_index)
        ):
            active_formula_idx = scan_index
            scan_index += 1
            continue

        break

    return active_formula_idx, scan_index


def _has_completed_solve_trail(
    steps: list[RecognizedStep],
    formula_index: int,
    next_formula_index: int,
) -> bool:
    """A formula owns a completed trail only after linked substitution/result work."""

    formula_line_no = steps[formula_index].line_no
    for step in steps[formula_index + 1:next_formula_index]:
        if (
            step.status == STATUS_LINKED
            and step.kind in {LINE_KIND_SUBSTITUTION, LINE_KIND_RESULT}
            and step.linked_to_line == formula_line_no
        ):
            return True
    return False


def _infer_effective_variant(
    block_steps: tuple[RecognizedStep, ...],
    active_formula: RecognizedStep,
) -> tuple[str, str | None, tuple[str, ...]]:
    base_variant_id = active_formula.variant_id or ""
    base_produced = active_formula.produced
    skill_code = active_formula.skill_code or ""

    variant_lookup = _variants_by_family_and_target(skill_code)
    active_formula_index = next(
        idx for idx, step in enumerate(block_steps)
        if step.line_no == active_formula.line_no
    )
    trailing_steps = block_steps[active_formula_index + 1:]

    for idx in range(len(trailing_steps) - 1, -1, -1):
        step = trailing_steps[idx]
        isolated_symbol = _extract_isolated_canonical_symbol(step.normalized_text)
        if isolated_symbol is None:
            continue

        candidate_variant_id = variant_lookup.get(isolated_symbol)
        if candidate_variant_id is None:
            continue

        if candidate_variant_id == base_variant_id:
            return candidate_variant_id, isolated_symbol, ()

        if not _has_target_solve_evidence(
            trailing_steps[:idx],
            step,
            active_formula.line_no,
            isolated_symbol,
        ):
            continue

        return (
            candidate_variant_id,
            isolated_symbol,
            (
                f"effective variant inferred from block target {isolated_symbol!r}",
            ),
        )

    return base_variant_id, base_produced, ()


def _variants_by_family_and_target(skill_code: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for variant in get_all_skill_variants():
        if variant.skill_code != skill_code:
            continue
        mapping[variant.produces] = variant.id
    return mapping


def _extract_isolated_canonical_symbol(line: str) -> str | None:
    if line.count("=") != 1:
        return None

    lhs, rhs = (part.strip() for part in line.split("=", 1))
    lhs_canonical = _canonicalize_isolated_symbol(lhs)
    rhs_canonical = _canonicalize_isolated_symbol(rhs)

    isolated = tuple(symbol for symbol in (lhs_canonical, rhs_canonical) if symbol is not None)
    if len(isolated) != 1:
        return None
    return isolated[0]


def _has_target_solve_evidence(
    previous_steps: tuple[RecognizedStep, ...],
    terminal_step: RecognizedStep,
    active_formula_line_no: int,
    target_symbol: str,
) -> bool:
    """Require a real solve trail before promoting a new target.

    Strong evidence can come from:
    - linked substitution/result steps for the target
    - earlier numeric work in the block that mentions the target
    """

    if (
        terminal_step.status == STATUS_LINKED
        and terminal_step.linked_to_line == active_formula_line_no
        and terminal_step.produced == target_symbol
    ):
        return True

    return any(
        _step_supports_target(step, active_formula_line_no, target_symbol)
        for step in previous_steps
    )


def _step_supports_target(
    step: RecognizedStep,
    active_formula_line_no: int,
    target_symbol: str,
) -> bool:
    if (
        step.status == STATUS_LINKED
        and step.linked_to_line == active_formula_line_no
        and step.produced == target_symbol
        and step.kind in {LINE_KIND_SUBSTITUTION, LINE_KIND_RESULT}
    ):
        return True

    return _looks_like_target_work(step.normalized_text, target_symbol)


def _looks_like_target_work(line: str, target_symbol: str) -> bool:
    if line.count("=") != 1:
        return False
    if not _line_mentions_canonical_symbol(line, target_symbol):
        return False
    if not any(char.isdigit() for char in line):
        return False

    isolated_symbol = _extract_isolated_canonical_symbol(line)
    if isolated_symbol == target_symbol:
        lhs, rhs = (part.strip() for part in line.split("=", 1))
        other_side = rhs if _canonicalize_isolated_symbol(lhs) == target_symbol else lhs
        return any(token in other_side for token in ("+", "-", "*", "/", "(", ")", "^"))

    return True


def _line_mentions_canonical_symbol(line: str, target_symbol: str) -> bool:
    for token in _SYMBOL_TOKEN_RE.findall(line):
        if _canonicalize_isolated_symbol(token) == target_symbol:
            return True
    return False


def _canonicalize_isolated_symbol(text: str) -> str | None:
    if not _ISOLATED_SYMBOL_RE.fullmatch(text):
        return None

    text_lower = text.lower()
    for synonym_group in QUANTITY_SYNONYMS:
        for synonym in synonym_group.synonyms:
            if synonym.lower() == text_lower:
                return synonym_group.canonical
    return None
