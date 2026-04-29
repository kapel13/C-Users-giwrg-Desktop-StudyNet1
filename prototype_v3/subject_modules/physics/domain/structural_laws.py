"""
physics/domain/structural_laws.py

STATUS: REWRITTEN in prototype_v3 (unifies v2's split between
`linking_laws.py` and `structural_laws.py`).

v2 split this functionality across two modules with overlapping
`structural.*` family naming:
  - linking_laws.py had state↔segment composition (structural.state_segment_link_x/_y)
    and constant_segment_quantity_linking_rules
  - structural_laws.py had multi-segment composition (structural.segment_dt_composition,
    structural.segment_dx_composition, structural.segment_dy_composition)

v3 unifies them under one module with a clear ownership rule («within-body
position/displacement composition») and a single canonical family naming
scheme:

What is in v3:
  - structural.x_composition: all-pairs state↔segment for x
    (dx_ij = x_j − x_i with 3 variants per pair)
  - structural.y_composition: all-pairs state↔segment for y
    (dy_ij = y_j − y_i with 3 variants per pair)
  - structural.segment_composition: multi-segment additive composition
    (dt, dx, dy, ds — single family covering all four additive segment
    quantities; ds gated per-span by `inclined_plane` tag presence)
  - constant_segment_quantity_linking_rules(qty, family, segments, body)
    — generic helper for cross-segment shared-quantity linking; v3
    callers pass family="kinematics.constant_acceleration_link_x" or
    "_link_s" depending on flat/inclined frame partitioning (IBD-2 Case 3)

Family rename map (v2 → v3):
  structural.state_segment_link_x         → structural.x_composition
  structural.state_segment_link_y         → structural.y_composition
  structural.segment_dt_composition,
  structural.segment_dx_composition,    → structural.segment_composition
  structural.segment_dy_composition       (single family, all axes)

See ARCHITECTURE.md §`structural_laws.py — within-body position/displacement
composition` for the full spec, including:
  - Why all-pairs state↔segment (not just consecutive) — preserves the
    student-natural derivation dx_AC = x_C − x_A in one step
  - Why ds is gated per-span — ds exists only on `inclined_plane`
    segments; spanning rule must check every intermediate segment
  - Per-frame partitioning of constant_acceleration_shared linking
    (flat → ax, inclined → as; never cross-frame)

The reserved `linking_laws.py` slot remains empty in v3.0 (see that
file's docstring) — its v2 content is here, its future content is
spring/rope coupling per the v3.y curriculum roadmap.

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
"""
