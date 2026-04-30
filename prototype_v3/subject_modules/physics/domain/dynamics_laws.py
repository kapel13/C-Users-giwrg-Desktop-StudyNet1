"""Dynamics laws — flat-frame forces, RQ-4 v3 treatment.

Per ARCHITECTURE.md §"dynamics_laws.py" + §RQ-4.

Carried over from v2 unchanged (signature-stable):
  - newton_axis_laws, weight_magnitude_laws, weight_y_laws, friction_scalar_laws

NEW v3 generators:
  - force_decomposition_rules(i, start, end, body)              — 6 variants
  - collinear_force_sum_rules(force_indices, start, end, body, *, has_friction)
                                                                — variable arity
  - flat_fy_force_sum_rules(force_indices, start, end, body)    — variable arity
  - flat_fy_equilibrium_rules(start, end, body)                 — zero-arg
  - flat_newton_y_rules(start, end, body)                       — 3 variants
  - flat_fx_friction_moving_right_rules(start, end, body)       — 2 variants
  - flat_fx_friction_moving_left_rules(start, end, body)        — 2 variants

REMOVED from v2 port:
  - horizontal_rough_surface_constraints (whole function)
  - rough_surface.constraint_normal_horizontal family (n=w shortcut)
  - rough_surface.constraint_horizontal_net_force family (fnx=fx-f shortcut)

All gating (regime tags, motion-direction tags) lives in `skill_rules.py`
(PR-12). This module emits rules unconditionally from its parameters.
Trig contract (IBD-3): every angle goes through `_trig.py`.
"""

from __future__ import annotations

from collections.abc import Callable

from prototype_v3.shared_kernel.domain import RuleVariant
from prototype_v3.subject_modules.physics.domain._trig import (
    acos_deg,
    asin_deg,
    cos_deg,
    sin_deg,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    body_constant,
    flat_fx_friction,
    force_angle,
    force_magnitude,
    force_x,
    force_y,
    gravity,
    net_force_x,
    net_force_y,
    normal_force,
    segment,
)

# ----------------------------------------------------------------------
# Numeric utilities (private, module-local per v2 pattern)
# ----------------------------------------------------------------------
_ZERO_GUARD = 1e-12


def _safe_div(numerator: float, denominator: float) -> float:
    if abs(denominator) < _ZERO_GUARD:
        raise ValueError("division by zero")
    return numerator / denominator


# ----------------------------------------------------------------------
# Variable-arity sum builders (closures over name lists; default-arg
# capture avoids the late-binding lambda gotcha)
# ----------------------------------------------------------------------
def _make_unsigned_sum_fn(names: tuple[str, ...]) -> Callable[..., float]:
    """Build `compute_fn` for `produces = Σ kwargs[name]` (all coefficients +1)."""

    def fn(**kwargs: float) -> float:
        return sum(kwargs[n] for n in names)

    return fn


def _make_unsigned_solve_fn(lhs_name: str, other_names: tuple[str, ...]) -> Callable[..., float]:
    """Build inverse of an all-+1-coefficient sum: `target = lhs - Σ others`."""

    def fn(**kwargs: float) -> float:
        return kwargs[lhs_name] - sum(kwargs[n] for n in other_names)

    return fn


def _make_signed_sum_fn(
    signed_names: tuple[tuple[str, int], ...],
) -> Callable[..., float]:
    """Build `compute_fn` for `produces = Σ sign · kwargs[name]`."""

    def fn(**kwargs: float) -> float:
        return sum(sign * kwargs[n] for n, sign in signed_names)

    return fn


def _make_signed_solve_fn(
    lhs_name: str,
    target_sign: int,
    others_signed: tuple[tuple[str, int], ...],
) -> Callable[..., float]:
    """Build inverse of a signed sum equation `lhs = target_sign·target + Σ s·other`.

    Solve: `target = (lhs - Σ s·other) / target_sign`. Coefficients are ±1
    in this codebase, so the division is integer-exact.
    """

    def fn(**kwargs: float) -> float:
        return (kwargs[lhs_name] - sum(s * kwargs[n] for n, s in others_signed)) / target_sign

    return fn


