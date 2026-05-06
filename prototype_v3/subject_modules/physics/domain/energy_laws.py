"""Energy laws — Ek, Ug, Em definitions + work + conservation (NEW in v3).

Per ARCHITECTURE.md §"energy_laws.py" + §RQ-5 (atomic decomposition,
no shortcuts) + §PS-1 (cross-checks vs RQ-4 / OD-3).

12 generators, 12 rule families, all under `energy.*`:

  energy_kinetic_definition_rules            — 3 variants per phase
  energy_gravitational_pe_definition_rules   — 4 variants per phase
  energy_mechanical_definition_rules         — 3 variants per phase
  energy_mechanical_conservation_rules       — all-pairs × 2 in run
  energy_work_energy_theorem_rules           — 3 variants per segment
  energy_work_gravity_rules                  — 9 variants (5 absolute + 4 dy-direct)
  energy_work_friction_flat_rules            — 3 variants (gated by moving_*)
  energy_work_friction_inclined_rules        — 3 variants (gated by sliding_*)
  energy_work_external_force_flat_rules      — 3 variants per index (flat, dy=0)
  energy_work_external_force_inclined_rules  — 3 variants per index (slope, dn=0)
  energy_work_applied_sum_rules              — variable arity (0 → empty,
                                              1 → identity, 2+ → sum)
  energy_work_net_sum_rules                  — variable arity (W_gravity always +
                                              W_friction conditional + Σ W_Fi)

RQ-5 atomic decomposition: no monolithic `Em = ½·m·vm² + m·g·y` family,
no `Ek = ½·m·vy²` shortcut. The BFS chains atomic rules through bridge
families (`vm² = vx² + vy²` in derived_shortcuts.py, `dy = y_end - y_start`
in structural_laws.py, `vm = sqrt(vs²)` in inclined_plane_laws.py).

Gating logic (which families fire on which segments) lives in
`skill_rules.py` (PR-12) — this module emits unconditionally when called.

`safe_div` and the closure factories live in `shared_kernel/domain/`.
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain import (
    DIVISION_ZERO_GUARD,
    RuleSkipped,
    RuleVariant,
    make_unsigned_solve_fn,
    make_unsigned_sum_fn,
    safe_div,
)
from prototype_v3.subject_modules.physics.domain.quantities import (
    body_constant,
    gravitational_pe,
    gravity,
    incline_ds,
    incline_fs,
    incline_fs_friction,
    kinetic_energy,
    mechanical_energy,
    segment,
    state,
    work_applied,
    work_external,
    work_friction,
    work_gravity,
    work_net,
)


# ======================================================================
# energy_kinetic_definition_rules — 3 variants per phase (Ek = ½·m·vm²)
# ======================================================================
def energy_kinetic_definition_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """`Ek = ½·m·vm²` per phase, with two inverses.

    RQ-5: SINGLE canonical kinetic-energy definition. No `Ek = ½·m·vy²`
    shortcut — kinetic energy goes through `vm`, linked to components
    via bridge families.
    """
    Ek_ref = kinetic_energy(phase, body)
    m_ref = body_constant("m", body)
    vm_ref = state("vm", phase, body)
    fam = "energy.kinetic_definition"
    suffix = f"{phase}::b{body}"

    def _vm_from_ek_m(*, Ek: float, m: float) -> float:
        if Ek < 0:
            raise RuleSkipped(f"Ek={Ek} < 0; kinetic energy is non-negative")
        if abs(m) < DIVISION_ZERO_GUARD:
            raise RuleSkipped("division by zero (mass≈0)")
        return (2.0 * Ek / m) ** 0.5

    def _m_from_ek_vm(*, Ek: float, vm: float) -> float:
        if abs(vm) < DIVISION_ZERO_GUARD:
            raise RuleSkipped("division by zero (vm≈0)")
        return 2.0 * Ek / (vm * vm)

    return (
        RuleVariant(
            id=f"{fam}::Ek::{suffix}",
            family=fam,
            needs=(m_ref, vm_ref),
            input_names=("m", "vm"),
            produces=Ek_ref,
            formula_text=f"{Ek_ref.render()} = ½·{m_ref.render()}·{vm_ref.render()}²",
            compute_fn=lambda *, m, vm: 0.5 * m * vm * vm,
        ),
        RuleVariant(
            id=f"{fam}::vm::{suffix}",
            family=fam,
            needs=(Ek_ref, m_ref),
            input_names=("Ek", "m"),
            produces=vm_ref,
            formula_text=f"{vm_ref.render()} = √(2·{Ek_ref.render()}/{m_ref.render()})",
            compute_fn=_vm_from_ek_m,
        ),
        RuleVariant(
            id=f"{fam}::m::{suffix}",
            family=fam,
            needs=(Ek_ref, vm_ref),
            input_names=("Ek", "vm"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = 2·{Ek_ref.render()}/{vm_ref.render()}²",
            compute_fn=_m_from_ek_vm,
        ),
    )


# ======================================================================
# energy_gravitational_pe_definition_rules — 4 variants (Ug = m·g·y)
# ======================================================================
def energy_gravitational_pe_definition_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """`Ug = m·g·y` per phase, with three inverses (m, g, y).

    Ug is signed (depends on origin choice for y); the LLM extracts y
    values at each phase using the stated reference level.
    """
    Ug_ref = gravitational_pe(phase, body)
    m_ref = body_constant("m", body)
    g_ref = gravity()
    y_ref = state("y", phase, body)
    fam = "energy.gravitational_pe_definition"
    suffix = f"{phase}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::Ug::{suffix}",
            family=fam,
            needs=(m_ref, g_ref, y_ref),
            input_names=("m", "g", "y"),
            produces=Ug_ref,
            formula_text=f"{Ug_ref.render()} = {m_ref.render()}·{g_ref.render()}·{y_ref.render()}",
            compute_fn=lambda *, m, g, y: m * g * y,
        ),
        RuleVariant(
            id=f"{fam}::m::{suffix}",
            family=fam,
            needs=(Ug_ref, g_ref, y_ref),
            input_names=("Ug", "g", "y"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = {Ug_ref.render()}/({g_ref.render()}·{y_ref.render()})",
            compute_fn=lambda *, Ug, g, y: safe_div(Ug, g * y),
        ),
        RuleVariant(
            id=f"{fam}::g::{suffix}",
            family=fam,
            needs=(Ug_ref, m_ref, y_ref),
            input_names=("Ug", "m", "y"),
            produces=g_ref,
            formula_text=f"{g_ref.render()} = {Ug_ref.render()}/({m_ref.render()}·{y_ref.render()})",
            compute_fn=lambda *, Ug, m, y: safe_div(Ug, m * y),
        ),
        RuleVariant(
            id=f"{fam}::y::{suffix}",
            family=fam,
            needs=(Ug_ref, m_ref, g_ref),
            input_names=("Ug", "m", "g"),
            produces=y_ref,
            formula_text=f"{y_ref.render()} = {Ug_ref.render()}/({m_ref.render()}·{g_ref.render()})",
            compute_fn=lambda *, Ug, m, g: safe_div(Ug, m * g),
        ),
    )


# ======================================================================
# energy_mechanical_definition_rules — 3 variants (Em = Ek + Ug)
# ======================================================================
def energy_mechanical_definition_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """`Em = Ek + Ug` per phase, with two inverses.

    RQ-5: this rule references Ek and Ug as quantities, NOT their
    constituent inputs (m, vm, g, y). The chain to those primitives goes
    through `energy.kinetic_definition` and `energy.gravitational_pe_definition`.
    """
    Em_ref = mechanical_energy(phase, body)
    Ek_ref = kinetic_energy(phase, body)
    Ug_ref = gravitational_pe(phase, body)
    fam = "energy.mechanical_definition"
    suffix = f"{phase}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::Em::{suffix}",
            family=fam,
            needs=(Ek_ref, Ug_ref),
            input_names=("Ek", "Ug"),
            produces=Em_ref,
            formula_text=f"{Em_ref.render()} = {Ek_ref.render()} + {Ug_ref.render()}",
            compute_fn=lambda *, Ek, Ug: Ek + Ug,
        ),
        RuleVariant(
            id=f"{fam}::Ek::{suffix}",
            family=fam,
            needs=(Em_ref, Ug_ref),
            input_names=("Em", "Ug"),
            produces=Ek_ref,
            formula_text=f"{Ek_ref.render()} = {Em_ref.render()} - {Ug_ref.render()}",
            compute_fn=lambda *, Em, Ug: Em - Ug,
        ),
        RuleVariant(
            id=f"{fam}::Ug::{suffix}",
            family=fam,
            needs=(Em_ref, Ek_ref),
            input_names=("Em", "Ek"),
            produces=Ug_ref,
            formula_text=f"{Ug_ref.render()} = {Em_ref.render()} - {Ek_ref.render()}",
            compute_fn=lambda *, Em, Ek: Em - Ek,
        ),
    )


# ======================================================================
# energy_mechanical_conservation_rules — all-pairs × 2 variants
# ======================================================================
def energy_mechanical_conservation_rules(phases: tuple[str, ...], body: int) -> tuple[RuleVariant, ...]:
    """`Em_i = Em_j` for all pairs (i < j) within a conservative run.

    Caller (`skill_rules.all_physics_rules`, PR-12) passes only phases
    that are part of a single contiguous conservative run. PR-10 emits
    all-pairs equality rules for the supplied list.

    Edge case: < 2 phases ⇒ no pairs ⇒ empty tuple.
    """
    fam = "energy.mechanical_conservation"
    rules: list[RuleVariant] = []
    n = len(phases)
    for i in range(n):
        Em_i = mechanical_energy(phases[i], body)
        for j in range(i + 1, n):
            Em_j = mechanical_energy(phases[j], body)
            rules.append(
                RuleVariant(
                    id=f"{fam}::Em_{phases[i]}_to_{phases[j]}::b{body}",
                    family=fam,
                    needs=(Em_i,),
                    input_names=("Em",),
                    produces=Em_j,
                    formula_text=f"{Em_j.render()} = {Em_i.render()}",
                    compute_fn=lambda *, Em: Em,
                )
            )
            rules.append(
                RuleVariant(
                    id=f"{fam}::Em_{phases[j]}_to_{phases[i]}::b{body}",
                    family=fam,
                    needs=(Em_j,),
                    input_names=("Em",),
                    produces=Em_i,
                    formula_text=f"{Em_i.render()} = {Em_j.render()}",
                    compute_fn=lambda *, Em: Em,
                )
            )
    return tuple(rules)


# ======================================================================
# energy_work_energy_theorem_rules — 3 variants (W_net = ΔEk)
# ======================================================================
def energy_work_energy_theorem_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """`W_net = Ek_end − Ek_start`. Always valid (any segment, any forces)."""
    Ek_start = kinetic_energy(start, body)
    Ek_end = kinetic_energy(end, body)
    Wnet_ref = work_net(start, end, body)
    fam = "energy.work_energy_theorem"
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::Ek_end::{suffix}",
            family=fam,
            needs=(Ek_start, Wnet_ref),
            input_names=("Ek_start", "W_net"),
            produces=Ek_end,
            formula_text=f"{Ek_end.render()} = {Ek_start.render()} + {Wnet_ref.render()}",
            compute_fn=lambda *, Ek_start, W_net: Ek_start + W_net,
        ),
        RuleVariant(
            id=f"{fam}::Ek_start::{suffix}",
            family=fam,
            needs=(Ek_end, Wnet_ref),
            input_names=("Ek_end", "W_net"),
            produces=Ek_start,
            formula_text=f"{Ek_start.render()} = {Ek_end.render()} - {Wnet_ref.render()}",
            compute_fn=lambda *, Ek_end, W_net: Ek_end - W_net,
        ),
        RuleVariant(
            id=f"{fam}::W_net::{suffix}",
            family=fam,
            needs=(Ek_start, Ek_end),
            input_names=("Ek_start", "Ek_end"),
            produces=Wnet_ref,
            formula_text=f"{Wnet_ref.render()} = {Ek_end.render()} - {Ek_start.render()}",
            compute_fn=lambda *, Ek_start, Ek_end: Ek_end - Ek_start,
        ),
    )


# ======================================================================
# energy_work_gravity_rules — 9 variants (5 absolute + 4 dy-direct)
# ======================================================================
def energy_work_gravity_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """`W_gravity = m·g·(y_start − y_end) = -m·g·dy`.

    Both forms emitted for BFS reachability flexibility. Algebraically
    equivalent (since dy = y_end − y_start). dy-direct form is critical
    on inclined segments where absolute heights aren't always available.
    """
    Wg_ref = work_gravity(start, end, body)
    m_ref = body_constant("m", body)
    g_ref = gravity()
    y_start = state("y", start, body)
    y_end = state("y", end, body)
    dy_ref = segment("dy", start, end, body)
    fam = "energy.work_gravity"
    suffix = f"{start}::{end}::b{body}"

    abs_rules = (
        RuleVariant(
            id=f"{fam}::W_gravity_abs::{suffix}",
            family=fam,
            needs=(m_ref, g_ref, y_start, y_end),
            input_names=("m", "g", "y_start", "y_end"),
            produces=Wg_ref,
            formula_text=(
                f"{Wg_ref.render()} = {m_ref.render()}·{g_ref.render()}·"
                f"({y_start.render()} − {y_end.render()})"
            ),
            compute_fn=lambda *, m, g, y_start, y_end: m * g * (y_start - y_end),
        ),
        RuleVariant(
            id=f"{fam}::m_abs::{suffix}",
            family=fam,
            needs=(Wg_ref, g_ref, y_start, y_end),
            input_names=("W_gravity", "g", "y_start", "y_end"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = {Wg_ref.render()}/({g_ref.render()}·(y_start − y_end))",
            compute_fn=lambda *, W_gravity, g, y_start, y_end: safe_div(W_gravity, g * (y_start - y_end)),
        ),
        RuleVariant(
            id=f"{fam}::g_abs::{suffix}",
            family=fam,
            needs=(Wg_ref, m_ref, y_start, y_end),
            input_names=("W_gravity", "m", "y_start", "y_end"),
            produces=g_ref,
            formula_text=f"{g_ref.render()} = {Wg_ref.render()}/({m_ref.render()}·(y_start − y_end))",
            compute_fn=lambda *, W_gravity, m, y_start, y_end: safe_div(W_gravity, m * (y_start - y_end)),
        ),
        RuleVariant(
            id=f"{fam}::y_start_abs::{suffix}",
            family=fam,
            needs=(Wg_ref, m_ref, g_ref, y_end),
            input_names=("W_gravity", "m", "g", "y_end"),
            produces=y_start,
            formula_text=f"{y_start.render()} = {Wg_ref.render()}/({m_ref.render()}·{g_ref.render()}) + y_end",
            compute_fn=lambda *, W_gravity, m, g, y_end: safe_div(W_gravity, m * g) + y_end,
        ),
        RuleVariant(
            id=f"{fam}::y_end_abs::{suffix}",
            family=fam,
            needs=(Wg_ref, m_ref, g_ref, y_start),
            input_names=("W_gravity", "m", "g", "y_start"),
            produces=y_end,
            formula_text=f"{y_end.render()} = y_start − {Wg_ref.render()}/({m_ref.render()}·{g_ref.render()})",
            compute_fn=lambda *, W_gravity, m, g, y_start: y_start - safe_div(W_gravity, m * g),
        ),
    )

    dy_rules = (
        RuleVariant(
            id=f"{fam}::W_gravity_dy::{suffix}",
            family=fam,
            needs=(m_ref, g_ref, dy_ref),
            input_names=("m", "g", "dy"),
            produces=Wg_ref,
            formula_text=f"{Wg_ref.render()} = -{m_ref.render()}·{g_ref.render()}·{dy_ref.render()}",
            compute_fn=lambda *, m, g, dy: -m * g * dy,
        ),
        RuleVariant(
            id=f"{fam}::m_dy::{suffix}",
            family=fam,
            needs=(Wg_ref, g_ref, dy_ref),
            input_names=("W_gravity", "g", "dy"),
            produces=m_ref,
            formula_text=f"{m_ref.render()} = -{Wg_ref.render()}/({g_ref.render()}·{dy_ref.render()})",
            compute_fn=lambda *, W_gravity, g, dy: safe_div(-W_gravity, g * dy),
        ),
        RuleVariant(
            id=f"{fam}::g_dy::{suffix}",
            family=fam,
            needs=(Wg_ref, m_ref, dy_ref),
            input_names=("W_gravity", "m", "dy"),
            produces=g_ref,
            formula_text=f"{g_ref.render()} = -{Wg_ref.render()}/({m_ref.render()}·{dy_ref.render()})",
            compute_fn=lambda *, W_gravity, m, dy: safe_div(-W_gravity, m * dy),
        ),
        RuleVariant(
            id=f"{fam}::dy_dy::{suffix}",
            family=fam,
            needs=(Wg_ref, m_ref, g_ref),
            input_names=("W_gravity", "m", "g"),
            produces=dy_ref,
            formula_text=f"{dy_ref.render()} = -{Wg_ref.render()}/({m_ref.render()}·{g_ref.render()})",
            compute_fn=lambda *, W_gravity, m, g: safe_div(-W_gravity, m * g),
        ),
    )

    return abs_rules + dy_rules


# ======================================================================
# energy_work_friction_flat_rules — 3 variants (W_friction = fx_friction · dx)
# ======================================================================
def energy_work_friction_flat_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Flat-frame friction work — uses signed `fx_friction`. Sign cancels
    automatically: moving_right (fx_friction<0, dx>0) and moving_left
    (fx_friction>0, dx<0) both yield W_friction<0 (dissipative)."""
    Wfric_ref = work_friction(start, end, body)
    fx_friction_ref = segment("fx_friction", start, end, body)
    dx_ref = segment("dx", start, end, body)
    fam = "energy.work_friction_flat"
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::W_friction::{suffix}",
            family=fam,
            needs=(fx_friction_ref, dx_ref),
            input_names=("fx_friction", "dx"),
            produces=Wfric_ref,
            formula_text=f"{Wfric_ref.render()} = {fx_friction_ref.render()}·{dx_ref.render()}",
            compute_fn=lambda *, fx_friction, dx: fx_friction * dx,
        ),
        RuleVariant(
            id=f"{fam}::dx::{suffix}",
            family=fam,
            needs=(Wfric_ref, fx_friction_ref),
            input_names=("W_friction", "fx_friction"),
            produces=dx_ref,
            formula_text=f"{dx_ref.render()} = {Wfric_ref.render()}/{fx_friction_ref.render()}",
            compute_fn=lambda *, W_friction, fx_friction: safe_div(W_friction, fx_friction),
        ),
        RuleVariant(
            id=f"{fam}::fx_friction::{suffix}",
            family=fam,
            needs=(Wfric_ref, dx_ref),
            input_names=("W_friction", "dx"),
            produces=fx_friction_ref,
            formula_text=f"{fx_friction_ref.render()} = {Wfric_ref.render()}/{dx_ref.render()}",
            compute_fn=lambda *, W_friction, dx: safe_div(W_friction, dx),
        ),
    )


