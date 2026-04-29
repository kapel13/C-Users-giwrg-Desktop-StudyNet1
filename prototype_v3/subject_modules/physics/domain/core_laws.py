"""
physics/domain/core_laws.py

STATUS: REWRITTEN in prototype_v3 (parametric refactor + 6-variant
decomposition extension).

Carries kinematic + trig primitives. Rule generators take explicit
`start_phase`, `end_phase`, and `body` parameters — no default phase
names, no convenience wrappers tied to scenario ids.

Public functions (v3):
  - projectile_vertical_motion_laws(start, end, body)
  - projectile_horizontal_motion_laws(start, end, body)
  - projectile_launch_decomposition_rules(launch_phase, body)
  - kinematics_1d_const_accel_core_laws(start, end, body)
  - kinematics_1d_uniform_core_laws(start, end, body)

What is NEW vs v2:
  - **Parametric helpers** `_kinematics_1d_const_accel(...)` and
    `_kinematics_1d_uniform(...)` accept (vel, acc, disp, family) name
    arguments so the inclined-plane analogues
    (`inclined_kinematics_const_accel_laws`,
    `inclined_kinematics_uniform_laws`) can reuse the same rule
    structure with slope-frame quantities (vs/as/ds). See
    inclined_plane_laws.py.
  - **Caller-supplied family**: `family` is an explicit parameter on
    the helpers — `kinematics_1d_const_accel_core_laws` passes
    `family="kinematics.const_accel"`, the inclined caller passes
    `family="inclined_plane.kinematics_const_accel"`. Per B4
    (RESOLVED): kinematics.const_accel and kinematics.uniform are
    SEPARATE families, not unified.
  - **6-variant decomposition** in `projectile_launch_decomposition_rules`:
    forward (vm, th → vx and vm, th → vy) PLUS 4 inverses (vx/vy → vm,
    vx/vy → th). v2 had only the 2 forward variants — without the
    inverses, the solver cannot recover vm or th when only components
    are given.
  - **`inverse_magnitude_vy` scope rule**: the rules that derive vy
    from vm/vx (or vice versa via the magnitude inverse) exist ONLY
    inside `projectile_launch_decomposition_rules` — i.e. the launch
    phase. At every other phase, vy must come from the kinematic
    chain (`vy_end = vy_start + ay·dt`) which is signed correctly.
    The only exception is GROUND_IMPACT, where events.py provides a
    signed fallback (`vy = -sqrt(vm² - vx²)`).

Import changes (v2 → v3):
  RuleVariant  ← shared_kernel.domain.rule_variant
  QuantityRef  ← shared_kernel.domain.quantity_ref
  trig helpers ← physics.domain._trig (sin_deg, cos_deg, etc.;
                 IBD-3 — angles are degrees at the data boundary,
                 radians inside compute_fn; CI guard
                 test_trig_imports.py forbids direct math.sin/cos)
  (rule_models.py no longer exists in physics/domain/)

See ARCHITECTURE.md §`core_laws.py — parametric kinematic primitives`
for the full spec and the `_kinematics_1d_*` helper signatures.
"""
