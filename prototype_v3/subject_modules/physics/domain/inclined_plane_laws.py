"""
physics/domain/inclined_plane_laws.py

STATUS: NEW in prototype_v3 (no v2 source). Full implementation deferred to
a dedicated implementation session — this file currently holds the public
API surface only.

IMPLEMENTATION DECISION: C1 (full scope). All 10 generator families below
are in scope for v3.0. Partial implementations are not accepted — the
acceptance-criterion exercise (inclined plane with friction, find `as`)
requires the full chain `gravity_decomposition → slope_force_sum →
newton_slope` plus `fs_friction_{down,up}` and `perp_equilibrium` in place.

See ARCHITECTURE.md §"inclined_plane_laws.py — NEW file" and
§"Rule family naming convention" (inclined_plane.*) for the full spec.

All families are under the `inclined_plane.*` domain (A1 naming convention).

Public generators (to implement):

    inclined_gravity_decomposition_rules(start, end, body)
        Family: inclined_plane.gravity_decomposition. 8 variants.
        gs, gn ↔ g, phi (full decomposition + inverses).

    inclined_path_geometry_rules(start, end, body)
        Family: inclined_plane.path_geometry. 6 variants.
        ds, dn ↔ dx, dy via phi.

    inclined_perp_force_sum_rules(start, end, body)
        Family: inclined_plane.perp_force_sum. Dynamic term list.
    inclined_perp_equilibrium_rules(start, end, body)
        Family: inclined_plane.perp_equilibrium. Zero-arg: fnn = 0.
    inclined_newton_perp_rules(start, end, body)
        Family: inclined_plane.newton_perp. fnn = m·an_perp (reserved).

    inclined_slope_force_sum_rules(start, end, body, has_friction, force_indices)
        Family: inclined_plane.slope_force_sum. Dynamic term list.
    inclined_newton_slope_rules(start, end, body)
        Family: inclined_plane.newton_slope. fns = m·as.

    inclined_fs_friction_down_rules(start, end, body)
        Family: inclined_plane.fs_friction_down. Gated by sliding_down tag.
    inclined_fs_friction_up_rules(start, end, body)
        Family: inclined_plane.fs_friction_up. Gated by sliding_up tag.

    inclined_frame_force_decomposition_rules(i, start, end, body)
        Family: inclined_plane.slope_force_decomposition. 6 variants per
        force index.

    inclined_kinematics_const_accel_laws(start, end, body)
        Family: inclined_plane.kinematics_const_accel. Delegates to
        core_laws._kinematics_1d_const_accel with (vel="vs", acc="as",
        disp="ds").
    inclined_kinematics_uniform_laws(start, end, body)
        Family: inclined_plane.kinematics_uniform. Uniform-motion variant.

    inclined_velocity_magnitude_definition_rules(phase, body)
        Family: inclined_plane.velocity_magnitude_definition. Unconditional
        forward: vm = sqrt(vs²).
    inclined_velocity_sign_down_rules(phase, body)
        Family: inclined_plane.velocity_sign_down. vs = +vm. Gated by
        sliding_down.
    inclined_velocity_sign_up_rules(phase, body)
        Family: inclined_plane.velocity_sign_up. vs = −vm. Gated by
        sliding_up.

Implementation depends on:
    - quantities.py helpers: incline_angle, incline_gs/gn, incline_ds/vs/as,
      incline_fns/fnn, incline_fs_friction, incline_an_perp, incline_fs/fn
    - core_laws._kinematics_1d_const_accel parametric helper (Phase 4)
    - shared_kernel.domain.rule_variant.RuleVariant
    - shared_kernel.domain.quantity_ref.QuantityRef

No functions are exported from this stub. Implementation will be filed
under a dedicated PR titled "prototype_v3: implement inclined_plane_laws.py".
"""
