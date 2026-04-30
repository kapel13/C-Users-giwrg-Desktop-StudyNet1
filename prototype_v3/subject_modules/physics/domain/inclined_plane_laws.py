"""Inclined-plane physics — slope-frame rule library (NEW in v3).

Per ARCHITECTURE.md §"inclined_plane_laws.py" + §OD-2 (positive = down the
slope) + §OD-3 (perp axis with `gn − n + Σfn` form) + §OD-5 (kinematics
gating by `constant_acceleration` / `uniform_velocity` tags) + §OD-6
(external force decomposition into slope frame).

15 generators, 14 rule families, all under `inclined_plane.*`:

  inclined_gravity_decomposition_rules           — 8 variants
  inclined_path_geometry_rules                   — 6 variants (OD-2 sign)
  inclined_perp_force_sum_rules                  — variable arity (signed gn-n+Σfn)
  inclined_perp_equilibrium_rules                — zero-arg fnn=0
  inclined_newton_perp_rules                     — 3 variants
  inclined_newton_slope_rules                    — 3 variants (fns = m·as)
  inclined_slope_force_sum_rules                 — variable arity (gs[+fric]+Σfs)
  inclined_fs_friction_down_rules                — 2 variants (sliding_down guard)
  inclined_fs_friction_up_rules                  — 2 variants (sliding_up guard)
  inclined_frame_force_decomposition_rules       — 6 variants/index (OD-6)
  inclined_kinematics_const_accel_laws           — 13 variants (delegates)
  inclined_kinematics_uniform_laws               — 5 variants (delegates)
  inclined_velocity_magnitude_definition_rules   — 1 forward (per phase)
  inclined_velocity_sign_down_rules              — 1 variant (sliding_down)
  inclined_velocity_sign_up_rules                — 1 variant (sliding_up)

All gating (regime tags) lives in `skill_rules.py` (PR-12); this module
emits rules unconditionally from its parameters. Trig contract (IBD-3):
every angle goes through `_trig.py`.

Helper duplication note: closure factories `_make_unsigned_sum_fn` /
`_make_signed_sum_fn` etc. are duplicated in `dynamics_laws.py` and
`structural_laws.py`. Logged as a future-refactor candidate in
lessons-learned.md (PR-09 entry). Threshold for centralization is ≥4
modules; current = 3.
"""

from __future__ import annotations

from collections.abc import Callable

from prototype_v3.shared_kernel.domain import RuleVariant
from prototype_v3.subject_modules.physics.domain._trig import (
    acos_deg,
    asin_deg,
    atan_deg,
    cos_deg,
    sin_deg,
)
from prototype_v3.subject_modules.physics.domain.core_laws import (
    kinematics_1d_const_accel_parametric,
    kinematics_1d_uniform_parametric,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    body_constant,
    gravity,
    incline_an_perp,
    incline_angle,
    incline_as,
    incline_ds,
    incline_fn,
    incline_fnn,
    incline_fns,
    incline_fs,
    incline_fs_friction,
    incline_gn,
    incline_gs,
    incline_vs,
    normal_force,
    segment,
    state,
)

# ----------------------------------------------------------------------
# Numeric utilities (private, module-local — see lessons-learned PR-09)
# ----------------------------------------------------------------------
_ZERO_GUARD = 1e-12


def _safe_div(numerator: float, denominator: float) -> float:
    if abs(denominator) < _ZERO_GUARD:
        raise ValueError("division by zero")
    return numerator / denominator


def _make_unsigned_sum_fn(names: tuple[str, ...]) -> Callable[..., float]:
    """`compute_fn` for `produces = Σ kwargs[name]` (all coefficients +1)."""

    def fn(**kwargs: float) -> float:
        return sum(kwargs[n] for n in names)

    return fn


def _make_unsigned_solve_fn(lhs_name: str, other_names: tuple[str, ...]) -> Callable[..., float]:
    """Inverse of an all-+1-coefficient sum: `target = lhs - Σ others`."""

    def fn(**kwargs: float) -> float:
        return kwargs[lhs_name] - sum(kwargs[n] for n in other_names)

    return fn


def _make_signed_sum_fn(signed_names: tuple[tuple[str, int], ...]) -> Callable[..., float]:
    """`compute_fn` for `produces = Σ sign · kwargs[name]`."""

    def fn(**kwargs: float) -> float:
        return sum(sign * kwargs[n] for n, sign in signed_names)

    return fn


