"""Cross-body force-level rules — Newton 3rd law + composite system Newton.

Per ARCHITECTURE.md §"interaction_rules.py" + §CD-1 (deadlock analysis).

Two generators:
  newton_third_law_linking_rules — F_a_axis = -F_b_axis per pair, per axis
                                   (single-body needs; input_names=('f',))
  composite_system_newton_rules  — Σ F_ext = (Σ m) · a per connected
                                   component (multi-body; input_names=())

Composite is the BFS deadlock-breaker: when bodies interact, per-body
Newton equations form a coupled system that forward-propagation cannot
resolve. The composite emits a single rule that derives the common
acceleration from external forces and total mass.

Composite gating: connected components require BOTH a NewtonThirdLawPair
AND a same_ax/same_as RelationSpec on the same segment. Mixed-frame
components (one body flat, one inclined) are skipped silently.

Force-index extraction is parametric per Q1 research: the optional
`segment_force_indices` arg lets callers (PR-12 `all_physics_rules`)
inject pre-computed indices to avoid duplicating regex parsing. When
None, an internal regex fallback enumerates from `exercise.known` and
goal quantities.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from prototype_v3.shared_kernel.domain import (
    DIVISION_ZERO_GUARD,
    ConfigurationError,
    QuantityRef,
    RuleSkipped,
    RuleVariant,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    NewtonThirdLawPair,
    ParsedExercise,
    RelationSpec,
    SegmentRegime,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    body_constant,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    segment as segment_qty,
)

# ----------------------------------------------------------------------
# Force-index regex (matches force_decomposition output names)
# ----------------------------------------------------------------------
_FORCE_IDX = re.compile(r"^f[xysn](\d+)\||^F(\d+)\||^th_F(\d+)\|")


def _all_quantity_keys(exercise: ParsedExercise) -> list[str]:
    """Union of every render-string surface in the exercise."""
    keys = list(exercise.known.keys())
    for goal in exercise.goals:
        keys.append(goal.quantity)
        keys.extend(goal.extra_known.keys())
    return keys


def _segment_force_indices_internal(
    exercise: ParsedExercise, body: int, start: str, end: str
) -> frozenset[int]:
    """Local fallback for force-index extraction (regex over render-string keys).

    PR-12 `skill_rules.py` will host the canonical version per RQ-9; this
    private helper exists so PR-11 tests can run standalone before PR-12.
    Callers may also pass `segment_force_indices` directly to bypass this.
    """
    seg_suffix = f"|{start}|{end}|b{body}"
    indices: set[int] = set()
    for key in _all_quantity_keys(exercise):
        if not key.endswith(seg_suffix):
            continue
        m = _FORCE_IDX.match(key)
        if m:
            indices.add(int(m.group(1) or m.group(2) or m.group(3)))
    return frozenset(indices)


# ----------------------------------------------------------------------
# Frame / axis utilities
# ----------------------------------------------------------------------
def _segment_regime_for(timeline_segments: list[SegmentRegime], start: str, end: str) -> SegmentRegime | None:
    """Find the SegmentRegime matching (start, end) in a body's timeline."""
    for seg in timeline_segments:
        if seg.from_phase == start and seg.to_phase == end:
            return seg
    return None


def _axes_for_body_segment(
    exercise: ParsedExercise, body: int, start: str, end: str
) -> tuple[str, str] | None:
    """Return ('x', 'y') for flat or ('s', 'n') for inclined; None if neither."""
    timeline = next((t for t in exercise.body_timelines if t.body == body), None)
    if timeline is None:
        return None
    seg_regime = _segment_regime_for(timeline.segment_regimes, start, end)
    if seg_regime is None:
        return None
    if "inclined_plane" in seg_regime.tags:
        return ("s", "n")
    return ("x", "y")


def _shared_axes_of_component(
    component: frozenset[int], segment: tuple[str, str], exercise: ParsedExercise
) -> tuple[str, str] | None:
    """Return the common axis frame for all bodies in component, or None if mixed."""
    start, end = segment
    axes_seen: set[tuple[str, str] | None] = set()
    for body in component:
        axes = _axes_for_body_segment(exercise, body, start, end)
        axes_seen.add(axes)
    if len(axes_seen) != 1:
        return None
    only_axes = axes_seen.pop()
    return only_axes