# ======================================================================
# Carried-over v2 generators
# ======================================================================
def newton_axis_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Newton's 2nd law along x and y for every ordered phase pair.

    Family: `dynamics.newton_x` (fnx = m·ax, ax = fnx/m) and
    `dynamics.newton_y` (fny = m·ay, ay = fny/m).
    """
    mass = body_constant("m", body)
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start = phases[start_index]
            end = phases[end_index]

            ax = segment("ax", start, end, body)
            ay = segment("ay", start, end, body)
            fnx = net_force_x(start, end, body)
            fny = net_force_y(start, end, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"dynamics.newton_x::fnx::{start}::{end}::b{body}",
                        family="dynamics.newton_x",
                        needs=(mass, ax),
                        input_names=("m", "ax"),
                        produces=fnx,
                        formula_text=f"{fnx.render()} = {mass.render()}·{ax.render()}",
                        compute_fn=lambda *, m, ax: m * ax,
                    ),
                    RuleVariant(
                        id=f"dynamics.newton_x::ax::{start}::{end}::b{body}",
                        family="dynamics.newton_x",
                        needs=(fnx, mass),
                        input_names=("fnx", "m"),
                        produces=ax,
                        formula_text=f"{ax.render()} = {fnx.render()}/{mass.render()}",
                        compute_fn=lambda *, fnx, m: _safe_div(fnx, m),
                    ),
                    RuleVariant(
                        id=f"dynamics.newton_y::fny::{start}::{end}::b{body}",
                        family="dynamics.newton_y",
                        needs=(mass, ay),
                        input_names=("m", "ay"),
                        produces=fny,
                        formula_text=f"{fny.render()} = {mass.render()}·{ay.render()}",
                        compute_fn=lambda *, m, ay: m * ay,
                    ),
                    RuleVariant(
                        id=f"dynamics.newton_y::ay::{start}::{end}::b{body}",
                        family="dynamics.newton_y",
                        needs=(fny, mass),
                        input_names=("fny", "m"),
                        produces=ay,
                        formula_text=f"{ay.render()} = {fny.render()}/{mass.render()}",
                        compute_fn=lambda *, fny, m: _safe_div(fny, m),
                    ),
                )
            )

    return tuple(rules)


def weight_y_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Weight's signed y-component over each ordered phase pair (`wy = -m·g`)."""
    mass = body_constant("m", body)
    grav = gravity()
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start = phases[start_index]
            end = phases[end_index]
            wy = segment("wy", start, end, body)

            rules.append(
                RuleVariant(
                    id=f"dynamics.weight_y::wy::{start}::{end}::b{body}",
                    family="dynamics.weight_y",
                    needs=(mass, grav),
                    input_names=("m", "g"),
                    produces=wy,
                    formula_text=f"{wy.render()} = -{mass.render()}·{grav.render()}",
                    compute_fn=lambda *, m, g: -m * g,
                )
            )

    return tuple(rules)


