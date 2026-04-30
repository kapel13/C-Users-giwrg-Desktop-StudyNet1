"""Forward-only velocity-magnitude identity at a phase.

Per ARCHITECTURE.md §"derived_shortcuts.py — scalar↔vector identities at a phase".

Single rule family `kinematics.velocity_magnitude_2d`:
  forward:  vx, vy → vm = sqrt(vx² + vy²)

NO inverse rules. The inverse direction (`vm, vx → vy`) is sign-ambiguous
(`vy = ±sqrt(vm² − vx²)`); signed values are obtained via the kinematic
chain (post-launch) or the GROUND_IMPACT fallback (events.py) or the
launch decomposition (core_laws.py at the launch phase only).

v2's `projectile_same_level_shortcuts` (`dt = 2·vy/g`) is DROPPED — it
hardcoded phase names and combined apex symmetry + kinematic chain +
same-level constraint into one rule, violating atomic decomposition.
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain import RuleVariant
from prototype_v3.subject_modules.physics.domain.quantities import state


def velocity_magnitude_2d_rules(phase: str, body: int) -> tuple[RuleVariant, ...]:
    """Forward-only `vm = sqrt(vx² + vy²)` at a single phase."""
    vx_ref = state("vx", phase, body)
    vy_ref = state("vy", phase, body)
    vm_ref = state("vm", phase, body)
    return (
        RuleVariant(
            id=f"kinematics.velocity_magnitude_2d::{phase}::b{body}",
            family="kinematics.velocity_magnitude_2d",
            needs=(vx_ref, vy_ref),
            input_names=("vx", "vy"),
            produces=vm_ref,
            formula_text=f"{vm_ref.render()} = sqrt({vx_ref.render()}² + {vy_ref.render()}²)",
            compute_fn=lambda *, vx, vy: (vx * vx + vy * vy) ** 0.5,
        ),
    )
