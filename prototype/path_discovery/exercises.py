"""
Controlled prototype exercises for validating the BFS path discovery engine.

Why these 11 fixtures:
1. ex_vertical_throw_s   — multi-path branching, 1-step optimal + 2-step alternatives
2. ex_simple_velocity    — one-step baseline, sanity check
3. ex_stopping_time      — different goal (t), multiple valid paths
4. ex_find_acceleration  — tests that rules not leading to goal don't corrupt output
5. ex_vertical_throw_t   — multi-goal scenario part 1 (same source, goal=t)
6. ex_vertical_throw_s2  — multi-goal scenario part 2 (same source, goal=s)
   (Multi-goal represented as two separate ExerciseCase entries, NOT a special engine API)
7. ex_vertical_throw_with_g — vertical throw with g, energy path expected
8. ex_dyn_rough_surface_find_a — full dynamics chain: w→N→f→Fnet→a
9. ex_dyn_find_Fapp — branch-merge dynamics
10. ex_dyn_kinematics_displacement — cross-domain: dynamics→kinematics (composition)
11. ex_dyn_find_mu — reverse problem: find friction coefficient

Scenario scoping:
- Pure kinematics exercises use kinematics_1d_const_accel (no energy, no dynamics)
- Vertical throw with g uses vertical_throw_to_top (kinematics + energy)
- Pure dynamics exercises use horizontal_rough_surface (no kinematics, no energy)
- Cross-domain exercises (dynamics + kinematics) use horizontal_rough_surface as
  the base scenario, plus PACK_CONST_ACCEL_KINEMATICS via allowed_skill_codes.
  This is composition, not a separate first-class scenario.

All exercises are tightly controlled, numeric only, directly useful for pytest assertions.
expected_path_signatures reflect what the scoped engine produces (not the unscoped engine).
"""

from __future__ import annotations

from prototype.path_discovery.models import ExerciseCase
from prototype.path_discovery.scenarios import PACK_CONST_ACCEL_KINEMATICS


# ---------------------------------------------------------------------------
# Exercise 1 — Vertical throw: find max height (s)
# Givens: v₀=20, a=-10, v=0. Goal: s.
# Scenario: kinematics_1d_const_accel (g not in givens, energy can't fire)
# Expected paths (kinematics only):
#   [kin_vsq_solve_s]                          (1 step, optimal)
#   [kin_vel_solve_t, kin_disp_solve_s]         (2 steps)
#   [kin_vel_solve_t, kin_vsq_solve_s]          (2 steps, redundant t)
#   [kin_vel_solve_t, kin_avg_solve_s]          (2 steps)
# ---------------------------------------------------------------------------

ex_vertical_throw_s = ExerciseCase(
    id="vertical_throw_s",
    title="Κατακόρυφη βολή — βρες μέγιστο ύψος",
    description=(
        "Σώμα εκτοξεύεται κατακόρυφα με v₀=20 m/s, a=-10 m/s², "
        "τελική ταχύτητα v=0. Βρες τη μετατόπιση s."
    ),
    givens={"v0": 20.0, "a": -10.0, "v": 0.0},
    goal="s",
    expected_value=20.0,
    expected_path_signatures=[
        "kin_vsq_solve_s",
        "kin_vel_solve_t -> kin_disp_solve_s",
        "kin_vel_solve_t -> kin_vsq_solve_s",
        "kin_vel_solve_t -> kin_avg_solve_s",
    ],
    notes="Energy path (energy_kp_solve_s) appears only if g=10 is in givens. "
          "Shortest path count without g: 1.",
    scenario_id="kinematics_1d_const_accel",
)


# ---------------------------------------------------------------------------
# Exercise 2 — Simple velocity (one-step)
# Givens: v₀=0, a=2, t=10. Goal: v.
# Scenario: kinematics_1d_const_accel
# Expected: v = 0 + 2·10 = 20.
# Note: without energy scoping, extra paths via energy_kp_solve_g appeared;
#       with scoping, only pure kinematics paths remain.
# ---------------------------------------------------------------------------

ex_simple_velocity = ExerciseCase(
    id="simple_velocity",
    title="Ευθύγραμμη ομαλά επιταχυνόμενη — βρες τελική ταχύτητα",
    description=(
        "Αυτοκίνητο ξεκινά από ηρεμία (v₀=0), a=2 m/s², t=10 s. Βρες v."
    ),
    givens={"v0": 0.0, "a": 2.0, "t": 10.0},
    goal="v",
    expected_value=20.0,
    expected_path_signatures=[
        "kin_vel_solve_v",
        "kin_disp_solve_s -> kin_avg_solve_v",
        "kin_disp_solve_s -> kin_vel_solve_v",
        "kin_disp_solve_s -> kin_vsq_solve_v",
    ],
    notes="Single-step optimal. Multi-step paths via displacement. "
          "Energy paths excluded by kinematics_1d_const_accel scope.",
    scenario_id="kinematics_1d_const_accel",
)


