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

Rule taxonomy reflected here:
- Core/broadly admissible:  kinematics.* for 1D constant-acceleration motion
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
# Scenario catalog
# ---------------------------------------------------------------------------

# Pure 1D constant-acceleration kinematics.
# No energy shortcuts, no dynamics.
KINEMATICS_1D_CONST_ACCEL = Scenario(
    id="kinematics_1d_const_accel",
    label="1D constant-acceleration kinematics (no energy, no dynamics)",
    allowed_skill_codes=(
        "kinematics.velocity",
        "kinematics.displacement",
        "kinematics.v_squared",
        "kinematics.avg_velocity",
    ),
)

# Vertical throw to the top point.
# Kinematics + the energy shortcut (KE → PE at max height).
VERTICAL_THROW_TO_TOP = Scenario(
    id="vertical_throw_to_top",
    label="Vertical throw to top point (kinematics + energy shortcut)",
    allowed_skill_codes=(
        "kinematics.velocity",
        "kinematics.displacement",
        "kinematics.v_squared",
        "kinematics.avg_velocity",
        "energy.kinetic_potential",
    ),
)

# Horizontal rough surface — pure dynamics, object at rest or equilibrium.
# No kinematics, no energy.
HORIZONTAL_ROUGH_SURFACE = Scenario(
    id="horizontal_rough_surface",
    label="Horizontal rough surface dynamics (no kinematics, no energy)",
    allowed_skill_codes=(
        "dynamics.newton2",
        "dynamics.weight",
        "dynamics.normal_horizontal",
        "dynamics.friction",
        "dynamics.net_force_horizontal",
    ),
)

# Horizontal rough surface with motion — dynamics + kinematics.
# Dynamics computes a, then kinematics finds v, s, t, etc.
# Energy shortcut is NOT admissible (horizontal, not vertical).
HORIZONTAL_ROUGH_SURFACE_WITH_MOTION = Scenario(
    id="horizontal_rough_surface_with_motion",
    label="Horizontal rough surface with motion (dynamics + kinematics)",
    allowed_skill_codes=(
        "dynamics.newton2",
        "dynamics.weight",
        "dynamics.normal_horizontal",
        "dynamics.friction",
        "dynamics.net_force_horizontal",
        "kinematics.velocity",
        "kinematics.displacement",
        "kinematics.v_squared",
        "kinematics.avg_velocity",
    ),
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
        HORIZONTAL_ROUGH_SURFACE_WITH_MOTION,
    ]
}


def get_scenario(scenario_id: str) -> Scenario:
    """Look up a scenario by id. Raises KeyError for unknown ids."""
    return SCENARIO_CATALOG[scenario_id]


def get_all_scenario_ids() -> list[str]:
    """Return all known scenario ids (sorted for determinism)."""
    return sorted(SCENARIO_CATALOG.keys())
