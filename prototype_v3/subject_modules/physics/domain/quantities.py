"""Helpers for building scoped physics quantities.

Per pr-details PR-06 §2–3 + ARCHITECTURE.md §"Core Data Structures"
+ §"inclined_plane_laws.py" + §"energy_laws.py".

Every helper is a thin wrapper around `QuantityRef(...)` that pins the
correct name + scope kind. Centralizing the helpers protects the
codebase from spelling drift (e.g. `Ek` vs `E_k`) and makes future
renames a single-file change.

Three categories:
  1. Core builders (gravity / global_quantity / body_constant / state /
     segment) — the four scope kinds of QuantityRef.
  2. Energy / work helpers — `Ek`, `Ug`, `Em` (state); `W_gravity`,
     `W_friction`, `W_F<i>`, `W_applied`, `W_net` (segment).
  3. Slope / inclined-frame helpers — `phi`, `vs`, `as`, `ds`, `gs`,
     `gn`, `fns`, `fnn`, `fs_friction`, `an_perp`, plus indexed
     `fs<i>` / `fn<i>` per-force decomposition components.
  4. Flat-frame extensions — signed `fx_friction`.

Symbol convention (per ARCHITECTURE.md §"dynamics_laws.py — Symbol
convention for forces"):
  - F<i>, fx<i>, fy<i>, fs<i>, fn<i>, th_F<i> are ALL indexed (no
    bare F, fx, fy); the singular unindexed `fx` does not exist in v3.
  - `fnx`, `fny`, `fns`, `fnn` are net force components (full balance,
    include the signed friction term where applicable).
  - `f` is friction MAGNITUDE (positive); `fx_friction` / `fs_friction`
    are signed components.

Angle units (IBD-3): all angle quantities (`th`, `th_F<i>`, `phi`)
are stored in DEGREES. Conversions live in `physics/domain/_trig.py`.
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain import QuantityRef


# ----------------------------------------------------------------------
# Core builders — the four QuantityRef scope kinds
# ----------------------------------------------------------------------
def gravity() -> QuantityRef:
    """Global gravity quantity `g`."""
    return QuantityRef(name="g")


def global_quantity(name: str) -> QuantityRef:
    """Generic global quantity (no body / phase / end_phase)."""
    return QuantityRef(name=name)


def body_constant(name: str, body: int) -> QuantityRef:
    """Body-scoped constant such as `m|b1` or `mu|b1`."""
    return QuantityRef(name=name, body=body)


def state(name: str, phase: str, body: int) -> QuantityRef:
    """State-scoped quantity at a single phase: `name|phase|b<body>`."""
    return QuantityRef(name=name, phase=phase, body=body)


def segment(name: str, start_phase: str, end_phase: str, body: int) -> QuantityRef:
    """Segment-scoped quantity over a phase pair: `name|start|end|b<body>`."""
    return QuantityRef(name=name, phase=start_phase, end_phase=end_phase, body=body)


# ----------------------------------------------------------------------
# Energy state quantities
# ----------------------------------------------------------------------
def kinetic_energy(phase: str, body: int) -> QuantityRef:
    """Ek (kinetic energy) at a phase."""
    return state("Ek", phase, body)


def gravitational_pe(phase: str, body: int) -> QuantityRef:
    """Ug (gravitational potential energy) at a phase."""
    return state("Ug", phase, body)


def mechanical_energy(phase: str, body: int) -> QuantityRef:
    """Em (mechanical energy = Ek + Ug) at a phase."""
    return state("Em", phase, body)


# ----------------------------------------------------------------------
# Work segment quantities
# ----------------------------------------------------------------------
def work_gravity(start: str, end: str, body: int) -> QuantityRef:
    """W_gravity over a segment."""
    return segment("W_gravity", start, end, body)


def work_friction(start: str, end: str, body: int) -> QuantityRef:
    """W_friction over a segment (magnitude — sign follows displacement convention)."""
    return segment("W_friction", start, end, body)


def work_external(i: int, start: str, end: str, body: int) -> QuantityRef:
    """W_F<i> — work of the i-th external force over a segment."""
    return segment(f"W_F{i}", start, end, body)


def work_applied(start: str, end: str, body: int) -> QuantityRef:
    """W_applied — sum of works of all external forces (excluding gravity / friction)."""
    return segment("W_applied", start, end, body)


def work_net(start: str, end: str, body: int) -> QuantityRef:
    """W_net — sum of all works (gravity + friction + applied)."""
    return segment("W_net", start, end, body)


# ----------------------------------------------------------------------
# Slope / inclined-frame quantities
# ----------------------------------------------------------------------
def incline_angle(start: str, end: str, body: int) -> QuantityRef:
    """phi — incline-surface angle (segment scope; degrees per IBD-3)."""
    return segment("phi", start, end, body)


def incline_vs(phase: str, body: int) -> QuantityRef:
    """vs — signed slope-frame velocity (state scope, +s = down per OD-2)."""
    return state("vs", phase, body)


def incline_as(start: str, end: str, body: int) -> QuantityRef:
    """as — slope-frame acceleration (segment scope)."""
    return segment("as", start, end, body)


def incline_ds(start: str, end: str, body: int) -> QuantityRef:
    """ds — signed slope-frame displacement (segment scope, +s = down per OD-2)."""
    return segment("ds", start, end, body)


def incline_gs(start: str, end: str, body: int) -> QuantityRef:
    """gs — gravity component along slope (segment scope; gs = g·sin(phi))."""
    return segment("gs", start, end, body)


def incline_gn(start: str, end: str, body: int) -> QuantityRef:
    """gn — gravity component perpendicular to slope (gn = g·cos(phi))."""
    return segment("gn", start, end, body)


def incline_fns(start: str, end: str, body: int) -> QuantityRef:
    """fns — net slope-axis force on the body (segment scope)."""
    return segment("fns", start, end, body)


def incline_fnn(start: str, end: str, body: int) -> QuantityRef:
    """fnn — net perpendicular-axis force on the body (segment scope)."""
    return segment("fnn", start, end, body)


def incline_fs_friction(start: str, end: str, body: int) -> QuantityRef:
    """fs_friction — signed slope-frame friction component (sign from motion-direction tag)."""
    return segment("fs_friction", start, end, body)


def incline_an_perp(start: str, end: str, body: int) -> QuantityRef:
    """an_perp — perpendicular acceleration (zero on rigid surface; reserved for future)."""
    return segment("an_perp", start, end, body)


def incline_fs(i: int, start: str, end: str, body: int) -> QuantityRef:
    """fs<i> — slope-axis component of the i-th external force."""
    return segment(f"fs{i}", start, end, body)


def incline_fn(i: int, start: str, end: str, body: int) -> QuantityRef:
    """fn<i> — perpendicular-axis component of the i-th external force."""
    return segment(f"fn{i}", start, end, body)


# ----------------------------------------------------------------------
# Flat-frame extensions
# ----------------------------------------------------------------------
def flat_fx_friction(start: str, end: str, body: int) -> QuantityRef:
    """fx_friction — signed flat-frame x-axis friction component."""
    return segment("fx_friction", start, end, body)


# ----------------------------------------------------------------------
# Indexed external-force components (per force i, segment scope)
# ----------------------------------------------------------------------
def force_magnitude(i: int, start: str, end: str, body: int) -> QuantityRef:
    """F<i> — magnitude of the i-th external force (always ≥ 0 by convention)."""
    return segment(f"F{i}", start, end, body)


def force_angle(i: int, start: str, end: str, body: int) -> QuantityRef:
    """th_F<i> — angle (degrees) of the i-th external force from the +x axis."""
    return segment(f"th_F{i}", start, end, body)


def force_x(i: int, start: str, end: str, body: int) -> QuantityRef:
    """fx<i> — signed x-component of the i-th external force."""
    return segment(f"fx{i}", start, end, body)


def force_y(i: int, start: str, end: str, body: int) -> QuantityRef:
    """fy<i> — signed y-component of the i-th external force."""
    return segment(f"fy{i}", start, end, body)


# ----------------------------------------------------------------------
# Net force / normal force (segment scope, no index)
# ----------------------------------------------------------------------
def net_force_x(start: str, end: str, body: int) -> QuantityRef:
    """fnx — net x-axis force (full balance: Σ signed fxi + fx_friction on rough segments)."""
    return segment("fnx", start, end, body)


def net_force_y(start: str, end: str, body: int) -> QuantityRef:
    """fny — net y-axis force (full balance: n - w + Σ signed fyi)."""
    return segment("fny", start, end, body)


def normal_force(start: str, end: str, body: int) -> QuantityRef:
    """n — normal force magnitude (always ≥ 0 by convention)."""
    return segment("n", start, end, body)
