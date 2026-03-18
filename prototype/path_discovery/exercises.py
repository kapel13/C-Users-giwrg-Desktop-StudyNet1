"""
Controlled prototype exercises for validating the BFS path discovery engine.

Why these 6 fixtures:
1. ex_vertical_throw_s   — multi-path branching, 1-step optimal + 2-step alternatives
2. ex_simple_velocity    — one-step baseline, sanity check
3. ex_stopping_time      — different goal (t), multiple valid paths
4. ex_find_acceleration  — tests that rules not leading to goal don't corrupt output
5. ex_vertical_throw_t   — multi-goal scenario part 1 (same source, goal=t)
6. ex_vertical_throw_s2  — multi-goal scenario part 2 (same source, goal=s)
   (Multi-goal represented as two separate ExerciseCase entries, NOT a special engine API)

All exercises are tightly controlled, numeric only, directly useful for pytest assertions.
"""

from __future__ import annotations

from prototype.path_discovery.models import ExerciseCase


# ---------------------------------------------------------------------------
# Exercise 1 — Vertical throw: find max height (s)
# Givens: v₀=20, a=-10, v=0. Goal: s.
# Expected paths:
#   [kin_vsq_solve_s]                          (1 step, optimal)
#   [kin_vel_solve_t, kin_disp_solve_s]         (2 steps)
#   [kin_vel_solve_t, kin_vsq_solve_s]          (2 steps, redundant t)
#   [kin_vel_solve_t, kin_avg_solve_s]          (2 steps)
# Energy path appears ONLY if g is in givens.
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
)


# ---------------------------------------------------------------------------
# Exercise 2 — Simple velocity (one-step)
# Givens: v₀=0, a=2, t=10. Goal: v.
# Expected: v = 0 + 2·10 = 20.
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
        "kin_disp_solve_s -> energy_kp_solve_g -> kin_avg_solve_v",
        "kin_disp_solve_s -> energy_kp_solve_g -> kin_vel_solve_v",
        "kin_disp_solve_s -> energy_kp_solve_g -> kin_vsq_solve_v",
    ],
    notes="Single-step optimal. Multi-step paths also valid via displacement.",
)


# ---------------------------------------------------------------------------
# Exercise 3 — Stopping time
# Givens: v₀=10, a=-2, v=0. Goal: t.
# Expected: t = (0-10)/(-2) = 5.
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
        "kin_vsq_solve_s -> energy_kp_solve_g -> kin_avg_solve_t",
        "kin_vsq_solve_s -> energy_kp_solve_g -> kin_vel_solve_t",
    ],
    notes="Multiple paths expected — e.g. via v_squared→s then avg_velocity→t.",
)


# ---------------------------------------------------------------------------
# Exercise 4 — Find acceleration
# Givens: v₀=10, v=30, t=5. Goal: a.
# Expected: a = (30-10)/5 = 4.
# Tests that applicable-but-unhelpful rules (e.g. displacement→s) don't
# prevent finding the correct paths.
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
        "kin_avg_solve_s -> energy_kp_solve_g -> kin_disp_solve_a",
        "kin_avg_solve_s -> energy_kp_solve_g -> kin_vel_solve_a",
        "kin_avg_solve_s -> energy_kp_solve_g -> kin_vsq_solve_a",
    ],
    notes="Some rules (avg_vel→s, etc.) fire but don't lead directly to a. "
          "Engine should still find the 1-step path.",
)


# ---------------------------------------------------------------------------
# Exercise 5a & 5b — Multi-goal scenario (two ζητούμενα)
# Source: v₀=30, a=-10, v=0.
# Goal A: t (χρόνος), Goal B: s (απόσταση).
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
        "kin_vsq_solve_s -> energy_kp_solve_g -> kin_avg_solve_t",
        "kin_vsq_solve_s -> energy_kp_solve_g -> kin_vel_solve_t",
    ],
    notes="Part (α) of two-part problem.",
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
)


# ---------------------------------------------------------------------------
# Exercise with energy path (g explicitly provided)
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
    notes="Energy path appears because g is explicitly provided.",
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
]


def get_all_exercises() -> list[ExerciseCase]:
    """Return all prototype exercise fixtures."""
    return list(ALL_EXERCISES)