def _make_signed_solve_fn(
    lhs_name: str,
    target_sign: int,
    others_signed: tuple[tuple[str, int], ...],
) -> Callable[..., float]:
    """Inverse of a signed sum: `target = (lhs - Σ s·other) / target_sign`."""

    def fn(**kwargs: float) -> float:
        return (kwargs[lhs_name] - sum(s * kwargs[n] for n, s in others_signed)) / target_sign

    return fn


# ======================================================================
# inclined_gravity_decomposition_rules — 8 variants
# ======================================================================
def inclined_gravity_decomposition_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Decompose gravity into slope-frame components (gs, gn) given (g, phi).

    8 variants per ARCHITECTURE.md §"inclined_gravity_decomposition_rules":
      - 2 forwards (gs from g/phi, gn from g/phi)
      - 4 inverses (g from gs/phi, g from gn/phi, phi from gs/g, phi from gn/g)
      - 2 cross  (phi from gs/gn, g from gs/gn)
    """
    g_ref = gravity()
    phi_ref = incline_angle(start, end, body)
    gs_ref = incline_gs(start, end, body)
    gn_ref = incline_gn(start, end, body)
    fam = "inclined_plane.gravity_decomposition"
    suffix = f"{start}::{end}::b{body}"

    def _g_from_gs_phi(*, gs: float, phi: float) -> float:
        s = sin_deg(phi)
        if abs(s) < _ZERO_GUARD:
            raise ValueError(f"sin(phi)≈0 at phi={phi}; cannot recover g from gs alone")
        return gs / s

    def _g_from_gn_phi(*, gn: float, phi: float) -> float:
        c = cos_deg(phi)
        if abs(c) < _ZERO_GUARD:
            raise ValueError(f"cos(phi)≈0 at phi={phi}; cannot recover g from gn alone")
        return gn / c

    def _phi_from_gs_g(*, gs: float, g: float) -> float:
        if abs(g) < _ZERO_GUARD:
            raise ValueError("g≈0; angle undefined")
        ratio = gs / g
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"asin domain error: gs/g = {ratio}")
        return asin_deg(ratio)

    def _phi_from_gn_g(*, gn: float, g: float) -> float:
        if abs(g) < _ZERO_GUARD:
            raise ValueError("g≈0; angle undefined")
        ratio = gn / g
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"acos domain error: gn/g = {ratio}")
        return acos_deg(ratio)

    def _phi_from_gs_gn(*, gs: float, gn: float) -> float:
        if abs(gn) < _ZERO_GUARD:
            raise ValueError("gn≈0; cannot recover phi from gs/gn")
        return atan_deg(gs / gn)

    return (
        RuleVariant(
            id=f"{fam}::gs_from_g_phi::{suffix}",
            family=fam,
            needs=(g_ref, phi_ref),
            input_names=("g", "phi"),
            produces=gs_ref,
            formula_text=f"{gs_ref.render()} = {g_ref.render()}·sin({phi_ref.render()})",
            compute_fn=lambda *, g, phi: g * sin_deg(phi),
        ),
        RuleVariant(
            id=f"{fam}::gn_from_g_phi::{suffix}",
            family=fam,
            needs=(g_ref, phi_ref),
            input_names=("g", "phi"),
            produces=gn_ref,
            formula_text=f"{gn_ref.render()} = {g_ref.render()}·cos({phi_ref.render()})",
            compute_fn=lambda *, g, phi: g * cos_deg(phi),
        ),
        RuleVariant(
            id=f"{fam}::g_from_gs_phi::{suffix}",
            family=fam,
            needs=(gs_ref, phi_ref),
            input_names=("gs", "phi"),
            produces=g_ref,
            formula_text=f"{g_ref.render()} = {gs_ref.render()}/sin({phi_ref.render()})",
            compute_fn=_g_from_gs_phi,
        ),
        RuleVariant(
            id=f"{fam}::g_from_gn_phi::{suffix}",
            family=fam,
            needs=(gn_ref, phi_ref),
            input_names=("gn", "phi"),
            produces=g_ref,
            formula_text=f"{g_ref.render()} = {gn_ref.render()}/cos({phi_ref.render()})",
            compute_fn=_g_from_gn_phi,
        ),
        RuleVariant(
            id=f"{fam}::phi_from_gs_g::{suffix}",
            family=fam,
            needs=(gs_ref, g_ref),
            input_names=("gs", "g"),
            produces=phi_ref,
            formula_text=f"{phi_ref.render()} = asin({gs_ref.render()}/{g_ref.render()})",
            compute_fn=_phi_from_gs_g,
        ),
        RuleVariant(
            id=f"{fam}::phi_from_gn_g::{suffix}",
            family=fam,
            needs=(gn_ref, g_ref),
            input_names=("gn", "g"),
            produces=phi_ref,
            formula_text=f"{phi_ref.render()} = acos({gn_ref.render()}/{g_ref.render()})",
            compute_fn=_phi_from_gn_g,
        ),
        RuleVariant(
            id=f"{fam}::phi_from_gs_gn::{suffix}",
            family=fam,
            needs=(gs_ref, gn_ref),
            input_names=("gs", "gn"),
            produces=phi_ref,
            formula_text=f"{phi_ref.render()} = atan({gs_ref.render()}/{gn_ref.render()})",
            compute_fn=_phi_from_gs_gn,
        ),
        RuleVariant(
            id=f"{fam}::g_from_gs_gn::{suffix}",
            family=fam,
            needs=(gs_ref, gn_ref),
            input_names=("gs", "gn"),
            produces=g_ref,
            formula_text=f"{g_ref.render()} = sqrt({gs_ref.render()}² + {gn_ref.render()}²)",
            compute_fn=lambda *, gs, gn: (gs * gs + gn * gn) ** 0.5,
        ),
    )


# ======================================================================
# inclined_path_geometry_rules — 6 variants (OD-2 sign convention)
# ======================================================================
def inclined_path_geometry_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Bridge slope-frame `ds` with world-frame `dy`/`dx` via `phi`.

    OD-2 convention: ds > 0 ⇒ body sliding down ⇒ dy < 0 (descent),
    dx > 0 (assuming +x-tilt orientation).
    """
    phi_ref = incline_angle(start, end, body)
    ds_ref = incline_ds(start, end, body)
    dy_ref = segment("dy", start, end, body)
    dx_ref = segment("dx", start, end, body)
    fam = "inclined_plane.path_geometry"
    suffix = f"{start}::{end}::b{body}"

    def _ds_from_dy_phi(*, dy: float, phi: float) -> float:
        s = sin_deg(phi)
        if abs(s) < _ZERO_GUARD:
            raise ValueError(f"sin(phi)≈0 at phi={phi}; cannot recover ds from dy alone")
        return -dy / s

    def _ds_from_dx_phi(*, dx: float, phi: float) -> float:
        c = cos_deg(phi)
        if abs(c) < _ZERO_GUARD:
            raise ValueError(f"cos(phi)≈0 at phi={phi}; cannot recover ds from dx alone")
        return dx / c

    def _phi_from_dy_ds(*, dy: float, ds: float) -> float:
        if abs(ds) < _ZERO_GUARD:
            raise ValueError("ds≈0; angle undefined")
        ratio = -dy / ds
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"asin domain error: -dy/ds = {ratio}")
        return asin_deg(ratio)

    def _phi_from_dx_ds(*, dx: float, ds: float) -> float:
        if abs(ds) < _ZERO_GUARD:
            raise ValueError("ds≈0; angle undefined")
        ratio = dx / ds
        if ratio < -1.0 or ratio > 1.0:
            raise ValueError(f"acos domain error: dx/ds = {ratio}")
        return acos_deg(ratio)

    return (
        RuleVariant(
            id=f"{fam}::dy_from_ds_phi::{suffix}",
            family=fam,
            needs=(ds_ref, phi_ref),
            input_names=("ds", "phi"),
            produces=dy_ref,
            formula_text=f"{dy_ref.render()} = -{ds_ref.render()}·sin({phi_ref.render()})",
            compute_fn=lambda *, ds, phi: -ds * sin_deg(phi),
        ),
        RuleVariant(
            id=f"{fam}::dx_from_ds_phi::{suffix}",
            family=fam,
            needs=(ds_ref, phi_ref),
            input_names=("ds", "phi"),
            produces=dx_ref,
            formula_text=f"{dx_ref.render()} = {ds_ref.render()}·cos({phi_ref.render()})",
            compute_fn=lambda *, ds, phi: ds * cos_deg(phi),
        ),
        RuleVariant(
            id=f"{fam}::ds_from_dy_phi::{suffix}",
            family=fam,
            needs=(dy_ref, phi_ref),
            input_names=("dy", "phi"),
            produces=ds_ref,
            formula_text=f"{ds_ref.render()} = -{dy_ref.render()}/sin({phi_ref.render()})",
            compute_fn=_ds_from_dy_phi,
        ),
        RuleVariant(
            id=f"{fam}::ds_from_dx_phi::{suffix}",
            family=fam,
            needs=(dx_ref, phi_ref),
            input_names=("dx", "phi"),
            produces=ds_ref,
            formula_text=f"{ds_ref.render()} = {dx_ref.render()}/cos({phi_ref.render()})",
            compute_fn=_ds_from_dx_phi,
        ),
        RuleVariant(
            id=f"{fam}::phi_from_dy_ds::{suffix}",
            family=fam,
            needs=(dy_ref, ds_ref),
            input_names=("dy", "ds"),
            produces=phi_ref,
            formula_text=f"{phi_ref.render()} = asin(-{dy_ref.render()}/{ds_ref.render()})",
            compute_fn=_phi_from_dy_ds,
        ),
        RuleVariant(
            id=f"{fam}::phi_from_dx_ds::{suffix}",
            family=fam,
            needs=(dx_ref, ds_ref),
            input_names=("dx", "ds"),
            produces=phi_ref,
            formula_text=f"{phi_ref.render()} = acos({dx_ref.render()}/{ds_ref.render()})",
            compute_fn=_phi_from_dx_ds,
        ),
    )


