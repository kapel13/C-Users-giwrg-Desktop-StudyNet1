"""Skill-rules orchestrator — top-level rule assembly per IBD-2 cases.

Per ARCHITECTURE.md §"skill_rules.py" + §IBD-2 + §RQ-9 + §RQ-10.

Two-level rule assembly:

  rules_for_body(exercise, body, segment_rule_families) -> tuple[RuleVariant, ...]
    Per-body rules only. No cross-body relations.

  all_rules_for_exercise(exercise, segment_rule_families_per_body) -> tuple[RuleVariant, ...]
    Top-level entry point. Per-body rules + 3 cross-body generators
    (encounter_linking, newton_third_law_linking, composite_system_newton).

Force-index helpers (RQ-9):
  _FORCE_IDX, _all_quantity_keys, _extract_force_indices,
  _segment_force_indices

Internal utilities:
  _contiguous_true_runs(flags) — partitions into runs of True for energy
                                 conservation gating

Public RQ-10:
  infer_event_constraints(phase_events, body, phases) — simple loop

Signature note (PR-12 ships under Path α from §6.1 review): rules_for_body
and all_rules_for_exercise take `segment_rule_families` as injected
parametric dict. PR-13's regime_rule_registry.resolve_segment_rule_families
will produce these dicts; this module remains agnostic. Logged as a
plan-deviation from the spec example which inlined the resolution call.
"""

from __future__ import annotations

import re
from itertools import chain

from prototype_v3.shared_kernel.domain import RuleVariant
from prototype_v3.subject_modules.physics.domain.core_laws import (
    kinematics_1d_const_accel_core_laws,
    kinematics_1d_uniform_core_laws,
    projectile_horizontal_motion_laws,
    projectile_launch_decomposition_rules,
    projectile_vertical_motion_laws,
)
from prototype_v3.subject_modules.physics.domain.derived_shortcuts import (
    velocity_magnitude_2d_rules,
)
from prototype_v3.subject_modules.physics.domain.dynamics_laws import (
    collinear_force_sum_rules,
    flat_fx_friction_moving_left_rules,
    flat_fx_friction_moving_right_rules,
    flat_fy_equilibrium_rules,
    flat_fy_force_sum_rules,
    flat_newton_y_rules,
    force_decomposition_rules,
    friction_scalar_laws,
    newton_axis_laws,
    weight_magnitude_laws,
    weight_y_laws,
)
from prototype_v3.subject_modules.physics.domain.encounter_rules import (
    encounter_linking_rules,
)
from prototype_v3.subject_modules.physics.domain.energy_laws import (
    energy_gravitational_pe_definition_rules,
    energy_kinetic_definition_rules,
    energy_mechanical_conservation_rules,
    energy_mechanical_definition_rules,
    energy_work_applied_sum_rules,
    energy_work_energy_theorem_rules,
    energy_work_external_force_flat_rules,
    energy_work_external_force_inclined_rules,
    energy_work_friction_flat_rules,
    energy_work_friction_inclined_rules,
    energy_work_gravity_rules,
    energy_work_net_sum_rules,
)
from prototype_v3.subject_modules.physics.domain.events import (
    PhysicsEvent,
    event_constraints,
)
from prototype_v3.subject_modules.physics.domain.inclined_plane_laws import (
    inclined_frame_force_decomposition_rules,
    inclined_fs_friction_down_rules,
    inclined_fs_friction_up_rules,
    inclined_gravity_decomposition_rules,
    inclined_kinematics_const_accel_laws,
    inclined_kinematics_uniform_laws,
    inclined_newton_perp_rules,
    inclined_newton_slope_rules,
    inclined_path_geometry_rules,
    inclined_perp_equilibrium_rules,
    inclined_perp_force_sum_rules,
    inclined_slope_force_sum_rules,
    inclined_velocity_magnitude_definition_rules,
    inclined_velocity_sign_down_rules,
    inclined_velocity_sign_up_rules,
)
from prototype_v3.subject_modules.physics.domain.interaction_rules import (
    composite_system_newton_rules,
    newton_third_law_linking_rules,
)
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    ParsedExercise,
)
from prototype_v3.subject_modules.physics.domain.policies import ADDITIVE_SEGMENT_NAMES
from prototype_v3.subject_modules.physics.domain.structural_laws import (
    constant_segment_quantity_linking_rules,
    structural_segment_composition_rules,
    structural_x_composition_rules,
    structural_y_composition_rules,
)

