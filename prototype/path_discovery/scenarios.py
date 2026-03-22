"""
Scenario catalog for exercise-level rule scoping.

Each scenario defines a small physics context and the skill families
that are admissible within it.  The engine stores ALL variants globally;
scenarios control which families an exercise is allowed to activate.

Design principles:
- Small, coarse vocabulary — not one scenario per exercise
- Each scenario maps to a set of skill_code values
- Later an LLM will classify a problem statement into one of these ids
- Exclusion is NOT implemented yet; only additive scoping is supported
- Convenience combinations (e.g. "dynamics + kinematics") are expressed
  through exercise-level allowed_skill_codes additions, NOT as separate
  first-class scenarios

Architecture:
- Skill-code packs: reusable tuples of skill_code strings used to compose
  scenario admissibility.  These are internal catalog structure for keeping
  definitions DRY; they are NOT a new outward domain model.
- Scenarios: first-class physics contexts, each built from one or more packs.
- Mixed cases (e.g. dynamics context + kinematics motion follow-up) are
  expressed at the exercise level by setting a base scenario_id and adding
  extra skill codes via allowed_skill_codes.

Rule taxonomy reflected here:
- Core/broadly admissible:  kinematics.* for 1D constant-acceleration motion
- Vertical throw/top-height: kinematics.vertical_* for direct gravity formulas
- Subdomain formulas:       dynamics.* for horizontal friction problems
- Special-case shortcuts:   energy.kinetic_potential (valid only in specific
  vertical contexts; must NOT be globally available on any horizontal exercise)
"""

from __future__ import annotations

from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Scenario definition
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Scenario:
    """One physics context with its default admissible skill families."""

    id: str
    label: str                              # human-readable description
    allowed_skill_codes: tuple[str, ...]    # default admissible skill families


# ---------------------------------------------------------------------------
# Skill-code packs — reusable building blocks for composing scenarios
#
# These are internal catalog structure, not a new domain model.
# They keep scenario definitions DRY and make it easy for exercises
# to add a coherent set of skill families via allowed_skill_codes.
# ---------------------------------------------------------------------------

# Constant-acceleration 1D kinematics (v=v₀+at, s=v₀t+½at², v²=v₀²+2as, avg-v)
PACK_CONST_ACCEL_KINEMATICS: tuple[str, ...] = (
    "kinematics.velocity",
    "kinematics.displacement",
    "kinematics.v_squared",
    "kinematics.avg_velocity",
)

# Dedicated vertical throw / top-height kinematics (direct g formulas, no ay normalization)
PACK_VERTICAL_THROW_KINEMATICS: tuple[str, ...] = (
    "kinematics.vertical_velocity",
    "kinematics.vertical_displacement",
    "kinematics.vertical_v_squared",
)

# Horizontal-surface friction dynamics (Newton2, weight, normal, friction, net-force)
PACK_HORIZONTAL_FRICTION_DYNAMICS: tuple[str, ...] = (
    "dynamics.newton2",
    "dynamics.weight",
    "dynamics.normal_horizontal",
    "dynamics.friction",
    "dynamics.net_force_horizontal",
)

# Vertical-throw energy shortcut (½mv₀²=mgs, valid only at top point of vertical throw)
PACK_VERTICAL_THROW_ENERGY: tuple[str, ...] = (
    "energy.kinetic_potential",
)


# ---------------------------------------------------------------------------
# First-class scenario catalog — exactly 3 real physics contexts
#
# These represent genuine physical situations a future LLM classifier
# can target.  Mixed cases (e.g. "dynamics computes a, then kinematics
# finds s") are NOT first-class scenarios — they are expressed through
# exercise-level composition (base scenario + allowed_skill_codes).
# ---------------------------------------------------------------------------

# Pure 1D constant-acceleration kinematics.
# No energy shortcuts, no dynamics.
KINEMATICS_1D_CONST_ACCEL = Scenario(
    id="kinematics_1d_const_accel",
    label="1D constant-acceleration kinematics (no energy, no dynamics)",
    allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
)

# Vertical throw to the top point.
# Kinematics + the energy shortcut (KE → PE at max height).
VERTICAL_THROW_TO_TOP = Scenario(
    id="vertical_throw_to_top",
    label="Vertical throw to top point (direct g-based vertical kinematics + energy shortcut)",
    allowed_skill_codes=PACK_VERTICAL_THROW_KINEMATICS + PACK_VERTICAL_THROW_ENERGY,
)

# Horizontal rough surface — pure dynamics, object at rest or equilibrium.
# No kinematics, no energy.
HORIZONTAL_ROUGH_SURFACE = Scenario(
    id="horizontal_rough_surface",
    label="Horizontal rough surface dynamics (no kinematics, no energy)",
    allowed_skill_codes=PACK_HORIZONTAL_FRICTION_DYNAMICS,
)


# ---------------------------------------------------------------------------
# Registry — scenario_id -> Scenario
# ---------------------------------------------------------------------------

SCENARIO_CATALOG: dict[str, Scenario] = {
    s.id: s
    for s in [
        KINEMATICS_1D_CONST_ACCEL,
        VERTICAL_THROW_TO_TOP,
        HORIZONTAL_ROUGH_SURFACE,
    ]
}


def get_scenario(scenario_id: str) -> Scenario:
    """Look up a scenario by id. Raises KeyError for unknown ids."""
    return SCENARIO_CATALOG[scenario_id]


def get_all_scenario_ids() -> list[str]:
    """Return all known scenario ids (sorted for determinism)."""
    return sorted(SCENARIO_CATALOG.keys())
