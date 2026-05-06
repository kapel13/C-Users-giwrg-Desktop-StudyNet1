"""PhysicsEvent enum + event_constraints generator.

Per ARCHITECTURE.md §"events.py — PhysicsEvent enum and constraints"
+ §OQ-1 (signed vy fallback at GROUND_IMPACT).

Three events:
  APEX          — `vy|phase = 0`
  GROUND_IMPACT — `y|phase = 0` (primary) + signed `vy = -sqrt(vm²-vx²)` (fallback)
  SAME_LEVEL    — `dy|first→last = 0` (segment over full trajectory)

`PhysicsEvent` scope: only observable physical events during motion.
Initial conditions (vy=0 at launch, single-axis launch) belong in
`ParsedExercise.known` as direct quantity emissions, NOT events.
v2's `HORIZ_LAUNCH` and `FREE_FALL_DROP` are removed for this reason.

Family naming: every emitted RuleVariant carries `events.<event_name>`,
distinct from kinematic/energy/dynamics families. The strategy bucketer
in `min_paths_per_strategy` (RQ-11) skips event steps when classifying.
"""

from __future__ import annotations

from enum import StrEnum

from prototype_v3.shared_kernel.domain import RuleSkipped, RuleVariant
from prototype_v3.subject_modules.physics.domain.quantities import state

_ZERO_GUARD = 1e-12


class PhysicsEvent(StrEnum):
    """Observable physical events during motion."""

    APEX = "apex"
    GROUND_IMPACT = "ground_impact"
    SAME_LEVEL = "same_level"


def event_constraints(
    event: PhysicsEvent,
    phase_id: str,
    body: int,
    phases: list[str],
) -> tuple[RuleVariant, ...]:
    """Return the RuleVariants implied by an event at `phase_id` for `body`.

    `phases` is the body's full phase list (used by SAME_LEVEL which spans
    the full trajectory regardless of which phase carries the event).
    """
    if event is PhysicsEvent.APEX:
        return _apex_rules(phase_id, body)
    if event is PhysicsEvent.GROUND_IMPACT:
        return _ground_impact_rules(phase_id, body)
    if event is PhysicsEvent.SAME_LEVEL:
        return _same_level_rules(body, phases)
    raise ValueError(f"Unknown PhysicsEvent: {event!r}")


def _apex_rules(phase_id: str, body: int) -> tuple[RuleVariant, ...]:
    """PR-13e: APEX's `vy = 0` constraint is now preloaded as an implied
    given via `givens_preloader.PHASE_EVENT_CONSTANTS["apex"]`. The rule
    emission is removed so the BFS no longer counts it as a derivation step.

    Function kept (returns empty tuple) so the dispatcher in
    `event_constraints` does not need a separate code path. If a future
    APEX-specific rule is added (e.g. an inverse), it can be re-emitted
    here.
    """
    return ()


def _ground_impact_rules(phase_id: str, body: int) -> tuple[RuleVariant, ...]:
    """Ground-impact derivation rule (post ground_impact harmonization PR).

    The trivial `y = 0` constraint is now preloaded as implied given via
    `givens_preloader.PHASE_EVENT_CONSTANTS["ground_impact"]` — consistent
    with apex / same_level treatment. Only the signed-vy fallback remains
    as a BFS rule because it IS a derivation (needs vm, vx as inputs),
    not a constant.

    See ARCHITECTURE.md §OQ-1 for the signed-vy fallback rationale.
    """
    vy_ref = state("vy", phase_id, body)
    vm_ref = state("vm", phase_id, body)
    vx_ref = state("vx", phase_id, body)

    def _signed_vy(*, vm: float, vx: float) -> float:
        disc = vm * vm - vx * vx
        if disc < -_ZERO_GUARD:
            raise RuleSkipped(f"vm² < vx² at impact (vm={vm}, vx={vx})")
        return -((max(0.0, disc)) ** 0.5)

    return (
        RuleVariant(
            id=f"events.ground_impact::vy_signed::{phase_id}::b{body}",
            family="events.ground_impact",
            needs=(vm_ref, vx_ref),
            input_names=("vm", "vx"),
            produces=vy_ref,
            formula_text=f"{vy_ref.render()} = -sqrt({vm_ref.render()}² - {vx_ref.render()}²)",
            compute_fn=_signed_vy,
        ),
    )


def _same_level_rules(body: int, phases: list[str]) -> tuple[RuleVariant, ...]:
    """PR-13e: SAME_LEVEL's `dy|first→last = 0` constraint is now preloaded
    as an implied given via `givens_preloader.PHASE_EVENT_CONSTANTS["same_level"]`.
    The rule emission is removed so the BFS no longer counts it as a
    derivation step.

    Function kept (returns empty tuple) for dispatcher-API stability.
    """
    if len(phases) < 2:
        raise ValueError("SAME_LEVEL requires at least 2 phases in the body's timeline")
    return ()
