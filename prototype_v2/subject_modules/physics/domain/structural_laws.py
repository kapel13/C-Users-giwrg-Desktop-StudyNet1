"""Structural segment-composition laws for scoped quantities."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantities import segment
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def _segment_composition_rules(
    quantity_name: str,
    family: str,
    start_phase: str,
    mid_phase: str,
    end_phase: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    left = segment(quantity_name, start_phase, mid_phase, body)
    right = segment(quantity_name, mid_phase, end_phase, body)
    whole = segment(quantity_name, start_phase, end_phase, body)

    return (
        # whole = left + right
        RuleVariant(
            id=f"{quantity_name}_comp_{start_phase}_{mid_phase}_{end_phase}",
            family=family,
            needs=(left, right),
            produces=whole,
            formula_text=(
                f"{whole.render()} = {left.render()} + {right.render()}"
            ),
            input_names=(f"{quantity_name}_left", f"{quantity_name}_right"),
            compute_fn=lambda **kwargs: kwargs[f"{quantity_name}_left"] + kwargs[f"{quantity_name}_right"],
        ),
        # right = whole - left
        RuleVariant(
            id=f"{quantity_name}_comp_solve_right_{start_phase}_{mid_phase}_{end_phase}",
            family=family,
            needs=(whole, left),
            produces=right,
            formula_text=(
                f"{right.render()} = {whole.render()} - {left.render()}"
            ),
            input_names=(f"{quantity_name}_whole", f"{quantity_name}_left"),
            compute_fn=lambda **kwargs: kwargs[f"{quantity_name}_whole"] - kwargs[f"{quantity_name}_left"],
        ),
        # left = whole - right
        RuleVariant(
            id=f"{quantity_name}_comp_solve_left_{start_phase}_{mid_phase}_{end_phase}",
            family=family,
            needs=(whole, right),
            produces=left,
            formula_text=(
                f"{left.render()} = {whole.render()} - {right.render()}"
            ),
            input_names=(f"{quantity_name}_whole", f"{quantity_name}_right"),
            compute_fn=lambda **kwargs: kwargs[f"{quantity_name}_whole"] - kwargs[f"{quantity_name}_right"],
        ),
    )


def structural_segment_composition_rules(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate additive segment-composition rules for all ordered phase triples."""

    if len(phases) < 3:
        return ()

    rules: list[RuleVariant] = []
    for start_index in range(len(phases) - 2):
        start_phase = phases[start_index]
        for mid_index in range(start_index + 1, len(phases) - 1):
            mid_phase = phases[mid_index]
            for end_index in range(mid_index + 1, len(phases)):
                end_phase = phases[end_index]
                rules.extend(_segment_composition_rules(
                    "dt",
                    "structural.segment_time_composition",
                    start_phase,
                    mid_phase,
                    end_phase,
                    body,
                ))
                rules.extend(_segment_composition_rules(
                    "dx",
                    "structural.segment_dx_composition",
                    start_phase,
                    mid_phase,
                    end_phase,
                    body,
                ))
                rules.extend(_segment_composition_rules(
                    "dy",
                    "structural.segment_dy_composition",
                    start_phase,
                    mid_phase,
                    end_phase,
                    body,
                ))
    return tuple(rules)