# ----------------------------------------------------------------------
# Force-index helpers — RQ-9 placement (live here, not in law modules)
# ----------------------------------------------------------------------
# Matches indexed force tokens: fxN, fyN, fsN, fnN (component) + FN, th_FN.
# `f`, `fx_friction`, `fs_friction` are intentionally NOT matched — friction
# enters the rule library through motion-direction tags, not the indexed-force
# path.
_FORCE_IDX = re.compile(r"^f[xysn](\d+)\||^F(\d+)\||^th_F(\d+)\|")


def _all_quantity_keys(exercise: ParsedExercise) -> list[str]:
    """Union of every render-string surface in the exercise: shared `known`
    keys + every goal's `quantity` + every goal's `extra_known` keys."""
    keys = list(exercise.known.keys())
    for goal in exercise.goals:
        keys.append(goal.quantity)
        keys.extend(goal.extra_known.keys())
    return keys


def _extract_force_indices(exercise: ParsedExercise, body: int) -> frozenset[int]:
    """Body-level force-index set (union across all segments).

    Post-PR-γ (2026-05-11): no longer consumed by the per-body dispatch
    loop — `_segment_force_indices` is the canonical source for both
    flat and inclined dispatchers. Retained for any future
    cross-body / composite-system helper that genuinely needs the
    body-level union, and for the existing test suite that pins the
    union behaviour directly.
    """
    body_suffix = f"|b{body}"
    indices: set[int] = set()
    for key in _all_quantity_keys(exercise):
        if not key.endswith(body_suffix):
            continue
        m = _FORCE_IDX.match(key)
        if m:
            indices.add(int(m.group(1) or m.group(2) or m.group(3)))
    return frozenset(indices)


def _segment_force_indices(exercise: ParsedExercise, body: int, start: str, end: str) -> frozenset[int]:
    """Per-segment force-index set.

    A force quantity is segment-scoped (`f<comp><i>|<start>|<end>|b<body>`),
    so this filters the full `|<start>|<end>|b<body>` suffix.
    """
    seg_suffix = f"|{start}|{end}|b{body}"
    indices: set[int] = set()
    for key in _all_quantity_keys(exercise):
        if not key.endswith(seg_suffix):
            continue
        m = _FORCE_IDX.match(key)
        if m:
            indices.add(int(m.group(1) or m.group(2) or m.group(3)))
    return frozenset(indices)


# ----------------------------------------------------------------------
# Energy conservation run partitioning (utility)
# ----------------------------------------------------------------------
def _contiguous_true_runs(flags: list[bool]) -> list[list[int]]:
    """Partition a boolean list into runs of consecutive `True` indices.

    Example: `[True, True, False, True, True, True]` → `[[0, 1], [3, 4, 5]]`.

    Used by the energy-conservation dispatcher to group contiguous
    conservative segments into spanning runs.
    """
    runs: list[list[int]] = []
    current: list[int] = []
    for i, flag in enumerate(flags):
        if flag:
            current.append(i)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs


# ----------------------------------------------------------------------
# infer_event_constraints — RQ-10
# ----------------------------------------------------------------------
def infer_event_constraints(
    phase_events: dict[str, str],
    body: int,
    phases: list[str],
) -> tuple[RuleVariant, ...]:
    """Loop over phase_events and call `event_constraints` per (phase, event)
    pair. Unknown event names raise `ValueError` (fail fast)."""
    rules: list[RuleVariant] = []
    for phase_id, event_name in phase_events.items():
        event = PhysicsEvent(event_name)  # raises ValueError if unknown
        rules.extend(event_constraints(event, phase_id, body, phases))
    return tuple(rules)