def weight_magnitude_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Weight magnitude (`w = m·g`) over each ordered phase pair, with both inverses."""
    mass = body_constant("m", body)
    grav = gravity()
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start = phases[start_index]
            end = phases[end_index]
            w = segment("w", start, end, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"dynamics.weight_magnitude::w::{start}::{end}::b{body}",
                        family="dynamics.weight_magnitude",
                        needs=(mass, grav),
                        input_names=("m", "g"),
                        produces=w,
                        formula_text=f"{w.render()} = {mass.render()}·{grav.render()}",
                        compute_fn=lambda *, m, g: m * g,
                    ),
                    RuleVariant(
                        id=f"dynamics.weight_magnitude::m::{start}::{end}::b{body}",
                        family="dynamics.weight_magnitude",
                        needs=(w, grav),
                        input_names=("w", "g"),
                        produces=mass,
                        formula_text=f"{mass.render()} = {w.render()}/{grav.render()}",
                        compute_fn=lambda *, w, g: _safe_div(w, g),
                    ),
                    RuleVariant(
                        id=f"dynamics.weight_magnitude::g::{start}::{end}::b{body}",
                        family="dynamics.weight_magnitude",
                        needs=(w, mass),
                        input_names=("w", "m"),
                        produces=grav,
                        formula_text=f"{grav.render()} = {w.render()}/{mass.render()}",
                        compute_fn=lambda *, w, m: _safe_div(w, m),
                    ),
                )
            )

    return tuple(rules)


def friction_scalar_laws(
    phases: tuple[str, ...],
    body: int = 1,
) -> tuple[RuleVariant, ...]:
    """Coulomb friction-magnitude relation (`f = μ·n`) with both inverses."""
    mu = body_constant("mu", body)
    rules: list[RuleVariant] = []

    for start_index in range(len(phases) - 1):
        for end_index in range(start_index + 1, len(phases)):
            start = phases[start_index]
            end = phases[end_index]
            n = normal_force(start, end, body)
            f = segment("f", start, end, body)

            rules.extend(
                (
                    RuleVariant(
                        id=f"dynamics.friction::f::{start}::{end}::b{body}",
                        family="dynamics.friction",
                        needs=(mu, n),
                        input_names=("mu", "n"),
                        produces=f,
                        formula_text=f"{f.render()} = {mu.render()}·{n.render()}",
                        compute_fn=lambda *, mu, n: mu * n,
                    ),
                    RuleVariant(
                        id=f"dynamics.friction::mu::{start}::{end}::b{body}",
                        family="dynamics.friction",
                        needs=(f, n),
                        input_names=("f", "n"),
                        produces=mu,
                        formula_text=f"{mu.render()} = {f.render()}/{n.render()}",
                        compute_fn=lambda *, f, n: _safe_div(f, n),
                    ),
                    RuleVariant(
                        id=f"dynamics.friction::n::{start}::{end}::b{body}",
                        family="dynamics.friction",
                        needs=(f, mu),
                        input_names=("f", "mu"),
                        produces=n,
                        formula_text=f"{n.render()} = {f.render()}/{mu.render()}",
                        compute_fn=lambda *, f, mu: _safe_div(f, mu),
                    ),
                )
            )

    return tuple(rules)


# ======================================================================
# NEW v3 — force_decomposition_rules (6 variants per indexed force)
# ======================================================================
def force_decomposition_rules(
    i: int,
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Decompose force `i` between (F, th_F) and (fx, fy) — full 6-variant set.

    Mirrors `projectile_launch_decomposition_rules` per ARCHITECTURE.md
    §"force_decomposition_rules" — sign issue does not arise because F is
    a magnitude (≥0) and th_F carries the direction.
    """
    F_ref = force_magnitude(i, start, end, body)
    th_ref = force_angle(i, start, end, body)
    fx_ref = force_x(i, start, end, body)
    fy_ref = force_y(i, start, end, body)
    fam = "dynamics.force_decomposition"
    suffix = f"F{i}::{start}::{end}::b{body}"

    def _F_from_fx_th(*, fx: float, th_F: float) -> float:
        c = cos_deg(th_F)
        if abs(c) < _ZERO_GUARD:
            raise ValueError(f"cos(th_F)≈0 at th_F={th_F}; cannot recover F from fx alone")
        return fx / c

    def _F_from_fy_th(*, fy: float, th_F: float) -> float:
        s = sin_deg(th_F)
        if abs(s) < _ZERO_GUARD:
            raise ValueError(f"sin(th_F)≈0 at th_F={th_F}; cannot recover F from fy alone")
        return fy / s

    def _th_from_fx_F(*, fx: float, F: float) -> float:
        if abs(F) < _ZERO_GUARD:
            raise ValueError("F≈0; angle undefined")
        ratio = fx / F
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"acos domain error: fx/F = {ratio}")
        return acos_deg(ratio)

    def _th_from_fy_F(*, fy: float, F: float) -> float:
        if abs(F) < _ZERO_GUARD:
            raise ValueError("F≈0; angle undefined")
        ratio = fy / F
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"asin domain error: fy/F = {ratio}")
        return asin_deg(ratio)

    return (
        RuleVariant(
            id=f"{fam}::fx_from_F_th::{suffix}",
            family=fam,
            needs=(F_ref, th_ref),
            input_names=("F", "th_F"),
            produces=fx_ref,
            formula_text=f"{fx_ref.render()} = {F_ref.render()}·cos({th_ref.render()})",
            compute_fn=lambda *, F, th_F: F * cos_deg(th_F),
        ),
        RuleVariant(
            id=f"{fam}::fy_from_F_th::{suffix}",
            family=fam,
            needs=(F_ref, th_ref),
            input_names=("F", "th_F"),
            produces=fy_ref,
            formula_text=f"{fy_ref.render()} = {F_ref.render()}·sin({th_ref.render()})",
            compute_fn=lambda *, F, th_F: F * sin_deg(th_F),
        ),
        RuleVariant(
            id=f"{fam}::F_from_fx_th::{suffix}",
            family=fam,
            needs=(fx_ref, th_ref),
            input_names=("fx", "th_F"),
            produces=F_ref,
            formula_text=f"{F_ref.render()} = {fx_ref.render()}/cos({th_ref.render()})",
            compute_fn=_F_from_fx_th,
        ),
        RuleVariant(
            id=f"{fam}::F_from_fy_th::{suffix}",
            family=fam,
            needs=(fy_ref, th_ref),
            input_names=("fy", "th_F"),
            produces=F_ref,
            formula_text=f"{F_ref.render()} = {fy_ref.render()}/sin({th_ref.render()})",
            compute_fn=_F_from_fy_th,
        ),
        RuleVariant(
            id=f"{fam}::th_from_fx_F::{suffix}",
            family=fam,
            needs=(fx_ref, F_ref),
            input_names=("fx", "F"),
            produces=th_ref,
            formula_text=f"{th_ref.render()} = acos({fx_ref.render()}/{F_ref.render()})",
            compute_fn=_th_from_fx_F,
        ),
        RuleVariant(
            id=f"{fam}::th_from_fy_F::{suffix}",
            family=fam,
            needs=(fy_ref, F_ref),
            input_names=("fy", "F"),
            produces=th_ref,
            formula_text=f"{th_ref.render()} = asin({fy_ref.render()}/{F_ref.render()})",
            compute_fn=_th_from_fy_F,
        ),
    )


