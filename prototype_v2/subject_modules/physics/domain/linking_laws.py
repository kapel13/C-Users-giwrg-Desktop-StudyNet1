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


def constant_segment_quantity_linking_rules(
    quantity_name: str,
    family: str,
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Generate bidirectional copy rules for a segment quantity across consecutive segments.

    For phases ("p0", "p1", "p2") and quantity_name="ax", generates:
      ax_p0_p1 → ax_p1_p2  (forward)
      ax_p1_p2 → ax_p0_p1  (backward)
    """

    rules: list[RuleVariant] = []
    for i in range(len(phases) - 2):
        left_start = phases[i]
        left_end = phases[i + 1]
        right_start = phases[i + 1]
        right_end = phases[i + 2]

        left_ref = segment(quantity_name, left_start, left_end, body)
        right_ref = segment(quantity_name, right_start, right_end, body)

        rules.append(
            RuleVariant(
                id=f"{quantity_name}_link_fwd_{left_start}_{left_end}_to_{right_start}_{right_end}",
                family=family,
                needs=(left_ref,),
                input_names=("source_val",),
                produces=right_ref,
                formula_text=f"{right_ref.render()} = {left_ref.render()}",
                compute_fn=lambda *, source_val: source_val,
            )
        )
        rules.append(
            RuleVariant(
                id=f"{quantity_name}_link_bwd_{right_start}_{right_end}_to_{left_start}_{left_end}",
                family=family,
                needs=(right_ref,),
                input_names=("source_val",),
                produces=left_ref,
                formula_text=f"{left_ref.render()} = {right_ref.render()}",
                compute_fn=lambda *, source_val: source_val,
            )
        )

    return tuple(rules)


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