# ======================================================================
# inclined_perp_force_sum_rules — variable arity, signed (gn − n + Σfn)
# ======================================================================
def inclined_perp_force_sum_rules(
    force_indices: tuple[int, ...],
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Net perpendicular force sum: `fnn = gn - n + Σ fni`.

    Mirrors `flat_fy_force_sum_rules` (signed-sum pattern, all ±1 coefficients).
    Always emits — even with K=0 the trivial `fnn = gn - n` is required so
    that `perp_equilibrium` (`fnn = 0`) can derive `n`.
    """
    fnn_ref = incline_fnn(start, end, body)
    gn_ref = incline_gn(start, end, body)
    n_ref = normal_force(start, end, body)
    fam = "inclined_plane.perp_force_sum"
    arity_tag = f"K{len(force_indices)}"
    suffix = f"{arity_tag}::{start}::{end}::b{body}"

    signed_terms: list[tuple[str, object, int]] = [
        ("gn", gn_ref, +1),
        ("n", n_ref, -1),
    ]
    for i in sorted(force_indices):
        signed_terms.append((f"fn{i}", incline_fn(i, start, end, body), +1))

    term_names = tuple(name for name, _, _ in signed_terms)
    term_refs = tuple(ref for _, ref, _ in signed_terms)
    signed_pairs = tuple((n, s) for n, _, s in signed_terms)

    rendered_terms: list[str] = []
    for idx, (_, ref, sign) in enumerate(signed_terms):
        if idx == 0:
            rendered_terms.append(ref.render())  # type: ignore[attr-defined]
        else:
            rendered_terms.append(f" {'+' if sign == 1 else '-'} {ref.render()}")  # type: ignore[attr-defined]
    rendered_sum = "".join(rendered_terms)

    rules: list[RuleVariant] = [
        RuleVariant(
            id=f"{fam}::fnn::{suffix}",
            family=fam,
            needs=term_refs,  # type: ignore[arg-type]
            input_names=term_names,
            produces=fnn_ref,
            formula_text=f"{fnn_ref.render()} = {rendered_sum}",
            compute_fn=_make_signed_sum_fn(signed_pairs),
        )
    ]

    for target_name, target_ref, target_sign in signed_terms:
        others_signed = tuple((n, s) for n, _, s in signed_terms if n != target_name)
        other_refs = tuple(r for n, r, _ in signed_terms if n != target_name)
        other_names = tuple(n for n, s in others_signed)
        rules.append(
            RuleVariant(
                id=f"{fam}::solve_{target_name}_{suffix}",
                family=fam,
                needs=(fnn_ref, *other_refs),  # type: ignore[arg-type]
                input_names=("fnn", *other_names),
                produces=target_ref,  # type: ignore[arg-type]
                formula_text=(
                    f"{target_ref.render()} = "  # type: ignore[attr-defined]
                    f"({fnn_ref.render()} - signed-sum-of-others) / ({target_sign:+d})"
                ),
                compute_fn=_make_signed_solve_fn("fnn", target_sign, others_signed),
            )
        )

    return tuple(rules)


# ======================================================================
# inclined_perp_equilibrium_rules — zero-arg fnn = 0
# ======================================================================
def inclined_perp_equilibrium_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """`fnn = 0` when body stays on the surface (always with `inclined_plane`)."""
    fnn_ref = incline_fnn(start, end, body)
    return (
        RuleVariant(
            id=f"inclined_plane.perp_equilibrium::fnn_zero::{start}::{end}::b{body}",
            family="inclined_plane.perp_equilibrium",
            needs=(),
            input_names=(),
            produces=fnn_ref,
            formula_text=f"{fnn_ref.render()} = 0",
            compute_fn=lambda: 0.0,
        ),
    )


# ======================================================================
# inclined_newton_perp_rules — fnn = m·an_perp + 2 inverses
# ======================================================================
def inclined_newton_perp_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Newton's 2nd law on the perp axis (reserved for future lift-off scenarios)."""
    fnn_ref = incline_fnn(start, end, body)
    m_ref = body_constant("m", body)
    an_perp_ref = incline_an_perp(start, end, body)
    fam = "inclined_plane.newton_perp"
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::fnn::{suffix}",
            family=fam,
            needs=(m_ref, an_perp_ref),
            input_names=("m", "an_perp"),
            produces=fnn_ref,
            formula_text=f"{fnn_ref.render()} = {m_ref.render()}·{an_perp_ref.render()}",
            compute_fn=lambda *, m, an_perp: m * an_perp,
        ),
        RuleVariant(
            id=f"{fam}::an_perp::{suffix}",
            family=fam,
            needs=(fnn_ref, m_ref),
            input_names=("fnn", "m"),
            produces=an_perp_ref,
            formula_text=f"{an_perp_ref.render()} = {fnn_ref.render()}/{m_ref.render()}",
            compute_fn=lambda *, fnn, m: _safe_div(fnn, m),
        ),
        RuleVariant(
            id=f"{fam}::m::{suffix}",
            family=fam,
            needs=(fnn_ref, an_perp_ref),
            input_names=("fnn", "an_perp"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = {fnn_ref.render()}/{an_perp_ref.render()}",
            compute_fn=lambda *, fnn, an_perp: _safe_div(fnn, an_perp),
        ),
    )


