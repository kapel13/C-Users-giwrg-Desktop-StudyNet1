"""State/segment linking laws for scoped coordinates."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantities import segment, state
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def _coordinate_segment_link_variants(
    axis_name: str,
    family: str,
    start_phase: str,
    end_phase: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    start_coord = state(axis_name, start_phase, body)
    end_coord = state(axis_name, end_phase, body)
    delta = segment(f"d{axis_name}", start_phase, end_phase, body)

    return (
        RuleVariant(
            id=f"{axis_name}_link_solve_d_{start_phase}_{end_phase}",
            family=family,
            needs=(start_coord, end_coord),
            input_names=(f"{axis_name}_start", f"{axis_name}_end"),
            produces=delta,
            formula_text=f"{delta.render()} = {end_coord.render()} - {start_coord.render()}",
            compute_fn=lambda **kwargs: kwargs[f"{axis_name}_end"] - kwargs[f"{axis_name}_start"],
        ),
        RuleVariant(
            id=f"{axis_name}_link_solve_end_{start_phase}_{end_phase}",
            family=family,
            needs=(start_coord, delta),
            input_names=(f"{axis_name}_start", f"d{axis_name}"),
            produces=end_coord,
            formula_text=f"{end_coord.render()} = {start_coord.render()} + {delta.render()}",
            compute_fn=lambda **kwargs: kwargs[f"{axis_name}_start"] + kwargs[f"d{axis_name}"],
        ),
        RuleVariant(
            id=f"{axis_name}_link_solve_start_{start_phase}_{end_phase}",
            family=family,
            needs=(end_coord, delta),
            input_names=(f"{axis_name}_end", f"d{axis_name}"),
            produces=start_coord,
            formula_text=f"{start_coord.render()} = {end_coord.render()} - {delta.render()}",
            compute_fn=lambda **kwargs: kwargs[f"{axis_name}_end"] - kwargs[f"d{axis_name}"],
        ),
    )


def state_segment_linking_rules(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate x/y state-to-segment linking laws for all ordered phase pairs."""

    rules: list[RuleVariant] = []
    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start_phase = phases[start_index]
            end_phase = phases[end_index]
            rules.extend(
                _coordinate_segment_link_variants(
                    "x",
                    "structural.state_segment_link_x",
                    start_phase,
                    end_phase,
                    body,
                )
            )
            rules.extend(
                _coordinate_segment_link_variants(
                    "y",
                    "structural.state_segment_link_y",
                    start_phase,
                    end_phase,
                    body,
                )
            )
    return tuple(rules)