# ----------------------------------------------------------------------
# Newton 3rd law linking — per pair, per shared axis
# ----------------------------------------------------------------------
def _negate(*, f: float) -> float:
    """Sign flip for N3 force linking."""
    return -f


def newton_third_law_linking_rules(
    pairs: tuple[NewtonThirdLawPair, ...],
    exercise: ParsedExercise,
) -> tuple[RuleVariant, ...]:
    """Emit `F_a_axis = -F_b_axis` per pair, per shared axis (forward + reverse).

    Family: `cross_body.newton_third_law`. Always active — no tag gate.
    Cross-frame pair (one body flat, other inclined) raises ConfigurationError.
    """
    rules: list[RuleVariant] = []
    fam = "cross_body.newton_third_law"

    for pair in pairs:
        start, end = pair.segment
        axes_a = _axes_for_body_segment(exercise, pair.body_a, start, end)
        axes_b = _axes_for_body_segment(exercise, pair.body_b, start, end)
        if axes_a != axes_b:
            raise ConfigurationError(
                f"cross-frame N3 pair not supported in v3.0: "
                f"body {pair.body_a} uses {axes_a}, body {pair.body_b} uses {axes_b}"
            )
        if axes_a is None:
            raise ConfigurationError(
                f"cannot resolve axes for N3 pair on segment {pair.segment}; check body timelines"
            )

        for axis in axes_a:
            fa_ref = segment_qty(f"f{axis}{pair.force_index_a}", start, end, pair.body_a)
            fb_ref = segment_qty(f"f{axis}{pair.force_index_b}", start, end, pair.body_b)

            # Forward: needs fb, produces fa
            rules.append(
                RuleVariant(
                    id=f"{fam}::{fa_ref.render()}_from_{fb_ref.render()}",
                    family=fam,
                    needs=(fb_ref,),
                    input_names=("f",),
                    produces=fa_ref,
                    formula_text=f"{fa_ref.render()} = -{fb_ref.render()}",
                    compute_fn=_negate,
                )
            )
            # Reverse: needs fa, produces fb
            rules.append(
                RuleVariant(
                    id=f"{fam}::{fb_ref.render()}_from_{fa_ref.render()}",
                    family=fam,
                    needs=(fa_ref,),
                    input_names=("f",),
                    produces=fb_ref,
                    formula_text=f"{fb_ref.render()} = -{fa_ref.render()}",
                    compute_fn=_negate,
                )
            )

    return tuple(rules)


# ----------------------------------------------------------------------
# Composite system Newton — connected-component scan
# ----------------------------------------------------------------------
def _has_shared_accel_relation(
    relations: list[RelationSpec],
    body_a: int,
    body_b: int,
    segment: tuple[str, str],
) -> bool:
    """True iff a same_ax/same_as relation links body_a and body_b on segment."""
    start, end = segment
    for rel in relations:
        if rel.kind not in ("same_ax", "same_as"):
            continue
        bodies = {rel.body_a, rel.body_b}
        if bodies != {body_a, body_b}:
            continue
        # Match end_phase against the segment end (start of segment may
        # not appear in the relation, but end_phase_a/end_phase_b should).
        if rel.end_phase_a == end and rel.end_phase_b == end:
            return True
        if rel.phase_a == start and rel.phase_b == start:
            return True
    return False


def _connected_components(edges: set[frozenset[int]]) -> list[frozenset[int]]:
    """DFS over undirected edge set → list of connected component frozensets."""
    adjacency: dict[int, set[int]] = {}
    for edge in edges:
        a, b = sorted(edge)
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)

    visited: set[int] = set()
    components: list[frozenset[int]] = []
    for node in sorted(adjacency.keys()):
        if node in visited:
            continue
        # DFS
        stack = [node]
        component: set[int] = set()
        while stack:
            curr = stack.pop()
            if curr in visited:
                continue
            visited.add(curr)
            component.add(curr)
            stack.extend(adjacency.get(curr, set()) - visited)
        components.append(frozenset(component))
    return components