# ======================================================================
# NEW v3 — collinear_force_sum_rules (variable arity, x-axis)
# ======================================================================
def collinear_force_sum_rules(
    force_indices: tuple[int, ...],
    start: str,
    end: str,
    body: int,
    *,
    has_friction: bool,
) -> tuple[RuleVariant, ...]:
    """Net x-axis force sum: `fnx = (fx_friction +) Σ fxi`.

    Variable arity — number of terms determined by `force_indices` and
    `has_friction`. When both are empty (no forces, no friction) the
    function returns `()` because the equation would be vacuous.
    """
    if not force_indices and not has_friction:
        return ()

    fnx_ref = net_force_x(start, end, body)
    fam = "dynamics.collinear_force_sum"
    arity_tag = f"K{len(force_indices)}" + ("_friction" if has_friction else "")
    suffix = f"{arity_tag}::{start}::{end}::b{body}"

    # Term list (kwarg name, QuantityRef) — friction first, then sorted indices
    terms: list[tuple[str, object]] = []
    if has_friction:
        terms.append(("fx_friction", flat_fx_friction(start, end, body)))
    for i in sorted(force_indices):
        terms.append((f"fx{i}", force_x(i, start, end, body)))

    term_names = tuple(name for name, _ in terms)
    term_refs = tuple(ref for _, ref in terms)
    rendered_sum = " + ".join(ref.render() for ref in term_refs)  # type: ignore[attr-defined]

    rules: list[RuleVariant] = [
        RuleVariant(
            id=f"{fam}::fnx::{suffix}",
            family=fam,
            needs=term_refs,  # type: ignore[arg-type]
            input_names=term_names,
            produces=fnx_ref,
            formula_text=f"{fnx_ref.render()} = {rendered_sum}",
            compute_fn=_make_unsigned_sum_fn(term_names),
        )
    ]

    # Inverses: solve for each term
    for target_name, target_ref in terms:
        other_terms = tuple((n, r) for n, r in terms if n != target_name)
        other_names = tuple(n for n, _ in other_terms)
        other_refs = tuple(r for _, r in other_terms)
        rendered_others = (
            " - " + " - ".join(r.render() for r in other_refs)  # type: ignore[attr-defined]
            if other_refs
            else ""
        )
        rules.append(
            RuleVariant(
                id=f"{fam}::solve_{target_name}_{suffix}",
                family=fam,
                needs=(fnx_ref, *other_refs),  # type: ignore[arg-type]
                input_names=("fnx", *other_names),
                produces=target_ref,  # type: ignore[arg-type]
                formula_text=f"{target_ref.render()} = {fnx_ref.render()}{rendered_others}",  # type: ignore[attr-defined]
                compute_fn=_make_unsigned_solve_fn("fnx", other_names),
            )
        )

    return tuple(rules)


