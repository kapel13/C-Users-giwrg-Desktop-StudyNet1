"""
physics/domain/derived_shortcuts.py

STATUS: REWRITTEN in prototype_v3 (v2 content fully replaced).

What is REMOVED from v2:
  - projectile_same_level_shortcuts(body) — emitted dt|p0|p2|b{body} =
    2·vy|p0|b{body} / g with hardcoded p0/p2 phase names. Dropped
    because (a) hardcoded phase names are incompatible with v3's
    semantic phase naming (e.g. "launch_0", "impact_2"), (b) it is a
    monolithic shortcut combining apex symmetry + kinematic chain +
    same-level constraint (violates atomic-decomposition principle
    RQ-5), and (c) v3 reaches the same answer through the explicit
    chain APEX event → vy_apex = 0 → kinematic chain → SAME_LEVEL
    event → kinematic chain over full trajectory.

What is NEW in v3:
  - 2D velocity magnitude identity (family
    `kinematics.velocity_magnitude_2d`):
      vx, vy → vm  (vm = sqrt(vx² + vy²),  always ≥ 0)
    Forward only. The inverse direction (vm, vx → vy) is sign-ambiguous
    and is NOT emitted; signed vy comes from the kinematic chain
    (vy_end = vy_start + ay·dt) at non-launch phases, from
    projectile_launch_decomposition_rules at launch, or from the
    GROUND_IMPACT signed fallback (events.py).

What is NOT here:
  - Slope-frame vm ↔ vs bridge → lives in inclined_plane_laws.py under
    `inclined_plane.velocity_magnitude_definition` + `velocity_sign_down`
    + `velocity_sign_up`.
  - Force magnitude ↔ component bridges → live in dynamics_laws.py under
    `force_decomposition_rules` (per-force-index 6-variant set).
  - Square-of-velocity identity (vm² = vx² + vy²) without sqrt → not
    emitted, redundant with the magnitude rule.

See ARCHITECTURE.md §`derived_shortcuts.py — scalar↔vector identities at
a phase` and §RQ-5 (atomic decomposition) for the full rationale.

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
"""
