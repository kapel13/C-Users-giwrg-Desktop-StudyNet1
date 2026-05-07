"""PhysicsEvent enum + event_constraints generator.

Per ARCHITECTURE.md §"events.py — PhysicsEvent enum and constraints"
+ §OQ-1 (signed vy fallback at GROUND_IMPACT).

Three events:
  APEX          — preloaded constant; emits no BFS rule
  GROUND_IMPACT — preloaded `y|phase = 0` (implied) + signed
                  `vy = -sqrt(vm²-vx²)` (BFS fallback rule, the only
                  remaining emission in this module)
  SAME_LEVEL    — preloaded constant; emits no BFS rule

Post-PR-26 (ground_impact harmonization, 2026-04-30) and PR-A2
(2026-05-07, closes findings 1.4 + 1.5 of post-implementation review):
APEX `vy=0`, SAME_LEVEL `dy=0`, and GROUND_IMPACT `y=0` are all
preloaded as implied givens via `givens_preloader.PHASE_EVENT_CONSTANTS`.
Only the signed-vy fallback at GROUND_IMPACT remains as an actual rule
emission because it IS a derivation (needs `vm`, `vx` as inputs), not
a constant.

Per ARCHITECTURE.md:597-601 the `_apex_rules` and `_same_level_rules`
helpers were dropped (not kept as no-ops) — keeping them would create
two sources of truth for the same fact and the test suite is updated
in lock-step. The dispatcher now returns `()` directly for APEX and
SAME_LEVEL.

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

# TODO(finding 3.1): rename to SIGN_NOISE_TOLERANCE — only used for
# discriminant sign tolerance in `_signed_vy` (vm² < vx² produces a
# small negative discriminant from numerical noise, not a real domain
# error). NOT a division guard.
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

    `phases` is currently unused — APEX and SAME_LEVEL emit nothing
    (their constants are preloaded as implied givens), and GROUND_IMPACT's
    only remaining emission is the signed-vy fallback which is per-phase
    not per-trajectory. The argument is kept on the signature for
    forward-compat with future events that span phases.
    """
    if event is PhysicsEvent.APEX:
        # Preloaded as `vy|<apex_phase>|<body> = 0` via givens_preloader.
        return ()
    if event is PhysicsEvent.GROUND_IMPACT:
        return _ground_impact_rules(phase_id, body)
    if event is PhysicsEvent.SAME_LEVEL:
        # Preloaded as `dy|<first>|<last>|<body> = 0` via givens_preloader.
        return ()
    raise ValueError(f"Unknown PhysicsEvent: {event!r}")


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