# ======================================================================
# inclined_newton_slope_rules — fns = m·as + 2 inverses
# ======================================================================
def inclined_newton_slope_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Newton's 2nd law along the slope (`fns = m·as`)."""
    fns_ref = incline_fns(start, end, body)
    m_ref = body_constant("m", body)
    as_ref = incline_as(start, end, body)
    fam = "inclined_plane.newton_slope"
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::fns::{suffix}",
            family=fam,
            needs=(m_ref, as_ref),
            input_names=("m", "as"),
            produces=fns_ref,
            formula_text=f"{fns_ref.render()} = {m_ref.render()}·{as_ref.render()}",
            compute_fn=lambda **kw: kw["m"] * kw["as"],
        ),
        RuleVariant(
            id=f"{fam}::as::{suffix}",
            family=fam,
            needs=(fns_ref, m_ref),
            input_names=("fns", "m"),
            produces=as_ref,
            formula_text=f"{as_ref.render()} = {fns_ref.render()}/{m_ref.render()}",
            compute_fn=lambda *, fns, m: _safe_div(fns, m),
        ),
        RuleVariant(
            id=f"{fam}::m::{suffix}",
            family=fam,
            needs=(fns_ref, as_ref),
            input_names=("fns", "as"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = {fns_ref.render()}/{as_ref.render()}",
            compute_fn=lambda **kw: _safe_div(kw["fns"], kw["as"]),
        ),
    )