# ----------------------------------------------------------------------
# Per-segment dispatcher (split out for readability)
# ----------------------------------------------------------------------
def _dispatch_inclined_segment(
    exercise: ParsedExercise,
    body: int,
    start: str,
    end: str,
    families: frozenset[str],
    seg_force_indices: frozenset[int],
) -> list[RuleVariant]:
    """Emit slope-frame rules for an inclined segment."""
    rules: list[RuleVariant] = []
    rules.extend(inclined_gravity_decomposition_rules(start, end, body))
    rules.extend(inclined_perp_force_sum_rules(seg_force_indices, start, end, body))
    rules.extend(inclined_perp_equilibrium_rules(start, end, body))
    rules.extend(inclined_newton_perp_rules(start, end, body))
    rules.extend(inclined_newton_slope_rules(start, end, body))

    has_inclined_friction = (
        "inclined_plane.fs_friction_down" in families or "inclined_plane.fs_friction_up" in families
    )
    rules.extend(
        inclined_slope_force_sum_rules(
            seg_force_indices, start, end, body, has_friction=has_inclined_friction
        )
    )

    if "inclined_plane.fs_friction_down" in families:
        rules.extend(inclined_fs_friction_down_rules(start, end, body))
    if "inclined_plane.fs_friction_up" in families:
        rules.extend(inclined_fs_friction_up_rules(start, end, body))

    rules.extend(inclined_path_geometry_rules(start, end, body))

    for i in sorted(seg_force_indices):
        rules.extend(inclined_frame_force_decomposition_rules(i, start, end, body))

    if "inclined_plane.kinematics_const_accel" in families:
        rules.extend(inclined_kinematics_const_accel_laws(start, end, body))
    if "inclined_plane.kinematics_uniform" in families:
        rules.extend(inclined_kinematics_uniform_laws(start, end, body))

    # Velocity magnitude bridge per phase
    for phase_id in (start, end):
        rules.extend(inclined_velocity_magnitude_definition_rules(phase_id, body))
        if "inclined_plane.velocity_sign_down" in families:
            rules.extend(inclined_velocity_sign_down_rules(phase_id, body))
        if "inclined_plane.velocity_sign_up" in families:
            rules.extend(inclined_velocity_sign_up_rules(phase_id, body))

    return rules


def _dispatch_flat_segment(
    exercise: ParsedExercise,
    body: int,
    start: str,
    end: str,
    families: frozenset[str],
    seg_force_indices: frozenset[int],
) -> list[RuleVariant]:
    """Emit flat-frame rules for a flat or free-flight segment.

    Per PR-γ (2026-05-11, LT-4): force-index parameter is the per-segment
    set, not body-level. Matches the inclined dispatcher and avoids dead-end
    chains when F<i> is declared in only some segments.
    """
    rules: list[RuleVariant] = []

    if "kinematics.const_accel" in families:
        rules.extend(kinematics_1d_const_accel_core_laws(start, end, body))
    if "kinematics.uniform" in families:
        rules.extend(kinematics_1d_uniform_core_laws(start, end, body))

    # Force decomposition — per indexed force present IN THIS SEGMENT
    for i in sorted(seg_force_indices):
        rules.extend(force_decomposition_rules(i, start, end, body))

    # X-axis force sum (with optional friction)
    has_flat_friction = (
        "flat.fx_friction_moving_right" in families or "flat.fx_friction_moving_left" in families
    )
    rules.extend(
        collinear_force_sum_rules(
            tuple(sorted(seg_force_indices)),
            start,
            end,
            body,
            has_friction=has_flat_friction,
        )
    )

    # Y-axis force sum + equilibrium
    rules.extend(
        flat_fy_force_sum_rules(
            tuple(sorted(seg_force_indices)),
            start,
            end,
            body,
        )
    )
    if "flat.fy_equilibrium" in families:
        rules.extend(flat_fy_equilibrium_rules(start, end, body))
    if "flat.newton_y" in families:
        rules.extend(flat_newton_y_rules(start, end, body))

    # Friction motion-direction sign rules
    if "flat.fx_friction_moving_right" in families:
        rules.extend(flat_fx_friction_moving_right_rules(start, end, body))
    if "flat.fx_friction_moving_left" in families:
        rules.extend(flat_fx_friction_moving_left_rules(start, end, body))

    # Free flight projectile motion
    if "free_flight" in families:
        rules.extend(projectile_vertical_motion_laws(start, end, body))
        rules.extend(projectile_horizontal_motion_laws(start, end, body))
        # PR-13e: free-flight acceleration constants (ax=0, ay=-g) are now
        # preloaded as implied givens by `givens_preloader`, not emitted
        # as zero-arg rules. See ARCHITECTURE.md §"Smart-givens preloading".

    return rules