# ---------------------------------------------------------------------------
# Exercise 3 — Stopping time
# Givens: v₀=10, a=-2, v=0. Goal: t.
# Scenario: kinematics_1d_const_accel
# Expected: t = (0-10)/(-2) = 5.
# Note: energy-derived paths (via energy_kp_solve_g) excluded by scoping.
# ---------------------------------------------------------------------------

ex_stopping_time = ExerciseCase(
    id="stopping_time",
    title="Χρόνος ακινητοποίησης",
    description=(
        "Σώμα κινείται με v₀=10 m/s, a=-2 m/s². Πότε σταματά (v=0);"
    ),
    givens={"v0": 10.0, "a": -2.0, "v": 0.0},
    goal="t",
    expected_value=5.0,
    expected_path_signatures=[
        "kin_vel_solve_t",
        "kin_vsq_solve_s -> kin_avg_solve_t",
        "kin_vsq_solve_s -> kin_vel_solve_t",
    ],
    notes="Multiple paths expected — e.g. via v_squared→s then avg_velocity→t. "
          "Energy paths excluded by kinematics_1d_const_accel scope.",
    scenario_id="kinematics_1d_const_accel",
)


# ---------------------------------------------------------------------------
# Exercise 4 — Find acceleration
# Givens: v₀=10, v=30, t=5. Goal: a.
# Scenario: kinematics_1d_const_accel
# Expected: a = (30-10)/5 = 4.
# Note: energy-derived paths excluded by scoping.
# ---------------------------------------------------------------------------

ex_find_acceleration = ExerciseCase(
    id="find_acceleration",
    title="Βρες επιτάχυνση",
    description=(
        "Σώμα: v₀=10 m/s, v=30 m/s, t=5 s. Βρες την επιτάχυνση."
    ),
    givens={"v0": 10.0, "v": 30.0, "t": 5.0},
    goal="a",
    expected_value=4.0,
    expected_path_signatures=[
        "kin_vel_solve_a",
        "kin_avg_solve_s -> kin_disp_solve_a",
        "kin_avg_solve_s -> kin_vel_solve_a",
        "kin_avg_solve_s -> kin_vsq_solve_a",
    ],
    notes="Some rules (avg_vel→s, etc.) fire but don't lead directly to a. "
          "Engine should still find the 1-step path. "
          "Energy paths excluded by kinematics_1d_const_accel scope.",
    scenario_id="kinematics_1d_const_accel",
)


# ---------------------------------------------------------------------------
# Exercise 5a & 5b — Multi-goal scenario (two ζητούμενα)
# Source: v₀=30, a=-10, v=0.
# Goal A: t (χρόνος), Goal B: s (απόσταση).
# Scenario: kinematics_1d_const_accel
# Represented as two separate ExerciseCase entries.
# ---------------------------------------------------------------------------

ex_multi_goal_t = ExerciseCase(
    id="multi_goal_t",
    title="Δύο ζητούμενα — (α) χρόνος",
    description=(
        "v₀=30 m/s, a=-10 m/s², v=0. "
        "Βρες τον χρόνο μέχρι να σταματήσει."
    ),
    givens={"v0": 30.0, "a": -10.0, "v": 0.0},
    goal="t",
    expected_value=3.0,
    expected_path_signatures=[
        "kin_vel_solve_t",
        "kin_vsq_solve_s -> kin_avg_solve_t",
        "kin_vsq_solve_s -> kin_vel_solve_t",
    ],
    notes="Part (α) of two-part problem. "
          "Energy paths excluded by kinematics_1d_const_accel scope.",
    scenario_id="kinematics_1d_const_accel",
)

ex_multi_goal_s = ExerciseCase(
    id="multi_goal_s",
    title="Δύο ζητούμενα — (β) απόσταση",
    description=(
        "v₀=30 m/s, a=-10 m/s², v=0. "
        "Βρες την απόσταση που διάνυσε."
    ),
    givens={"v0": 30.0, "a": -10.0, "v": 0.0},
    goal="s",
    expected_value=45.0,
    expected_path_signatures=[
        "kin_vsq_solve_s",
        "kin_vel_solve_t -> kin_disp_solve_s",
        "kin_vel_solve_t -> kin_avg_solve_s",
        "kin_vel_solve_t -> kin_vsq_solve_s",
    ],
    notes="Part (β) of two-part problem. Same givens, different goal.",
    scenario_id="kinematics_1d_const_accel",
)