# ======================================================================
# inclined_slope_force_sum_rules — variable arity, all-+1 (fns = gs + … + Σfsi)
# ======================================================================
def inclined_slope_force_sum_rules(
    force_indices: tuple[int, ...],
    start: str,
    end: str,
    body: int,
    *,
    has_friction: bool,
) -> tuple[RuleVariant, ...]:
    """Net slope force sum: `fns = gs [+ fs_friction] + Σ fsi` (all-+1 coefficients)."""
    fns_ref = incline_fns(start, end, body)
    gs_ref = incline_gs(start, end, body)
    fam = "inclined_plane.slope_force_sum"
    arity_tag = f"K{len(force_indices)}" + ("_friction" if has_friction else "")
    suffix = f"{arity_tag}::{start}::{end}::b{body}"

    terms: list[tuple[str, object]] = [("gs", gs_ref)]
    if has_friction:
        terms.append(("fs_friction", incline_fs_friction(start, end, body)))
    for i in sorted(force_indices):
        terms.append((f"fs{i}", incline_fs(i, start, end, body)))

    term_names = tuple(name for name, _ in terms)
    term_refs = tuple(ref for _, ref in terms)
    rendered_sum = " + ".join(ref.render() for ref in term_refs)  # type: ignore[attr-defined]

    rules: list[RuleVariant] = [
        RuleVariant(
            id=f"{fam}::fns::{suffix}",
            family=fam,
            needs=term_refs,  # type: ignore[arg-type]
            input_names=term_names,
            produces=fns_ref,
            formula_text=f"{fns_ref.render()} = {rendered_sum}",
            compute_fn=_make_unsigned_sum_fn(term_names),
        )
    ]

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
                needs=(fns_ref, *other_refs),  # type: ignore[arg-type]
                input_names=("fns", *other_names),
                produces=target_ref,  # type: ignore[arg-type]
                formula_text=f"{target_ref.render()} = {fns_ref.render()}{rendered_others}",  # type: ignore[attr-defined]
                compute_fn=_make_unsigned_solve_fn("fns", other_names),
            )
        )

    return tuple(rules)


