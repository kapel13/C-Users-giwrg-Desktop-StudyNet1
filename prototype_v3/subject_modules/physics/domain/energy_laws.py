"""
physics/domain/energy_laws.py

STATUS: NEW in prototype_v3 (no v2 source; v2's single `energy.gravity_
conservation` family is replaced by the full atomic decomposition below).
Full implementation deferred to a dedicated implementation session — this
file currently holds the public API surface only.

IMPLEMENTATION DECISION: B1 (full scope). All 11 generator families below
are in scope for v3.0. Incremental testing acceptable (per-family unit
tests as they are implemented), but no family is considered optional.

See ARCHITECTURE.md §"energy_laws.py — NEW file" and §"Rule family naming
convention" (energy.*) for the full spec.

All families are under the `energy.*` domain (A1 naming convention).

Design principle: atomic decomposition — no shortcuts. Each law expresses
one physical identity. The BFS composes them into paths. v2's monolithic
`½m·vm² + m·g·y = const` conservation rule is replaced by the combination
of `energy.mechanical_conservation` + `energy.mechanical_definition` +
`energy.kinetic_definition` + `energy.gravitational_pe_definition`, which
yields the same physics through four elementary steps.

Public generators (to implement):

    Per-state (one rule set per phase, unconditional):
        energy_kinetic_definition_rules(phase, body)
            Family: energy.kinetic_definition. 3 variants. Ek = ½·m·vm².
        energy_gravitational_pe_definition_rules(phase, body)
            Family: energy.gravitational_pe_definition. 4 variants.
            Ug = m·g·y.
        energy_mechanical_definition_rules(phase, body)
            Family: energy.mechanical_definition. 3 variants. Em = Ek + Ug.

    Per-conservative-run (spanning pairs, gated):
        energy_mechanical_conservation_rules(phases_in_run, body)
            Family: energy.mechanical_conservation. 2 variants per pair.
            Em[phase_i] = Em[phase_j] for every (i, j) pair within a
            contiguous run of conservative segments. Caller runs the
            all-pairs scan via _contiguous_true_runs in skill_rules.

    Per-segment (unconditional):
        energy_work_energy_theorem_rules(start, end, body)
            Family: energy.work_energy_theorem. 3 variants.
            W_net = Ek[end] − Ek[start].
        energy_work_gravity_rules(start, end, body)
            Family: energy.work_gravity. 5 variants.
            W_gravity = Ug[start] − Ug[end] (+ inverses, m·g·Δy form).

    Per-segment (tag-gated):
        energy_work_friction_flat_rules(start, end, body)
            Family: energy.work_friction_flat. Gated by moving_right /
            moving_left. W_friction = fx_friction · dx.
        energy_work_friction_inclined_rules(start, end, body)
            Family: energy.work_friction_inclined. Gated by sliding_down /
            sliding_up. W_friction = fs_friction · ds.
        energy_work_external_force_flat_rules(i, start, end, body)
            Family: energy.work_external_force_flat. Per force index i,
            per segment. W_Fi = fxi · dx. Dynamically gated by force index
            presence + flat segment.
        energy_work_external_force_inclined_rules(i, start, end, body)
            Family: energy.work_external_force_inclined. Per force index i,
            per segment. W_Fi = fsi · ds. Dynamically gated by force index
            presence + inclined_plane tag.

    Per-segment (dynamic term list):
        energy_work_net_sum_rules(start, end, body, has_friction, force_indices)
            Family: energy.work_net_sum. Sums W_gravity + W_friction +
            Σ W_Fi for the segment. Caller supplies has_friction and
            force_indices (computed from segment's rule families).

Implementation depends on:
    - quantities.py helpers: energy (Ek, Ug, Em), work (W_gravity,
      W_friction, W_net, W_F<i>)
    - _util._contiguous_true_runs (for mechanical_conservation chaining)
    - shared_kernel.domain.rule_variant.RuleVariant
    - shared_kernel.domain.quantity_ref.QuantityRef

No functions are exported from this stub. Implementation will be filed
under a dedicated PR titled "prototype_v3: implement energy_laws.py".
"""
