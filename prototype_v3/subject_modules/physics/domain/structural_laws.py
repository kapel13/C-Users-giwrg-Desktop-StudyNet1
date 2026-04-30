"""Structural laws — within-body position/displacement composition.

Per ARCHITECTURE.md §"structural_laws.py".

Three rule families:
  - structural.x_composition  — state↔segment for x (3 variants per ordered phase pair)
  - structural.y_composition  — state↔segment for y (3 variants per ordered phase pair)
  - structural.segment_composition  — multi-segment additive composition for
        (dt, dx, dy, ds) over every spanning pair (j > i+1). The `ds` axis
        is gated per-span — emitted only when every intermediate segment
        in the span carries the `inclined_plane` tag.

Plus a generic helper:
  - constant_segment_quantity_linking_rules(qty_name, family_name, segments, body)
        — bidirectional cross-segment value-copy rules. Caller passes the
        family name so partitioning (flat vs inclined) lives in the caller.

Module organization principle: every rule expresses a structural identity
about coordinates — no physics, no regime gating. All emissions are
unconditional once the function is called. Tag-based gating belongs in
`skill_rules.py` (PR-12).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from prototype_v3.shared_kernel.domain import RuleVariant
from prototype_v3.subject_modules.physics.domain.policies import (
    ADDITIVE_SEGMENT_NAMES,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    segment,
    state,
)


# ----------------------------------------------------------------------
# Variable-arity sum builders (mirror of dynamics_laws helpers)
# ----------------------------------------------------------------------
def _make_unsigned_sum_fn(names: tuple[str, ...]) -> Callable[..., float]:
    """Build `compute_fn` for `produces = Σ kwargs[name]`."""

    def fn(**kwargs: float) -> float:
        return sum(kwargs[n] for n in names)

    return fn


def _make_unsigned_solve_fn(lhs_name: str, other_names: tuple[str, ...]) -> Callable[..., float]:
    """Build inverse: `target = lhs - Σ others`."""

    def fn(**kwargs: float) -> float:
        return kwargs[lhs_name] - sum(kwargs[n] for n in other_names)

    return fn


# ======================================================================
# State↔segment composition (per ordered phase pair, 3 variants per axis)
# ======================================================================
def _axis_composition_rules(
    axis: str, family: str, start: str, end: str, body: int
) -> tuple[RuleVariant, ...]:
    """Helper used by both x and y composition (same algebraic shape)."""
    coord_start = state(axis, start, body)
    coord_end = state(axis, end, body)
    delta = segment(f"d{axis}", start, end, body)
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{family}::d{axis}::{suffix}",
            family=family,
            needs=(coord_start, coord_end),
            input_names=(f"{axis}_start", f"{axis}_end"),
            produces=delta,
            formula_text=f"{delta.render()} = {coord_end.render()} - {coord_start.render()}",
            compute_fn=_make_axis_delta_fn(axis),
        ),
        RuleVariant(
            id=f"{family}::{axis}_end::{suffix}",
            family=family,
            needs=(coord_start, delta),
            input_names=(f"{axis}_start", f"d{axis}"),
            produces=coord_end,
            formula_text=f"{coord_end.render()} = {coord_start.render()} + {delta.render()}",
            compute_fn=_make_axis_end_fn(axis),
        ),
        RuleVariant(
            id=f"{family}::{axis}_start::{suffix}",
            family=family,
            needs=(coord_end, delta),
            input_names=(f"{axis}_end", f"d{axis}"),
            produces=coord_start,
            formula_text=f"{coord_start.render()} = {coord_end.render()} - {delta.render()}",
            compute_fn=_make_axis_start_fn(axis),
        ),
    )


def _make_axis_delta_fn(axis: str) -> Callable[..., float]:
    start_key = f"{axis}_start"
    end_key = f"{axis}_end"

    def fn(**kwargs: float) -> float:
        return kwargs[end_key] - kwargs[start_key]

    return fn


def _make_axis_end_fn(axis: str) -> Callable[..., float]:
    start_key = f"{axis}_start"
    delta_key = f"d{axis}"

    def fn(**kwargs: float) -> float:
        return kwargs[start_key] + kwargs[delta_key]

    return fn


def _make_axis_start_fn(axis: str) -> Callable[..., float]:
    end_key = f"{axis}_end"
    delta_key = f"d{axis}"

    def fn(**kwargs: float) -> float:
        return kwargs[end_key] - kwargs[delta_key]

    return fn


def structural_x_composition_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """3-variant x-axis state↔segment composition for one ordered phase pair."""
    return _axis_composition_rules("x", "structural.x_composition", start, end, body)


def structural_y_composition_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """3-variant y-axis state↔segment composition for one ordered phase pair."""
    return _axis_composition_rules("y", "structural.y_composition", start, end, body)


# ======================================================================
# Multi-segment additive composition (all-pairs spanning > 1 segment)
# ======================================================================
def _ds_span_is_inclined(
    phases: tuple[str, ...],
    segment_rule_families: Mapping[tuple[str, str], set[str]],
    i: int,
    j: int,
) -> bool:
    """Span (phases[i] … phases[j]) is fully inclined iff every sub-segment carries
    the `inclined_plane` tag.

    Per spec line 1697: `ds` exists only on inclined segments; spanning
    rule must avoid referencing an undefined `ds` on any flat sub-segment.
    """
    for k in range(i, j):
        families = segment_rule_families.get((phases[k], phases[k + 1]), set())
        if "inclined_plane" not in families:
            return False
    return True


def structural_segment_composition_rules(
    phase_ids: tuple[str, ...],
    body: int,
    segment_rule_families: Mapping[tuple[str, str], set[str]],
) -> tuple[RuleVariant, ...]:
    """Multi-segment additive composition over every spanning pair (j > i+1).

    For each axis ∈ ADDITIVE_SEGMENT_NAMES = ("dt", "dx", "dy", "ds"):
      For each ordered pair (phases[i], phases[j]) with j > i+1:
        Skip if axis == "ds" and span has any flat segment.
        Emit:
          forward:  d{axis}|p_i|p_j = Σ d{axis}|p_k|p_{k+1}  (span sub-segments)
          inverses: solve for each sub-segment d{axis}|p_t|p_{t+1}
                    (one inverse per sub-segment, total (j-i) inverses)

    Total per valid axis/pair: 1 + (j-i) rules.
    """
    rules: list[RuleVariant] = []
    fam = "structural.segment_composition"
    n = len(phase_ids)

    for axis in ADDITIVE_SEGMENT_NAMES:
        for i in range(n):
            for j in range(i + 2, n):
                if axis == "ds" and not _ds_span_is_inclined(phase_ids, segment_rule_families, i, j):
                    continue

                k_count = j - i
                sub_refs = tuple(segment(axis, phase_ids[k], phase_ids[k + 1], body) for k in range(i, j))
                whole_ref = segment(axis, phase_ids[i], phase_ids[j], body)
                term_names = tuple(f"term_{k}" for k in range(k_count))
                suffix = f"{axis}::{phase_ids[i]}::{phase_ids[j]}::b{body}"

                # Forward: whole = Σ sub
                rendered_forward = " + ".join(r.render() for r in sub_refs)
                rules.append(
                    RuleVariant(
                        id=f"{fam}::forward::{suffix}",
                        family=fam,
                        needs=sub_refs,
                        input_names=term_names,
                        produces=whole_ref,
                        formula_text=f"{whole_ref.render()} = {rendered_forward}",
                        compute_fn=_make_unsigned_sum_fn(term_names),
                    )
                )

                # Inverses: solve for each sub-segment t
                for t in range(k_count):
                    target_ref = sub_refs[t]
                    other_indices = [k for k in range(k_count) if k != t]
                    other_refs = tuple(sub_refs[k] for k in other_indices)
                    other_names = tuple(f"term_{k}" for k in other_indices)
                    rendered_others = " - " + " - ".join(r.render() for r in other_refs) if other_refs else ""
                    rules.append(
                        RuleVariant(
                            id=f"{fam}::solve_term_{t}::{suffix}",
                            family=fam,
                            needs=(whole_ref, *other_refs),
                            input_names=("whole", *other_names),
                            produces=target_ref,
                            formula_text=(
                                f"{target_ref.render()} = " f"{whole_ref.render()}{rendered_others}"
                            ),
                            compute_fn=_make_unsigned_solve_fn("whole", other_names),
                        )
                    )

    return tuple(rules)


# ======================================================================
# Cross-segment shared-quantity linking (generic helper)
# ======================================================================
def constant_segment_quantity_linking_rules(
    qty_name: str,
    family_name: str,
    segments: tuple[tuple[str, str], ...],
    body: int,
) -> tuple[RuleVariant, ...]:
    """Bidirectional value-copy linking for `qty_name` across `segments`.

    Per ARCHITECTURE.md §"Cross-segment shared-quantity linking" + line 3391:
    «Segments outside the list are never linked.» For every directed pair
    (i, j) with i ≠ j, emit `qty[seg_j] = qty[seg_i]`.
    """
    rules: list[RuleVariant] = []
    for i, (start_i, end_i) in enumerate(segments):
        src_ref = segment(qty_name, start_i, end_i, body)
        for j, (start_j, end_j) in enumerate(segments):
            if i == j:
                continue
            dst_ref = segment(qty_name, start_j, end_j, body)
            rules.append(
                RuleVariant(
                    id=(
                        f"{family_name}::{qty_name}_link::" f"{start_i}_{end_i}_to_{start_j}_{end_j}::b{body}"
                    ),
                    family=family_name,
                    needs=(src_ref,),
                    input_names=("source_val",),
                    produces=dst_ref,
                    formula_text=f"{dst_ref.render()} = {src_ref.render()}",
                    compute_fn=lambda *, source_val: source_val,
                )
            )
    return tuple(rules)


__all__ = [
    "constant_segment_quantity_linking_rules",
    "structural_segment_composition_rules",
    "structural_x_composition_rules",
    "structural_y_composition_rules",
]