# ======================================================================
# inclined_fs_friction_down_rules — gated by `sliding_down`
# ======================================================================
def inclined_fs_friction_down_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Body sliding down ⇒ friction acts up the slope ⇒ `fs_friction = -f`."""
    fs_friction_ref = incline_fs_friction(start, end, body)
    f_ref = segment("f", start, end, body)
    fam = "inclined_plane.fs_friction_down"
    suffix = f"{start}::{end}::b{body}"

    def _f_from_fs_friction(*, fs_friction: float) -> float:
        if fs_friction > _ZERO_GUARD:
            raise ValueError(f"fs_friction={fs_friction} > 0 contradicts sliding_down tag")
        return -fs_friction

    return (
        RuleVariant(
            id=f"{fam}::fs_friction::{suffix}",
            family=fam,
            needs=(f_ref,),
            input_names=("f",),
            produces=fs_friction_ref,
            formula_text=f"{fs_friction_ref.render()} = -{f_ref.render()}",
            compute_fn=lambda *, f: -f,
        ),
        RuleVariant(
            id=f"{fam}::f::{suffix}",
            family=fam,
            needs=(fs_friction_ref,),
            input_names=("fs_friction",),
            produces=f_ref,
            formula_text=f"{f_ref.render()} = -{fs_friction_ref.render()}",
            compute_fn=_f_from_fs_friction,
        ),
    )


# ======================================================================
# inclined_fs_friction_up_rules — gated by `sliding_up`
# ======================================================================
def inclined_fs_friction_up_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Body sliding up ⇒ friction acts down the slope ⇒ `fs_friction = +f`."""
    fs_friction_ref = incline_fs_friction(start, end, body)
    f_ref = segment("f", start, end, body)
    fam = "inclined_plane.fs_friction_up"
    suffix = f"{start}::{end}::b{body}"

    def _f_from_fs_friction(*, fs_friction: float) -> float:
        if fs_friction < -_ZERO_GUARD:
            raise ValueError(f"fs_friction={fs_friction} < 0 contradicts sliding_up tag")
        return fs_friction

    return (
        RuleVariant(
            id=f"{fam}::fs_friction::{suffix}",
            family=fam,
            needs=(f_ref,),
            input_names=("f",),
            produces=fs_friction_ref,
            formula_text=f"{fs_friction_ref.render()} = +{f_ref.render()}",
            compute_fn=lambda *, f: f,
        ),
        RuleVariant(
            id=f"{fam}::f::{suffix}",
            family=fam,
            needs=(fs_friction_ref,),
            input_names=("fs_friction",),
            produces=f_ref,
            formula_text=f"{f_ref.render()} = {fs_friction_ref.render()}",
            compute_fn=_f_from_fs_friction,
        ),
    )