def _dispatch_energy_segment(
    body: int,
    start: str,
    end: str,
    families: frozenset[str],
    seg_force_indices: frozenset[int],
    is_inclined: bool,
) -> list[RuleVariant]:
    """Emit energy + work rules for one segment."""
    rules: list[RuleVariant] = []
    rules.extend(energy_work_energy_theorem_rules(start, end, body))
    rules.extend(energy_work_gravity_rules(start, end, body))

    if "energy.work_friction_flat" in families:
        rules.extend(energy_work_friction_flat_rules(start, end, body))
    if "energy.work_friction_inclined" in families:
        rules.extend(energy_work_friction_inclined_rules(start, end, body))

    for i in sorted(seg_force_indices):
        if is_inclined:
            rules.extend(energy_work_external_force_inclined_rules(i, start, end, body))
        else:
            rules.extend(energy_work_external_force_flat_rules(i, start, end, body))

    if seg_force_indices:
        rules.extend(
            energy_work_applied_sum_rules(
                start,
                end,
                body,
                tuple(sorted(seg_force_indices)),
            )
        )

    has_friction = "energy.work_friction_flat" in families or "energy.work_friction_inclined" in families
    rules.extend(
        energy_work_net_sum_rules(
            start,
            end,
            body,
            has_friction=has_friction,
            force_indices=tuple(sorted(seg_force_indices)),
        )
    )

    return rules