# ---------------------------------------------------------------------------
# Exercise with energy path (g explicitly provided)
# Scenario: vertical_throw_to_top (kinematics + energy shortcut)
# ---------------------------------------------------------------------------

ex_vertical_throw_with_g = ExerciseCase(
    id="vertical_throw_with_g",
    title="Κατακόρυφη βολή με g — ενεργειακή μέθοδος",
    description=(
        "v₀=20 m/s, a=-10 m/s², v=0, g=10 m/s². Βρες s. "
        "Η ενεργειακή μέθοδος πρέπει να εμφανιστεί ως valid path."
    ),
    givens={"v0": 20.0, "a": -10.0, "v": 0.0, "g": 10.0},
    goal="s",
    expected_value=20.0,
    expected_path_signatures=[
        "kin_vsq_solve_s",
        "energy_kp_solve_s",
        "kin_vel_solve_t -> kin_disp_solve_s",
        "kin_vel_solve_t -> kin_avg_solve_s",
        "kin_vel_solve_t -> kin_vsq_solve_s",
        "kin_vel_solve_t -> energy_kp_solve_s",
    ],
    notes="Energy path appears because g is explicitly provided "
          "and scenario allows energy.kinetic_potential.",
    scenario_id="vertical_throw_to_top",
)


# ---------------------------------------------------------------------------
# Exercise 8 — Dynamics: rough surface, find acceleration
# Scenario: horizontal_rough_surface (dynamics only)
# Full chain: w→N→f→Fnet→a
# Givens: m=10, g=10, μ=0.3, Fapp=50.  Goal: a.
# w=100, N=100, f=30, Fnet=20, a=2.
# ---------------------------------------------------------------------------

ex_dyn_rough_surface_find_a = ExerciseCase(
    id="dyn_rough_surface_find_a",
    title="Δυναμική — τραχεία επιφάνεια, βρες επιτάχυνση",
    description=(
        "Σώμα m=10 kg σε τραχεία οριζόντια επιφάνεια (μ=0.3, g=10 m/s²). "
        "Ασκείται Fapp=50 N. Βρες την επιτάχυνση a."
    ),
    givens={"m": 10.0, "g": 10.0, "mu": 0.3, "Fapp": 50.0},
    goal="a",
    expected_value=2.0,
    expected_path_signatures=[
        "dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_friction_solve_f -> dyn_netf_solve_Fnet -> dyn_n2_solve_a",
    ],
    notes="Full chain: w→N→f→Fnet→a (5 steps). Single path — no ordering freedom.",
    scenario_id="horizontal_rough_surface",
)


# ---------------------------------------------------------------------------
# Exercise 9 — Dynamics: find applied force (branch-merge)
# Scenario: horizontal_rough_surface (dynamics only)
# Newton2 ∥ weight chain → Fapp
# Givens: m=5, a=4, g=10, μ=0.2.  Goal: Fapp.
# Fnet=20, w=50, N=50, f=10, Fapp=30.
# ---------------------------------------------------------------------------

ex_dyn_find_Fapp = ExerciseCase(
    id="dyn_find_Fapp",
    title="Δυναμική — βρες ασκούμενη δύναμη",
    description=(
        "Σώμα m=5 kg, a=4 m/s², g=10 m/s², μ=0.2. "
        "Βρες τη δύναμη Fapp που ασκείται."
    ),
    givens={"m": 5.0, "a": 4.0, "g": 10.0, "mu": 0.2},
    goal="Fapp",
    expected_value=30.0,
    expected_path_signatures=[
        "dyn_n2_solve_Fnet -> dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_friction_solve_f -> dyn_netf_solve_Fapp",
        "dyn_weight_solve_w -> dyn_n2_solve_Fnet -> dyn_normal_solve_N -> dyn_friction_solve_f -> dyn_netf_solve_Fapp",
        "dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_n2_solve_Fnet -> dyn_friction_solve_f -> dyn_netf_solve_Fapp",
        "dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_friction_solve_f -> dyn_n2_solve_Fnet -> dyn_netf_solve_Fapp",
    ],
    notes="Branch-merge: Newton2 (Fnet) ∥ weight chain (w→N→f) → Fapp. "
          "4 paths from different orderings of independent branches.",
    scenario_id="horizontal_rough_surface",
)