# ======================================================================
# inclined_frame_force_decomposition_rules — 6 variants per index (OD-6)
# ======================================================================
def inclined_frame_force_decomposition_rules(
    i: int,
    start: str,
    end: str,
    body: int,
) -> tuple[RuleVariant, ...]:
    """Rotate force i between (fxi, fyi) and (fsi, fni) by angle phi.

    Forwards:
      fsi = fxi·cos(phi) + fyi·sin(phi)
      fni = fxi·sin(phi) − fyi·cos(phi)
    Inverses (4 total) — guards as documented per case.
    """
    phi_ref = incline_angle(start, end, body)
    fxi_ref = segment(f"fx{i}", start, end, body)
    fyi_ref = segment(f"fy{i}", start, end, body)
    fsi_ref = incline_fs(i, start, end, body)
    fni_ref = incline_fn(i, start, end, body)
    fam = "inclined_plane.slope_force_decomposition"
    suffix = f"F{i}::{start}::{end}::b{body}"

    def _fxi_from_fsi(*, fs: float, fy: float, phi: float) -> float:
        c = cos_deg(phi)
        if abs(c) < _ZERO_GUARD:
            raise ValueError(f"cos(phi)≈0 at phi={phi}; cannot solve fxi from fsi")
        return (fs - fy * sin_deg(phi)) / c

    def _fyi_from_fsi(*, fs: float, fx: float, phi: float) -> float:
        s = sin_deg(phi)
        if abs(s) < _ZERO_GUARD:
            raise ValueError(f"sin(phi)≈0 at phi={phi}; cannot solve fyi from fsi")
        return (fs - fx * cos_deg(phi)) / s

    def _fxi_from_fni(*, fn: float, fy: float, phi: float) -> float:
        s = sin_deg(phi)
        if abs(s) < _ZERO_GUARD:
            raise ValueError(f"sin(phi)≈0 at phi={phi}; cannot solve fxi from fni")
        return (fn + fy * cos_deg(phi)) / s

    def _fyi_from_fni(*, fn: float, fx: float, phi: float) -> float:
        c = cos_deg(phi)
        if abs(c) < _ZERO_GUARD:
            raise ValueError(f"cos(phi)≈0 at phi={phi}; cannot solve fyi from fni")
        return (fx * sin_deg(phi) - fn) / c

    return (
        RuleVariant(
            id=f"{fam}::fs_from_fx_fy_phi::{suffix}",
            family=fam,
            needs=(fxi_ref, fyi_ref, phi_ref),
            input_names=("fx", "fy", "phi"),
            produces=fsi_ref,
            formula_text=(
                f"{fsi_ref.render()} = "
                f"{fxi_ref.render()}·cos({phi_ref.render()}) + "
                f"{fyi_ref.render()}·sin({phi_ref.render()})"
            ),
            compute_fn=lambda *, fx, fy, phi: fx * cos_deg(phi) + fy * sin_deg(phi),
        ),
        RuleVariant(
            id=f"{fam}::fn_from_fx_fy_phi::{suffix}",
            family=fam,
            needs=(fxi_ref, fyi_ref, phi_ref),
            input_names=("fx", "fy", "phi"),
            produces=fni_ref,
            formula_text=(
                f"{fni_ref.render()} = "
                f"{fxi_ref.render()}·sin({phi_ref.render()}) − "
                f"{fyi_ref.render()}·cos({phi_ref.render()})"
            ),
            compute_fn=lambda *, fx, fy, phi: fx * sin_deg(phi) - fy * cos_deg(phi),
        ),
        RuleVariant(
            id=f"{fam}::fx_from_fs_fy_phi::{suffix}",
            family=fam,
            needs=(fsi_ref, fyi_ref, phi_ref),
            input_names=("fs", "fy", "phi"),
            produces=fxi_ref,
            formula_text=(
                f"{fxi_ref.render()} = "
                f"({fsi_ref.render()} − {fyi_ref.render()}·sin({phi_ref.render()})) "
                f"/ cos({phi_ref.render()})"
            ),
            compute_fn=_fxi_from_fsi,
        ),
        RuleVariant(
            id=f"{fam}::fy_from_fs_fx_phi::{suffix}",
            family=fam,
            needs=(fsi_ref, fxi_ref, phi_ref),
            input_names=("fs", "fx", "phi"),
            produces=fyi_ref,
            formula_text=(
                f"{fyi_ref.render()} = "
                f"({fsi_ref.render()} − {fxi_ref.render()}·cos({phi_ref.render()})) "
                f"/ sin({phi_ref.render()})"
            ),
            compute_fn=_fyi_from_fsi,
        ),
        RuleVariant(
            id=f"{fam}::fx_from_fn_fy_phi::{suffix}",
            family=fam,
            needs=(fni_ref, fyi_ref, phi_ref),
            input_names=("fn", "fy", "phi"),
            produces=fxi_ref,
            formula_text=(
                f"{fxi_ref.render()} = "
                f"({fni_ref.render()} + {fyi_ref.render()}·cos({phi_ref.render()})) "
                f"/ sin({phi_ref.render()})"
            ),
            compute_fn=_fxi_from_fni,
        ),
        RuleVariant(
            id=f"{fam}::fy_from_fn_fx_phi::{suffix}",
            family=fam,
            needs=(fni_ref, fxi_ref, phi_ref),
            input_names=("fn", "fx", "phi"),
            produces=fyi_ref,
            formula_text=(
                f"{fyi_ref.render()} = "
                f"({fxi_ref.render()}·sin({phi_ref.render()}) − {fni_ref.render()}) "
                f"/ cos({phi_ref.render()})"
            ),
            compute_fn=_fyi_from_fni,
        ),
    )