# ----------------------------------------------------------------------
# all_physics_rules — main dispatcher
# ----------------------------------------------------------------------
def all_physics_rules(
    exercise: ParsedExercise,
    phase_ids: list[str],
    body: int,
    segment_rule_families: dict[tuple[str, str], frozenset[str]],
) -> tuple[RuleVariant, ...]:
    """Dispatch per-body rule generators based on per-segment family sets.

    IBD-2 Case 1: single-phase body → returns `()` (anchor/reference body).
    IBD-2 Case 2: per-segment kinematic dispatch + all-pairs structural.
    IBD-2 Case 3: shared-acceleration linking, partitioned by frame.
    """
    if len(phase_ids) <= 1:
        return ()  # IBD-2 Case 1

    rules: list[RuleVariant] = []

    # ============ All-phase / all-pairs calls (ONCE per body) ============
    # Newton/weight/friction (carried over v2): all-pairs internally
    rules.extend(newton_axis_laws(tuple(phase_ids), body))
    rules.extend(weight_magnitude_laws(tuple(phase_ids), body))
    rules.extend(weight_y_laws(tuple(phase_ids), body))
    rules.extend(friction_scalar_laws(tuple(phase_ids), body))

    # Structural composition (all-pairs state↔segment)
    for i in range(len(phase_ids)):
        for j in range(i + 1, len(phase_ids)):
            rules.extend(structural_x_composition_rules(phase_ids[i], phase_ids[j], body))
            rules.extend(structural_y_composition_rules(phase_ids[i], phase_ids[j], body))

    # Multi-segment additive composition.
    # Per PR-β (2026-05-11, LT-5): inject per-force `W_F<i>` axes for forces
    # present in EVERY segment (per-segment intersection — NOT body-level
    # union). Rationale: when F<i> is absent in any sub-segment, the
    # composition rule's premise `W_F<i>|<absent-seg>` is unreachable
    # (post-PR-γ, no force_decomposition there). Emitting the composition
    # anyway creates BFS dead-end exploration that exploded acceptance time
    # 34× in the union-based design — see commit message for empirical data.
    all_segments_force_indices: frozenset[int] | None = None
    for i in range(len(phase_ids) - 1):
        seg_fi = _segment_force_indices(exercise, body, phase_ids[i], phase_ids[i + 1])
        all_segments_force_indices = (
            seg_fi if all_segments_force_indices is None
            else all_segments_force_indices & seg_fi
        )
    persistent_force_indices = all_segments_force_indices or frozenset()
    additive_names = ADDITIVE_SEGMENT_NAMES + tuple(
        f"W_F{i}" for i in sorted(persistent_force_indices)
    )
    rules.extend(
        structural_segment_composition_rules(
            tuple(phase_ids),
            body,
            segment_rule_families,
            additive_names=additive_names,
        )
    )

    # Energy state-quantity definitions (per phase, unconditional)
    for phase_id in phase_ids:
        rules.extend(energy_kinetic_definition_rules(phase_id, body))
        rules.extend(energy_gravitational_pe_definition_rules(phase_id, body))
        rules.extend(energy_mechanical_definition_rules(phase_id, body))
        # Velocity magnitude bridge per phase (flat-frame Pythagorean)
        rules.extend(velocity_magnitude_2d_rules(phase_id, body))

    # ============ Per-segment loop ============
    conservative_flags: list[bool] = []
    for i in range(len(phase_ids) - 1):
        start, end = phase_ids[i], phase_ids[i + 1]
        families = segment_rule_families.get((start, end), frozenset())
        seg_force_indices = _segment_force_indices(exercise, body, start, end)

        is_inclined = "inclined_plane" in families
        if is_inclined:
            rules.extend(
                _dispatch_inclined_segment(
                    exercise,
                    body,
                    start,
                    end,
                    families,
                    seg_force_indices,
                )
            )
        else:
            rules.extend(
                _dispatch_flat_segment(
                    exercise,
                    body,
                    start,
                    end,
                    families,
                    seg_force_indices,
                )
            )

        # Energy work rules per segment (unconditional shape, gating per family)
        rules.extend(
            _dispatch_energy_segment(
                body,
                start,
                end,
                families,
                seg_force_indices,
                is_inclined,
            )
        )

        # Track conservativeness for spanning conservation rule
        has_no_dissipation = "no_friction" in families or "free_flight" in families
        conservative_flags.append(has_no_dissipation and not seg_force_indices)

    # ============ All-phase post-loop ============
    # Constant-acceleration shared linking (IBD-2 Case 3)
    shared_accel_segs = [
        (phase_ids[i], phase_ids[i + 1])
        for i in range(len(phase_ids) - 1)
        if "constant_acceleration_shared"
        in segment_rule_families.get((phase_ids[i], phase_ids[i + 1]), frozenset())
    ]
    inclined_shared = [
        seg
        for seg in shared_accel_segs
        if "inclined_plane.kinematics_const_accel" in segment_rule_families.get(seg, frozenset())
    ]
    flat_shared = [seg for seg in shared_accel_segs if seg not in inclined_shared]
    if len(flat_shared) >= 2:
        rules.extend(
            constant_segment_quantity_linking_rules(
                "ax",
                "kinematics.constant_acceleration_link_x",
                tuple(flat_shared),
                body,
            )
        )
    if len(inclined_shared) >= 2:
        rules.extend(
            constant_segment_quantity_linking_rules(
                "as",
                "kinematics.constant_acceleration_link_s",
                tuple(inclined_shared),
                body,
            )
        )

    # Energy mechanical conservation per contiguous run
    for run in _contiguous_true_runs(conservative_flags):
        # run = [i, i+1, ..., j] segment indices; phases in run = phase_ids[run[0] : run[-1]+2]
        phases_in_run = tuple(phase_ids[run[0] : run[-1] + 2])
        rules.extend(energy_mechanical_conservation_rules(phases_in_run, body))

    # Launch decomposition gating (only if first segment carries the tag)
    first_seg_families = segment_rule_families.get((phase_ids[0], phase_ids[1]), frozenset())
    if "kinematics.projectile_launch_decomposition" in first_seg_families:
        rules.extend(projectile_launch_decomposition_rules(phase_ids[0], body))

    return tuple(rules)


