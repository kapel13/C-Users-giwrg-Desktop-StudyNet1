"""Generate encounter linking rules from relation specs."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.quantities import segment, state
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.relation_spec import RelationSpec
from prototype_v2.subject_modules.physics.domain.rule_models import RuleVariant


def _bidirectional_copy(
    prefix: str,
    ref_a: QuantityRef,
    ref_b: QuantityRef,
    family: str,
) -> tuple[RuleVariant, RuleVariant]:
    """Generate a pair of identity-copy rules between two refs."""

    return (
        RuleVariant(
            id=f"{prefix}_b{ref_a.body}_to_b{ref_b.body}",
            family=family,
            needs=(ref_a,),
            input_names=("source_val",),
            produces=ref_b,
            formula_text=f"{ref_b.render()} = {ref_a.render()}",
            compute_fn=lambda *, source_val: source_val,
        ),
        RuleVariant(
            id=f"{prefix}_b{ref_b.body}_to_b{ref_a.body}",
            family=family,
            needs=(ref_b,),
            input_names=("source_val",),
            produces=ref_a,
            formula_text=f"{ref_a.render()} = {ref_b.render()}",
            compute_fn=lambda *, source_val: source_val,
        ),
    )


def encounter_linking_rules(
    relations: tuple[RelationSpec, ...],
) -> tuple[RuleVariant, ...]:
    """Generate bidirectional copy rules from relation specs.

    Each supported relation produces two RuleVariant objects (one per
    direction).  These are structurally identical to the existing
    constant_segment_quantity_linking_rules in linking_laws.py.
    """

    rules: list[RuleVariant] = []
    for rel in relations:
        if rel.kind == "same_x":
            ref_a = state("x", rel.phase, rel.body_a)
            ref_b = state("x", rel.phase, rel.body_b)
            rules.extend(_bidirectional_copy(
                f"encounter_same_x_{rel.phase}", ref_a, ref_b, "encounter.same_x",
            ))
        elif rel.kind == "same_y":
            ref_a = state("y", rel.phase, rel.body_a)
            ref_b = state("y", rel.phase, rel.body_b)
            rules.extend(_bidirectional_copy(
                f"encounter_same_y_{rel.phase}", ref_a, ref_b, "encounter.same_y",
            ))
        elif rel.kind == "same_dt":
            ref_a = segment("dt", rel.phase, rel.end_phase, rel.body_a)
            ref_b = segment("dt", rel.phase, rel.end_phase, rel.body_b)
            rules.extend(_bidirectional_copy(
                f"encounter_same_dt_{rel.phase}_{rel.end_phase}",
                ref_a,
                ref_b,
                "encounter.same_dt",
            ))
    return tuple(rules)
