"""
physics/domain/dynamics_laws.py

STATUS: EXTENDED in prototype_v3 (v2 functions carried over PLUS new flat-frame
families and v2 shortcut removals).

What is CARRIED OVER from v2 unchanged:
  - weight_magnitude_laws (w = m·g)
  - weight_y_laws (wy = -m·g)
  - friction_scalar_laws (f = μ·n + inverses)
  - newton_axis_laws

What is NEW in v3:
  - force_decomposition_rules(i, start, end, body) — 6-variant indexed
    decomposition F<i>, th_F<i> ↔ fx<i>, fy<i>
  - collinear_force_sum_rules(force_indices, start, end, body, has_friction)
    — dynamic x-axis sum, takes the friction term via signed fx_friction
  - flat_fy_force_sum_rules(force_indices, start, end, body) — dynamic
    y-axis sum on flat surface (replaces v2 horizontal_rough_surface_constraints)
  - flat_fy_equilibrium_rules(start, end, body) — fny = 0 on contact, no
    inclined_plane, no vertical_motion
  - flat_newton_y_rules(start, end, body) — fny = m·ay (reserved, gated by
    future vertical_motion tag)
  - flat_fx_friction_moving_right_rules / flat_fx_friction_moving_left_rules
    — signed fx_friction = ±f, gated by motion-direction tag

What is REMOVED from the v2 port:
  - horizontal_rough_surface_constraints (the entire function)
  - rough_surface.constraint_normal_horizontal family (n = w shortcut —
    physically wrong when external vertical forces act on the body)
  - rough_surface.constraint_horizontal_net_force family (fnx = fx − f
    shortcut — silently bakes in moving_right convention; wrong for
    moving_left)

See ARCHITECTURE.md §`dynamics_laws.py — force decomposition and summation`
for the full spec, and §RQ-4 for the rationale of replacing v2 shortcuts
with the flat.* family pattern (mirror of OD-3 inclined_plane.* perp/slope
axis treatment).

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
  (rule_models.py no longer exists in physics/domain/)
"""