# ----------------------------------------------------------------------
# rules_for_body — per-body physics + events
# ----------------------------------------------------------------------
def rules_for_body(
    exercise: ParsedExercise,
    body: int,
    segment_rule_families: dict[tuple[str, str], frozenset[str]],
) -> tuple[RuleVariant, ...]:
    """Per-body rules: physics + event constraints. No cross-body relations."""
    timeline = next(t for t in exercise.body_timelines if t.body == body)
    return all_physics_rules(
        exercise, timeline.phases, body, segment_rule_families
    ) + infer_event_constraints(timeline.phase_events, body, timeline.phases)


# ----------------------------------------------------------------------
# all_rules_for_exercise — top-level orchestrator
# ----------------------------------------------------------------------
def all_rules_for_exercise(
    exercise: ParsedExercise,
    segment_rule_families_per_body: dict[int, dict[tuple[str, str], frozenset[str]]],
) -> tuple[RuleVariant, ...]:
    """Top-level entry point. Per-body rules + 3 cross-body generators.

    `segment_rule_families_per_body` maps body index → its segment rule
    families dict. Caller (PR-13's regime_rule_registry) builds this from
    each `BodyTimeline.segment_regimes`.
    """
    per_body = tuple(
        chain.from_iterable(
            rules_for_body(exercise, body, segment_rule_families_per_body[body])
            for body in range(1, exercise.body_count + 1)
        )
    )
    cross_body = (
        encounter_linking_rules(tuple(exercise.relations), exercise)
        + newton_third_law_linking_rules(tuple(exercise.newton_third_law_pairs), exercise)
        + composite_system_newton_rules(exercise)
    )
    return per_body + cross_body


# ----------------------------------------------------------------------
# Resolved wrapper — end-to-end entry point
# ----------------------------------------------------------------------
def all_rules_for_exercise_resolved(exercise: ParsedExercise) -> tuple[RuleVariant, ...]:
    """End-to-end orchestrator: builds `segment_rule_families` per body via
    the regime_rule_registry, then delegates to `all_rules_for_exercise`.

    This is the function callers (PR-15a / PR-21) use to obtain the full
    rule library for a `ParsedExercise` without managing the resolution
    layer themselves.

    The actual tag→family table lives in
    `physics/ingestion/engine/regime_rule_registry.py` (PR-13).
    """
    from prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry import (
        resolve_segment_rule_families,
    )

    seg_families_per_body: dict[int, dict[tuple[str, str], frozenset[str]]] = {}
    for timeline in exercise.body_timelines:
        seg_families_per_body[timeline.body] = resolve_segment_rule_families(timeline.segment_regimes)
    return all_rules_for_exercise(exercise, seg_families_per_body)


__all__ = [
    "all_physics_rules",
    "all_rules_for_exercise",
    "all_rules_for_exercise_resolved",
    "infer_event_constraints",
    "rules_for_body",
]