# ======================================================================
# energy_work_friction_inclined_rules — 3 variants (W_friction = fs_friction · ds)
# ======================================================================
def energy_work_friction_inclined_rules(start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Slope-frame friction work — exact parallel of flat case in slope frame."""
    Wfric_ref = work_friction(start, end, body)
    fs_friction_ref = incline_fs_friction(start, end, body)
    ds_ref = incline_ds(start, end, body)
    fam = "energy.work_friction_inclined"
    suffix = f"{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::W_friction::{suffix}",
            family=fam,
            needs=(fs_friction_ref, ds_ref),
            input_names=("fs_friction", "ds"),
            produces=Wfric_ref,
            formula_text=f"{Wfric_ref.render()} = {fs_friction_ref.render()}·{ds_ref.render()}",
            compute_fn=lambda *, fs_friction, ds: fs_friction * ds,
        ),
        RuleVariant(
            id=f"{fam}::ds::{suffix}",
            family=fam,
            needs=(Wfric_ref, fs_friction_ref),
            input_names=("W_friction", "fs_friction"),
            produces=ds_ref,
            formula_text=f"{ds_ref.render()} = {Wfric_ref.render()}/{fs_friction_ref.render()}",
            compute_fn=lambda *, W_friction, fs_friction: safe_div(W_friction, fs_friction),
        ),
        RuleVariant(
            id=f"{fam}::fs_friction::{suffix}",
            family=fam,
            needs=(Wfric_ref, ds_ref),
            input_names=("W_friction", "ds"),
            produces=fs_friction_ref,
            formula_text=f"{fs_friction_ref.render()} = {Wfric_ref.render()}/{ds_ref.render()}",
            compute_fn=lambda *, W_friction, ds: safe_div(W_friction, ds),
        ),
    )


# ======================================================================
# energy_work_external_force_flat_rules — W_Fi = fxi · dx (flat, dy=0)
# ======================================================================
def energy_work_external_force_flat_rules(i: int, start: str, end: str, body: int) -> tuple[RuleVariant, ...]:
    """Per indexed force, flat segment. Body constrained to surface ⇒ dy=0,
    so 2D work integral collapses to fxi·dx."""
    WFi_ref = work_external(i, start, end, body)
    fxi_ref = segment(f"fx{i}", start, end, body)
    dx_ref = segment("dx", start, end, body)
    fam = "energy.work_external_force_flat"
    suffix = f"F{i}::{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::W_F::{suffix}",
            family=fam,
            needs=(fxi_ref, dx_ref),
            input_names=("fx", "dx"),
            produces=WFi_ref,
            formula_text=f"{WFi_ref.render()} = {fxi_ref.render()}·{dx_ref.render()}",
            compute_fn=lambda *, fx, dx: fx * dx,
        ),
        RuleVariant(
            id=f"{fam}::dx::{suffix}",
            family=fam,
            needs=(WFi_ref, fxi_ref),
            input_names=("W_F", "fx"),
            produces=dx_ref,
            formula_text=f"{dx_ref.render()} = {WFi_ref.render()}/{fxi_ref.render()}",
            compute_fn=lambda *, W_F, fx: safe_div(W_F, fx),
        ),
        RuleVariant(
            id=f"{fam}::fx::{suffix}",
            family=fam,
            needs=(WFi_ref, dx_ref),
            input_names=("W_F", "dx"),
            produces=fxi_ref,
            formula_text=f"{fxi_ref.render()} = {WFi_ref.render()}/{dx_ref.render()}",
            compute_fn=lambda *, W_F, dx: safe_div(W_F, dx),
        ),
    )


# ======================================================================
# energy_work_external_force_inclined_rules — W_Fi = fsi · ds (slope, dn=0)
# ======================================================================
def energy_work_external_force_inclined_rules(
    i: int, start: str, end: str, body: int
) -> tuple[RuleVariant, ...]:
    """Per indexed force, inclined segment. Body constrained to surface ⇒
    dn=0 (perp_equilibrium), so work integral collapses to fsi·ds."""
    WFi_ref = work_external(i, start, end, body)
    fsi_ref = incline_fs(i, start, end, body)
    ds_ref = incline_ds(start, end, body)
    fam = "energy.work_external_force_inclined"
    suffix = f"F{i}::{start}::{end}::b{body}"

    return (
        RuleVariant(
            id=f"{fam}::W_F::{suffix}",
            family=fam,
            needs=(fsi_ref, ds_ref),
            input_names=("fs", "ds"),
            produces=WFi_ref,
            formula_text=f"{WFi_ref.render()} = {fsi_ref.render()}·{ds_ref.render()}",
            compute_fn=lambda *, fs, ds: fs * ds,
        ),
        RuleVariant(
            id=f"{fam}::ds::{suffix}",
            family=fam,
            needs=(WFi_ref, fsi_ref),
            input_names=("W_F", "fs"),
            produces=ds_ref,
            formula_text=f"{ds_ref.render()} = {WFi_ref.render()}/{fsi_ref.render()}",
            compute_fn=lambda *, W_F, fs: safe_div(W_F, fs),
        ),
        RuleVariant(
            id=f"{fam}::fs::{suffix}",
            family=fam,
            needs=(WFi_ref, ds_ref),
            input_names=("W_F", "ds"),
            produces=fsi_ref,
            formula_text=f"{fsi_ref.render()} = {WFi_ref.render()}/{ds_ref.render()}",
            compute_fn=lambda *, W_F, ds: safe_div(W_F, ds),
        ),
    )


# ======================================================================
# energy_work_applied_sum_rules — W_applied = Σ W_Fi (variable arity)
# ======================================================================
def energy_work_applied_sum_rules(
    start: str,
    end: str,
    body: int,
    force_indices: tuple[int, ...],
) -> tuple[RuleVariant, ...]:
    """Sum of works of indexed external forces (NOT W_gravity / W_friction).

    K=0 ⇒ () empty (rule NOT emitted; W_applied undefined / trivially 0
    per spec line 1535 — emitting would create dead state).
    K=1 ⇒ identity W_applied = W_F1 + reverse (LLM may output W_applied
    as goal even with single force).
    K≥2 ⇒ forward Σ + K solve-for-each inverses.
    """
    if not force_indices:
        return ()

    Wapp_ref = work_applied(start, end, body)
    fam = "energy.work_applied_sum"
    arity_tag = f"K{len(force_indices)}"
    suffix = f"{arity_tag}::{start}::{end}::b{body}"

    sorted_indices = sorted(force_indices)
    terms = [(f"W_F{i}", work_external(i, start, end, body)) for i in sorted_indices]
    term_names = tuple(name for name, _ in terms)
    term_refs = tuple(ref for _, ref in terms)
    rendered_sum = " + ".join(ref.render() for ref in term_refs)

    rules: list[RuleVariant] = [
        RuleVariant(
            id=f"{fam}::W_applied::{suffix}",
            family=fam,
            needs=term_refs,
            input_names=term_names,
            produces=Wapp_ref,
            formula_text=f"{Wapp_ref.render()} = {rendered_sum}",
            compute_fn=make_unsigned_sum_fn(term_names),
        )
    ]

    for target_name, target_ref in terms:
        other_terms = tuple((n, r) for n, r in terms if n != target_name)
        other_names = tuple(n for n, _ in other_terms)
        other_refs = tuple(r for _, r in other_terms)
        rendered_others = " - " + " - ".join(r.render() for r in other_refs) if other_refs else ""
        rules.append(
            RuleVariant(
                id=f"{fam}::solve_{target_name}_{suffix}",
                family=fam,
                needs=(Wapp_ref, *other_refs),
                input_names=("W_applied", *other_names),
                produces=target_ref,
                formula_text=f"{target_ref.render()} = {Wapp_ref.render()}{rendered_others}",
                compute_fn=make_unsigned_solve_fn("W_applied", other_names),
            )
        )

    return tuple(rules)


# ======================================================================
# energy_work_net_sum_rules — W_net = W_gravity + W_friction(?) + Σ W_Fi
# ======================================================================
def energy_work_net_sum_rules(
    start: str,
    end: str,
    body: int,
    *,
    has_friction: bool,
    force_indices: tuple[int, ...],
) -> tuple[RuleVariant, ...]:
    """Total work on body. W_gravity always present; W_friction conditional;
    W_Fi dynamic per index. All terms enter with +1 coefficient."""
    Wnet_ref = work_net(start, end, body)
    fam = "energy.work_net_sum"
    arity_tag = f"K{len(force_indices)}" + ("_friction" if has_friction else "")
    suffix = f"{arity_tag}::{start}::{end}::b{body}"

    terms: list[tuple[str, object]] = [
        ("W_gravity", work_gravity(start, end, body)),
    ]
    if has_friction:
        terms.append(("W_friction", work_friction(start, end, body)))
    for i in sorted(force_indices):
        terms.append((f"W_F{i}", work_external(i, start, end, body)))

    term_names = tuple(name for name, _ in terms)
    term_refs = tuple(ref for _, ref in terms)
    rendered_sum = " + ".join(ref.render() for ref in term_refs)  # type: ignore[attr-defined]

    rules: list[RuleVariant] = [
        RuleVariant(
            id=f"{fam}::W_net::{suffix}",
            family=fam,
            needs=term_refs,  # type: ignore[arg-type]
            input_names=term_names,
            produces=Wnet_ref,
            formula_text=f"{Wnet_ref.render()} = {rendered_sum}",
            compute_fn=make_unsigned_sum_fn(term_names),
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
                needs=(Wnet_ref, *other_refs),  # type: ignore[arg-type]
                input_names=("W_net", *other_names),
                produces=target_ref,  # type: ignore[arg-type]
                formula_text=f"{target_ref.render()} = {Wnet_ref.render()}{rendered_others}",  # type: ignore[attr-defined]
                compute_fn=make_unsigned_solve_fn("W_net", other_names),
            )
        )

    return tuple(rules)


__all__ = [
    "energy_gravitational_pe_definition_rules",
    "energy_kinetic_definition_rules",
    "energy_mechanical_conservation_rules",
    "energy_mechanical_definition_rules",
    "energy_work_applied_sum_rules",
    "energy_work_energy_theorem_rules",
    "energy_work_external_force_flat_rules",
    "energy_work_external_force_inclined_rules",
    "energy_work_friction_flat_rules",
    "energy_work_friction_inclined_rules",
    "energy_work_gravity_rules",
    "energy_work_net_sum_rules",
]