# ======================================================================
# NEW v3 — flat_fy_force_sum_rules (variable arity, y-axis with sign)
# ======================================================================
def flat_fy_force_sum_rules(
    force_indices: tuple[int, ...],
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Net y-axis force sum on a flat surface: `fny = n - w + Σ fyi`.

    Always emits — even with K=0 the trivial `fny = n - w` is required so
    that `flat.fy_equilibrium` (`fny = 0`) can derive `n` (per spec line 970).
    """
    fny_ref = net_force_y(start, end, body)
    n_ref = normal_force(start, end, body)
    w_ref = segment("w", start, end, body)
    fam = "flat.fy_force_sum"
    arity_tag = f"K{len(force_indices)}"
    suffix = f"{arity_tag}::{start}::{end}::b{body}"

    # Signed terms: (kwarg-name, ref, sign). +1 for n and fyi; -1 for w.
    signed_terms: list[tuple[str, object, int]] = [
        ("n", n_ref, +1),
        ("w", w_ref, -1),
    ]
    for i in sorted(force_indices):
        signed_terms.append((f"fy{i}", force_y(i, start, end, body), +1))

    term_names = tuple(name for name, _, _ in signed_terms)
    term_refs = tuple(ref for _, ref, _ in signed_terms)
    signed_pairs = tuple((n, s) for n, _, s in signed_terms)

    # Render the formula `n - w + fy1 + fy2 ...` with proper signs
    rendered_terms: list[str] = []
    for idx, (_, ref, sign) in enumerate(signed_terms):
        if idx == 0:
            rendered_terms.append(ref.render())  # type: ignore[attr-defined]
        else:
            rendered_terms.append(f" {'+' if sign == 1 else '-'} {ref.render()}")  # type: ignore[attr-defined]
    rendered_sum = "".join(rendered_terms)

    rules: list[RuleVariant] = [
        RuleVariant(
            id=f"{fam}::fny::{suffix}",
            family=fam,
            needs=term_refs,  # type: ignore[arg-type]
            input_names=term_names,
            produces=fny_ref,
            formula_text=f"{fny_ref.render()} = {rendered_sum}",
            compute_fn=_make_signed_sum_fn(signed_pairs),
        )
    ]

    # Inverses: solve for each signed term
    for target_name, target_ref, target_sign in signed_terms:
        others_signed = tuple((n, s) for n, _, s in signed_terms if n != target_name)
        other_refs = tuple(r for n, r, _ in signed_terms if n != target_name)
        other_names = tuple(n for n, s in others_signed)
        rules.append(
            RuleVariant(
                id=f"{fam}::solve_{target_name}_{suffix}",
                family=fam,
                needs=(fny_ref, *other_refs),  # type: ignore[arg-type]
                input_names=("fny", *other_names),
                produces=target_ref,  # type: ignore[arg-type]
                formula_text=(
                    f"{target_ref.render()} = "  # type: ignore[attr-defined]
                    f"({fny_ref.render()} - signed-sum-of-others) / ({target_sign:+d})"
                ),
                compute_fn=_make_signed_solve_fn("fny", target_sign, others_signed),
            )
        )

    return tuple(rules)


# ======================================================================
# NEW v3 — flat_fy_equilibrium_rules (zero-arg)
# ======================================================================
def flat_fy_equilibrium_rules(
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """`fny = 0` on a flat surface in vertical equilibrium (zero-arg rule)."""
    fny_ref = net_force_y(start, end, body)
    return (
        RuleVariant(
            id=f"flat.fy_equilibrium::fny_zero::{start}::{end}::b{body}",
            family="flat.fy_equilibrium",
            needs=(),
            input_names=(),
            produces=fny_ref,
            formula_text=f"{fny_ref.render()} = 0",
            compute_fn=lambda: 0.0,
        ),
    )


# ======================================================================
# NEW v3 — flat_newton_y_rules (deferred-gated by future vertical_motion)
# ======================================================================
def flat_newton_y_rules(
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Newton's 2nd law on the y-axis on a flat surface (`fny = m·ay`).

    Reserved family — the gating tag (`vertical_motion`) is not in v3.0
    scope, but the rules themselves are emitted whenever this function is
    called. `skill_rules.py` (PR-12) decides whether to call it.
    """
    fny_ref = net_force_y(start, end, body)
    m_ref = body_constant("m", body)
    ay_ref = segment("ay", start, end, body)
    fam = "flat.newton_y"
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::fny::{suffix}",
            family=fam,
            needs=(m_ref, ay_ref),
            input_names=("m", "ay"),
            produces=fny_ref,
            formula_text=f"{fny_ref.render()} = {m_ref.render()}·{ay_ref.render()}",
            compute_fn=lambda *, m, ay: m * ay,
        ),
        RuleVariant(
            id=f"{fam}::ay::{suffix}",
            family=fam,
            needs=(fny_ref, m_ref),
            input_names=("fny", "m"),
            produces=ay_ref,
            formula_text=f"{ay_ref.render()} = {fny_ref.render()}/{m_ref.render()}",
            compute_fn=lambda *, fny, m: _safe_div(fny, m),
        ),
        RuleVariant(
            id=f"{fam}::m::{suffix}",
            family=fam,
            needs=(fny_ref, ay_ref),
            input_names=("fny", "ay"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = {fny_ref.render()}/{ay_ref.render()}",
            compute_fn=lambda *, fny, ay: _safe_div(fny, ay),
        ),
    )