# ---------------------------------------------------------------------------
# Exercise 10 — Dynamics → Kinematics: find displacement (cross-domain)
# Composition: horizontal_rough_surface + kinematics pack via allowed_skill_codes
# This is NOT a separate first-class scenario — it is a dynamics context with
# kinematics families added at the exercise level for the motion follow-up.
# Givens: f=40, Fapp=80, m=10, v0=0, t=5.  Goal: s.
# Fnet=Fapp-f=40, a=Fnet/m=4, s=v₀t+½at²=50.
# Note: g NOT in givens to avoid energy_kp_solve_s spurious path.
# ---------------------------------------------------------------------------

ex_dyn_kinematics_displacement = ExerciseCase(
    id="dyn_kinematics_displacement",
    title="Δυναμική → Κινηματική — βρες μετατόπιση",
    description=(
        "Σώμα m=10 kg, τριβή f=40 N, Fapp=80 N, v₀=0, t=5 s. "
        "Βρες τη μετατόπιση s."
    ),
    givens={"f": 40.0, "Fapp": 80.0, "m": 10.0, "v0": 0.0, "t": 5.0},
    goal="s",
    expected_value=50.0,
    expected_path_signatures=[
        "dyn_netf_solve_Fnet -> dyn_n2_solve_a -> kin_disp_solve_s",
        "dyn_netf_solve_Fnet -> dyn_n2_solve_a -> kin_vel_solve_v -> kin_disp_solve_s",
        "dyn_netf_solve_Fnet -> dyn_n2_solve_a -> kin_vel_solve_v -> kin_vsq_solve_s",
        "dyn_netf_solve_Fnet -> dyn_n2_solve_a -> kin_vel_solve_v -> kin_avg_solve_s",
    ],
    notes="Cross-domain via composition: base scenario horizontal_rough_surface "
          "plus kinematics pack. Not a first-class mixed scenario. "
          "g not in givens — avoids energy_kp_solve_s spurious path.",
    scenario_id="horizontal_rough_surface",
    allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
)


# ---------------------------------------------------------------------------
# Exercise 11 — Dynamics: find friction coefficient (reverse problem)
# Scenario: horizontal_rough_surface (dynamics only)
# Givens: m=8, g=10, Fapp=60, a=5.  Goal: mu.
# Fnet=40, f=20, w=80, N=80, μ=0.25.
# ---------------------------------------------------------------------------

ex_dyn_find_mu = ExerciseCase(
    id="dyn_find_mu",
    title="Δυναμική — βρες συντελεστή τριβής",
    description=(
        "Σώμα m=8 kg, Fapp=60 N, a=5 m/s², g=10 m/s². "
        "Βρες τον συντελεστή τριβής μ."
    ),
    givens={"m": 8.0, "g": 10.0, "Fapp": 60.0, "a": 5.0},
    goal="mu",
    expected_value=0.25,
    expected_path_signatures=[
        "dyn_n2_solve_Fnet -> dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_netf_solve_f -> dyn_friction_solve_mu",
        "dyn_n2_solve_Fnet -> dyn_weight_solve_w -> dyn_netf_solve_f -> dyn_normal_solve_N -> dyn_friction_solve_mu",
        "dyn_n2_solve_Fnet -> dyn_netf_solve_f -> dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_friction_solve_mu",
        "dyn_weight_solve_w -> dyn_n2_solve_Fnet -> dyn_normal_solve_N -> dyn_netf_solve_f -> dyn_friction_solve_mu",
        "dyn_weight_solve_w -> dyn_n2_solve_Fnet -> dyn_netf_solve_f -> dyn_normal_solve_N -> dyn_friction_solve_mu",
        "dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_n2_solve_Fnet -> dyn_netf_solve_f -> dyn_friction_solve_mu",
    ],
    notes="Reverse problem: Fnet=m·a, f=Fapp-Fnet, w=m·g, N=w, μ=f/N. "
          "6 paths from different orderings of independent branches.",
    scenario_id="horizontal_rough_surface",
)


# ---------------------------------------------------------------------------
# Convenience: all exercises
# ---------------------------------------------------------------------------

ALL_EXERCISES: list[ExerciseCase] = [
    ex_vertical_throw_s,
    ex_simple_velocity,
    ex_stopping_time,
    ex_find_acceleration,
    ex_multi_goal_t,
    ex_multi_goal_s,
    ex_vertical_throw_with_g,
    ex_dyn_rough_surface_find_a,
    ex_dyn_find_Fapp,
    ex_dyn_kinematics_displacement,
    ex_dyn_find_mu,
]


def get_all_exercises() -> list[ExerciseCase]:
    """Return all prototype exercise fixtures."""
    return list(ALL_EXERCISES)