def _internal_force_quantities(
    component: frozenset[int],
    segment: tuple[str, str],
    exercise: ParsedExercise,
    axis: str,
) -> set[QuantityRef]:
    """Refs of force components on `axis` that appear in N3 pairs where BOTH bodies are in component."""
    start, end = segment
    internal: set[QuantityRef] = set()
    for n3 in exercise.newton_third_law_pairs:
        if n3.segment != segment:
            continue
        if n3.body_a in component and n3.body_b in component:
            internal.add(segment_qty(f"f{axis}{n3.force_index_a}", start, end, n3.body_a))
            internal.add(segment_qty(f"f{axis}{n3.force_index_b}", start, end, n3.body_b))
    return internal


def _external_force_quantities(
    component: frozenset[int],
    segment: tuple[str, str],
    exercise: ParsedExercise,
    axis: str,
    segment_force_indices: dict[tuple[int, tuple[str, str]], frozenset[int]] | None,
) -> list[QuantityRef]:
    """All force components on `axis` for bodies in component, minus internal ones.

    Sorted by (body, force_index) for determinism.
    """
    start, end = segment
    internal = _internal_force_quantities(component, segment, exercise, axis)
    all_refs: list[QuantityRef] = []
    for body in sorted(component):
        if segment_force_indices is not None:
            indices = segment_force_indices.get((body, segment), frozenset())
        else:
            indices = _segment_force_indices_internal(exercise, body, start, end)
        for i in sorted(indices):
            ref = segment_qty(f"f{axis}{i}", start, end, body)
            if ref not in internal:
                all_refs.append(ref)
    return all_refs


def _make_composite_forward(f_ext_keys: tuple[str, ...], m_keys: tuple[str, ...]) -> Callable[..., float]:
    """`a = (Σ f_ext) / (Σ m)`. Closure-capture via factory (Q3 R2)."""

    def fn(**kw: float) -> float:
        total_f = sum(kw[k] for k in f_ext_keys)
        total_m = sum(kw[k] for k in m_keys)
        if abs(total_m) < DIVISION_ZERO_GUARD:
            raise RuleSkipped("composite Newton: total mass ≈ 0")
        return total_f / total_m

    return fn


def _make_composite_inverse_force(
    m_keys: tuple[str, ...], other_f_keys: tuple[str, ...], a_key: str
) -> Callable[..., float]:
    """`f_target = (Σ m) · a - Σ other_f`."""

    def fn(**kw: float) -> float:
        total_m = sum(kw[k] for k in m_keys)
        return total_m * kw[a_key] - sum(kw[k] for k in other_f_keys)

    return fn


def _make_composite_inverse_mass(
    f_ext_keys: tuple[str, ...], other_m_keys: tuple[str, ...], a_key: str
) -> Callable[..., float]:
    """`m_target = (Σ f_ext) / a - Σ other_m`."""

    def fn(**kw: float) -> float:
        total_f = sum(kw[k] for k in f_ext_keys)
        if abs(kw[a_key]) < DIVISION_ZERO_GUARD:
            raise RuleSkipped("composite Newton: a ≈ 0; cannot solve for mass")
        return total_f / kw[a_key] - sum(kw[k] for k in other_m_keys)

    return fn


