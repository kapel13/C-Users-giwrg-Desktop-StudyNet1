"""
physics/domain/quantities.py

STATUS: EXTENDED in prototype_v3 (v2 helpers carried over PLUS new
helpers for energy, work, slope-frame quantities, signed friction
components).

What is CARRIED OVER from v2 (existing helpers, unchanged signatures):
  - state(name, phase, body) → QuantityRef
  - segment(name, start, end, body) → QuantityRef
  - body_constant(name, body) → QuantityRef
  - global_quantity(name) → QuantityRef
  - all v2 typed helpers (e.g. `velocity_x_state(phase, body)`,
    `acceleration_x_segment(start, end, body)`, etc.)

What is NEW in v3 — energy and work (energy_laws.py spec):
  state quantities:
    kinetic_energy(phase, body)              # Ek
    gravitational_pe(phase, body)            # Ug
    mechanical_energy(phase, body)           # Em
  segment quantities:
    work_gravity(start, end, body)           # W_gravity
    work_friction(start, end, body)          # W_friction
    work_external(i, start, end, body)       # W_F<i>, indexed
    work_applied(start, end, body)           # W_applied
    work_net(start, end, body)               # W_net

What is NEW in v3 — slope-frame (inclined_plane_laws.py spec):
  segment quantities:
    incline_angle(start, end, body)          # phi
    incline_gs(start, end, body)             # gravity along slope
    incline_gn(start, end, body)             # gravity perpendicular to slope
    incline_ds(start, end, body)             # ds (signed, +s = down per OD-2)
    incline_as(start, end, body)             # as
    incline_fns(start, end, body)            # fns (net slope force)
    incline_fnn(start, end, body)            # fnn (net perpendicular force)
    incline_fs_friction(start, end, body)    # fs_friction (signed)
    incline_an_perp(start, end, body)        # an_perp
    incline_fs(i, start, end, body)          # fs<i> (slope component of force i)
    incline_fn(i, start, end, body)          # fn<i> (perp component of force i)
  state quantity:
    incline_vs(phase, body)                  # vs (signed slope velocity)

What is NEW in v3 — flat-frame extensions (dynamics_laws.py spec):
  segment quantities:
    flat_fx_friction(start, end, body)       # fx_friction (signed)

Symbol convention reminders (per ARCHITECTURE.md §`dynamics_laws.py`
"Symbol convention for forces"):
  - F<i>, fx<i>, fy<i>, th_F<i> are ALL indexed (no bare F, fx, fy);
    the singular unindexed `fx` does not exist in v3
  - `fnx`, `fny` are net force components (full balance, includes
    signed friction term where applicable)
  - `f` is friction MAGNITUDE (positive); `fx_friction` /
    `fs_friction` are signed components

Angle units convention (IBD-3): all angle quantities (`th`, `th_F<i>`,
`phi`) are stored and exchanged in DEGREES. Conversions to/from radians
happen inside compute_fn implementations via `physics/domain/_trig.py`.
Direct `math.sin/cos/...` imports inside `physics/domain/` are
forbidden and CI-guarded.

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
"""