# ======================================================================
# NEW v3 — flat_fx_friction_moving_right_rules (gated by `moving_right`)
# ======================================================================
def flat_fx_friction_moving_right_rules(
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Body moves +x ⇒ friction acts -x ⇒ `fx_friction = -f`.

    Inverse `f = -fx_friction` is guarded so the friction magnitude stays
    non-negative (`fx_friction > 0` would contradict the moving_right tag).
    """
    fx_friction_ref = flat_fx_friction(start, end, body)
    f_ref = segment("f", start, end, body)
    fam = "flat.fx_friction_moving_right"
    suffix = f"{start}::{end}::b{body}"

    def _f_from_fx_friction(*, fx_friction: float) -> float:
        if fx_friction > _ZERO_GUARD:
            raise ValueError(f"fx_friction={fx_friction} > 0 contradicts moving_right tag")
        return -fx_friction

    return (
        RuleVariant(
            id=f"{fam}::fx_friction::{suffix}",
            family=fam,
            needs=(f_ref,),
            input_names=("f",),
            produces=fx_friction_ref,
            formula_text=f"{fx_friction_ref.render()} = -{f_ref.render()}",
            compute_fn=lambda *, f: -f,
        ),
        RuleVariant(
            id=f"{fam}::f::{suffix}",
            family=fam,
            needs=(fx_friction_ref,),
            input_names=("fx_friction",),
            produces=f_ref,
            formula_text=f"{f_ref.render()} = -{fx_friction_ref.render()}",
            compute_fn=_f_from_fx_friction,
        ),
    )


# ======================================================================
# NEW v3 — flat_fx_friction_moving_left_rules (gated by `moving_left`)
# ======================================================================
def flat_fx_friction_moving_left_rules(
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Body moves -x ⇒ friction acts +x ⇒ `fx_friction = +f`.

    Inverse `f = fx_friction` is guarded so the friction magnitude stays
    non-negative (`fx_friction < 0` would contradict the moving_left tag).
    """
    fx_friction_ref = flat_fx_friction(start, end, body)
    f_ref = segment("f", start, end, body)
    fam = "flat.fx_friction_moving_left"
    suffix = f"{start}::{end}::b{body}"

    def _f_from_fx_friction(*, fx_friction: float) -> float:
        if fx_friction < -_ZERO_GUARD:
            raise ValueError(f"fx_friction={fx_friction} < 0 contradicts moving_left tag")
        return fx_friction

    return (
        RuleVariant(
            id=f"{fam}::fx_friction::{suffix}",
            family=fam,
            needs=(f_ref,),
            input_names=("f",),
            produces=fx_friction_ref,
            formula_text=f"{fx_friction_ref.render()} = +{f_ref.render()}",
            compute_fn=lambda *, f: f,
        ),
        RuleVariant(
            id=f"{fam}::f::{suffix}",
            family=fam,
            needs=(fx_friction_ref,),
            input_names=("fx_friction",),
            produces=f_ref,
            formula_text=f"{f_ref.render()} = {fx_friction_ref.render()}",
            compute_fn=_f_from_fx_friction,
        ),
    )


__all__ = [
    "collinear_force_sum_rules",
    "flat_fx_friction_moving_left_rules",
    "flat_fx_friction_moving_right_rules",
    "flat_fy_equilibrium_rules",
    "flat_fy_force_sum_rules",
    "flat_newton_y_rules",
    "force_decomposition_rules",
    "friction_scalar_laws",
    "newton_axis_laws",
    "weight_magnitude_laws",
    "weight_y_laws",
]