def composite_system_newton_rules(
    exercise: ParsedExercise,
    segment_force_indices: dict[tuple[int, tuple[str, str]], frozenset[int]] | None = None,
) -> tuple[RuleVariant, ...]:
    """Σ F_ext = (Σ m) · a per connected component, per shared axis.

    Connected component = bodies sharing BOTH an N3 pair AND a same_ax/same_as
    relation on the same segment. Mixed-frame components are skipped.

    `segment_force_indices` is an optional pre-computed dict
    `{(body, (start, end)): frozenset[force_index]}` injected by PR-12's
    `all_physics_rules`. When None, internal regex parsing is used.
    """
    rules: list[RuleVariant] = []
    fam = "cross_body.composite_system_newton"

    composite_segments = frozenset(p.segment for p in exercise.newton_third_law_pairs)

    for segment in sorted(composite_segments):
        # Build edges (body_a, body_b) where N3 pair AND same_ax/same_as both exist
        edges: set[frozenset[int]] = set()
        for n3 in exercise.newton_third_law_pairs:
            if n3.segment != segment:
                continue
            if _has_shared_accel_relation(exercise.relations, n3.body_a, n3.body_b, segment):
                edges.add(frozenset({n3.body_a, n3.body_b}))

        components = _connected_components(edges)

        for component in components:
            if (
                len(component) < 2
            ):  # pragma: no cover  # defensive — _connected_components only emits ≥2-node components from valid edges
                continue

            axes = _shared_axes_of_component(component, segment, exercise)
            if axes is None:  # mixed frame — skip silently
                continue

            rep_body = min(component)
            sorted_component = tuple(sorted(component))
            comp_tag = "_".join(str(b) for b in sorted_component)
            start, end = segment
            suffix = f"comp_{comp_tag}::{start}::{end}"

            for axis in axes:
                a_ref = segment_qty(f"a{axis}", start, end, rep_body)
                a_key = a_ref.render()
                m_refs = [body_constant("m", b) for b in sorted_component]
                m_keys = tuple(m.render() for m in m_refs)
                f_ext_refs = _external_force_quantities(
                    component, segment, exercise, axis, segment_force_indices
                )
                f_ext_keys = tuple(f.render() for f in f_ext_refs)

                # Forward: a = (Σ F_ext) / (Σ m)
                rendered_f_sum = " + ".join(f.render() for f in f_ext_refs) if f_ext_refs else "0"
                rendered_m_sum = " + ".join(m.render() for m in m_refs)
                rules.append(
                    RuleVariant(
                        id=f"{fam}::a{axis}_forward::{suffix}",
                        family=fam,
                        needs=(*f_ext_refs, *m_refs),
                        input_names=(),
                        produces=a_ref,
                        formula_text=f"{a_ref.render()} = ({rendered_f_sum}) / ({rendered_m_sum})",
                        compute_fn=_make_composite_forward(f_ext_keys, m_keys),
                    )
                )

                # Inverse per external force: solve for one F_ext
                for i, fi_ref in enumerate(f_ext_refs):
                    other_f_keys = tuple(f.render() for j, f in enumerate(f_ext_refs) if j != i)
                    rules.append(
                        RuleVariant(
                            id=f"{fam}::solve_{fi_ref.render()}::{suffix}",
                            family=fam,
                            needs=(a_ref, *m_refs, *(f for j, f in enumerate(f_ext_refs) if j != i)),
                            input_names=(),
                            produces=fi_ref,
                            formula_text=(
                                f"{fi_ref.render()} = ({rendered_m_sum})·{a_ref.render()} "
                                f"- (sum of other external forces)"
                            ),
                            compute_fn=_make_composite_inverse_force(m_keys, other_f_keys, a_key),
                        )
                    )

                # Inverse per mass: solve for one m
                for i, mi_ref in enumerate(m_refs):
                    other_m_keys = tuple(m.render() for j, m in enumerate(m_refs) if j != i)
                    rules.append(
                        RuleVariant(
                            id=f"{fam}::solve_{mi_ref.render()}_a{axis}::{suffix}",
                            family=fam,
                            needs=(a_ref, *f_ext_refs, *(m for j, m in enumerate(m_refs) if j != i)),
                            input_names=(),
                            produces=mi_ref,
                            formula_text=(
                                f"{mi_ref.render()} = ({rendered_f_sum})/{a_ref.render()} "
                                f"- (sum of other masses)"
                            ),
                            compute_fn=_make_composite_inverse_mass(f_ext_keys, other_m_keys, a_key),
                        )
                    )

    return tuple(rules)


__all__ = [
    "composite_system_newton_rules",
    "newton_third_law_linking_rules",
]