# ======================================================================
# inclined_kinematics_const_accel_laws / uniform_laws — delegate
# ======================================================================
def inclined_kinematics_const_accel_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Slope-frame constant-acceleration kinematics. Reuses core_laws parametric
    helper with `vel="vs"`, `acc="as"`, `disp="ds"`.
    """
    return kinematics_1d_const_accel_parametric(
        start,
        end,
        body,
        vel="vs",
        acc="as",
        disp="ds",
        family="inclined_plane.kinematics_const_accel",
    )


def inclined_kinematics_uniform_laws(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Slope-frame uniform-velocity kinematics. Reuses core_laws parametric helper."""
    return kinematics_1d_uniform_parametric(
        start,
        end,
        body,
        vel="vs",
        disp="ds",
        family="inclined_plane.kinematics_uniform",
    )


# ======================================================================
# inclined_velocity_magnitude_definition_rules — vm = sqrt(vs²) per phase
# ======================================================================
def inclined_velocity_magnitude_definition_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """Per-phase forward: `vm = sqrt(vs²) = |vs|` (always valid, no sign needed)."""
    vs_ref = incline_vs(phase, body)
    vm_ref = state("vm", phase, body)
    fam = "inclined_plane.velocity_magnitude_definition"

    return (
        RuleVariant(
            id=f"{fam}::vm::{phase}::b{body}",
            family=fam,
            needs=(vs_ref,),
            input_names=("vs",),
            produces=vm_ref,
            formula_text=f"{vm_ref.render()} = sqrt({vs_ref.render()}²)",
            compute_fn=lambda *, vs: (vs * vs) ** 0.5,
        ),
    )


# ======================================================================
# inclined_velocity_sign_down_rules / up_rules — gated inverses
# ======================================================================
def inclined_velocity_sign_down_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """OD-2: `sliding_down` ⇒ vs > 0 ⇒ `vs = +vm`."""
    vs_ref = incline_vs(phase, body)
    vm_ref = state("vm", phase, body)
    fam = "inclined_plane.velocity_sign_down"
    return (
        RuleVariant(
            id=f"{fam}::vs::{phase}::b{body}",
            family=fam,
            needs=(vm_ref,),
            input_names=("vm",),
            produces=vs_ref,
            formula_text=f"{vs_ref.render()} = +{vm_ref.render()}",
            compute_fn=lambda *, vm: vm,
        ),
    )


def inclined_velocity_sign_up_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """OD-2: `sliding_up` ⇒ vs < 0 ⇒ `vs = -vm`."""
    vs_ref = incline_vs(phase, body)
    vm_ref = state("vm", phase, body)
    fam = "inclined_plane.velocity_sign_up"
    return (
        RuleVariant(
            id=f"{fam}::vs::{phase}::b{body}",
            family=fam,
            needs=(vm_ref,),
            input_names=("vm",),
            produces=vs_ref,
            formula_text=f"{vs_ref.render()} = -{vm_ref.render()}",
            compute_fn=lambda *, vm: -vm,
        ),
    )


__all__ = [
    "inclined_frame_force_decomposition_rules",
    "inclined_fs_friction_down_rules",
    "inclined_fs_friction_up_rules",
    "inclined_gravity_decomposition_rules",
    "inclined_kinematics_const_accel_laws",
    "inclined_kinematics_uniform_laws",
    "inclined_newton_perp_rules",
    "inclined_newton_slope_rules",
    "inclined_path_geometry_rules",
    "inclined_perp_equilibrium_rules",
    "inclined_perp_force_sum_rules",
    "inclined_slope_force_sum_rules",
    "inclined_velocity_magnitude_definition_rules",
    "inclined_velocity_sign_down_rules",
    "inclined_velocity_sign_up_rules",
]
