"""Curated evaluation cases for llm_context extractor calibration.

This is a small, hand-written calibration set for the current prototype
scenarios. It is not intended to be comprehensive physics coverage.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype.path_discovery.scenarios import PACK_CONST_ACCEL_KINEMATICS


@dataclass(frozen=True)
class EvalCase:
    """One extractor evaluation case with expected structured output."""

    id: str
    statement: str
    expected_scenario_id: str
    expected_givens: dict[str, float] = field(default_factory=dict)
    expected_goal: str = ""
    expected_allowed_skill_codes: tuple[str, ...] = ()


@dataclass(frozen=True)
class FieldComparison:
    """Comparison result for one extracted field."""

    field_name: str
    expected: object
    actual: object
    passed: bool


@dataclass(frozen=True)
class EvalResult:
    """Per-case evaluation result."""

    case_id: str
    statement: str
    scenario_id: FieldComparison
    givens: FieldComparison
    goal: FieldComparison
    allowed_skill_codes: FieldComparison
    confidence: float | None
    notes: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return (
            self.scenario_id.passed
            and self.givens.passed
            and self.goal.passed
            and self.allowed_skill_codes.passed
        )


@dataclass(frozen=True)
class EvalSummary:
    """Aggregate summary across all eval cases."""

    total_cases: int
    passed_cases: int
    failed_cases: int
    scenario_matches: int
    givens_matches: int
    goal_matches: int
    allowed_skill_codes_matches: int


EVAL_CASES: tuple[EvalCase, ...] = (
    # ------------------------------------------------------------------
    # 1D constant-acceleration kinematics
    # ------------------------------------------------------------------
    EvalCase(
        id="kin_en_velocity_basic",
        statement="A car has v0=0 m/s, a=2 m/s^2, t=10 s. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 0.0, "a": 2.0, "t": 10.0},
        expected_goal="v",
    ),
    EvalCase(
        id="kin_gr_acceleration_basic",
        statement="Σώμα έχει v0=10 m/s, v=30 m/s, t=5 s. Να βρεθεί η επιτάχυνση a.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 10.0, "v": 30.0, "t": 5.0},
        expected_goal="a",
    ),
    EvalCase(
        id="kin_en_displacement_basic",
        statement="A particle has v0=5 m/s, a=3 m/s^2, t=4 s. Find displacement s.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 5.0, "a": 3.0, "t": 4.0},
        expected_goal="s",
    ),
    EvalCase(
        id="kin_gr_time_basic",
        statement="Σώμα με v0=12 m/s, a=-3 m/s^2, v=0 m/s. Βρες t.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 12.0, "a": -3.0, "v": 0.0},
        expected_goal="t",
    ),
    EvalCase(
        id="kin_en_initial_velocity",
        statement="A body has s=45 m, a=2 m/s^2, t=5 s. Find v0.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"s": 45.0, "a": 2.0, "t": 5.0},
        expected_goal="v0",
    ),
    EvalCase(
        id="kin_explicit_sparse",
        statement="v0=0, a=2. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 0.0, "a": 2.0},
        expected_goal="v",
    ),
    # ------------------------------------------------------------------
    # Vertical throw to top point
    # ------------------------------------------------------------------
    EvalCase(
        id="vert_en_height_basic",
        statement="A ball is thrown vertically upward with v0=20 m/s. Find the maximum height s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 20.0},
        expected_goal="s",
    ),
    EvalCase(
        id="vert_gr_height_basic",
        statement="Σε κατακόρυφη βολή δίνεται v0=30 m/s. Να βρεθεί το μέγιστο ύψος s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 30.0},
        expected_goal="s",
    ),
    EvalCase(
        id="vert_en_height_with_g",
        statement="In a vertical throw, v0=20 m/s and g=10 m/s^2. Find maximum height s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 20.0, "g": 10.0},
        expected_goal="s",
    ),
    EvalCase(
        id="vert_gr_find_v0",
        statement="Σε κατακόρυφη βολή το μέγιστο ύψος είναι s=20 m και g=10 m/s^2. Να βρεθεί η αρχική ταχύτητα v0.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"s": 20.0, "g": 10.0},
        expected_goal="v0",
    ),
    EvalCase(
        id="vert_en_find_g",
        statement="A body is thrown vertically upward. At maximum height s=45 m and initial speed v0=30 m/s. Find g.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"s": 45.0, "v0": 30.0},
        expected_goal="g",
    ),
    # ------------------------------------------------------------------
    # Horizontal rough-surface dynamics
    # ------------------------------------------------------------------
    EvalCase(
        id="rough_en_find_a",
        statement="A 10 kg block on a rough horizontal surface has mu=0.3, g=10 m/s^2, Fapp=50 N. Find a.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0},
        expected_goal="a",
    ),
    EvalCase(
        id="rough_gr_find_a",
        statement="Σώμα σε τραχεία οριζόντια επιφάνεια έχει m=10 kg, mu=0.3, g=10 m/s^2, Fapp=50 N. Βρες a.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0},
        expected_goal="a",
    ),
    EvalCase(
        id="rough_en_find_Fapp",
        statement="On a rough horizontal surface, m=5 kg, a=4 m/s^2, g=10 m/s^2, mu=0.2. Find Fapp.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 5.0, "a": 4.0, "g": 10.0, "mu": 0.2},
        expected_goal="Fapp",
    ),
    EvalCase(
        id="rough_en_find_mu",
        statement="On a rough horizontal surface, m=8 kg, a=5 m/s^2, g=10 m/s^2, Fapp=60 N. Find mu.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 8.0, "a": 5.0, "g": 10.0, "Fapp": 60.0},
        expected_goal="mu",
    ),
    EvalCase(
        id="rough_en_find_Fnet",
        statement="A 6 kg block on a rough horizontal surface has a=2 m/s^2. Find Fnet.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 6.0, "a": 2.0},
        expected_goal="Fnet",
    ),
    # ------------------------------------------------------------------
    # Mixed dynamics + kinematics via allowed_skill_codes additions
    # ------------------------------------------------------------------
    EvalCase(
        id="mixed_en_find_s",
        statement="A 10 kg block on a rough horizontal surface has f=40 N, Fapp=80 N, v0=0 m/s, t=5 s. Find displacement s.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "f": 40.0, "Fapp": 80.0, "v0": 0.0, "t": 5.0},
        expected_goal="s",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="mixed_gr_find_s",
        statement="Σώμα σε τραχεία οριζόντια επιφάνεια έχει f=40 N, Fapp=80 N, m=10 kg, v0=0 m/s, t=5 s. Βρες τη μετατόπιση s.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"f": 40.0, "Fapp": 80.0, "m": 10.0, "v0": 0.0, "t": 5.0},
        expected_goal="s",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="mixed_en_find_v",
        statement="A block on a rough horizontal surface has f=20 N, Fapp=50 N, m=10 kg, v0=0 m/s, t=3 s. Find v.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"f": 20.0, "Fapp": 50.0, "m": 10.0, "v0": 0.0, "t": 3.0},
        expected_goal="v",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
)


CORE_EVAL_CASES: tuple[EvalCase, ...] = EVAL_CASES


CHALLENGE_EVAL_CASES: tuple[EvalCase, ...] = (
    # ------------------------------------------------------------------
    # Noisy / more natural wording / reverse / unsupported challenge set
    # ------------------------------------------------------------------
    EvalCase(
        id="challenge_kin_en_noisy_extra_given",
        statement="A car starts with v0=0 m/s, accelerates at a=2 m/s^2 for t=10 s on a road where g=9.8 m/s^2. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 0.0, "a": 2.0, "t": 10.0},
        expected_goal="v",
    ),
    EvalCase(
        id="challenge_kin_gr_wordy_goal",
        statement="Σώμα κινείται με αρχική ταχύτητα v0=5 m/s και σταθερή επιτάχυνση a=3 m/s^2 για t=4 s. Να βρεθεί η τελική ταχύτητα.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 5.0, "a": 3.0, "t": 4.0},
        expected_goal="v",
    ),
    EvalCase(
        id="challenge_vert_en_highest_point_phrase",
        statement="A stone is thrown vertically upward with v0=18 m/s and eventually reaches its highest point. Find the height s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 18.0},
        expected_goal="s",
    ),
    EvalCase(
        id="challenge_vert_gr_with_redundant_v_zero",
        statement="Σε κατακόρυφη βολή δίνεται v0=20 m/s και στο ανώτερο σημείο v=0. Να βρεθεί το μέγιστο ύψος s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 20.0, "v": 0.0},
        expected_goal="s",
    ),
    EvalCase(
        id="challenge_rough_en_reverse_force",
        statement="A 5 kg block moves on a rough horizontal surface with acceleration a=4 m/s^2. Given g=10 m/s^2 and mu=0.2, find the applied force Fapp.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 5.0, "a": 4.0, "g": 10.0, "mu": 0.2},
        expected_goal="Fapp",
    ),
    EvalCase(
        id="challenge_rough_gr_reverse_mu",
        statement="Σώμα σε τραχεία οριζόντια επιφάνεια έχει m=8 kg, Fapp=60 N, a=5 m/s^2, g=10 m/s^2. Να βρεθεί ο συντελεστής τριβής mu.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 8.0, "Fapp": 60.0, "a": 5.0, "g": 10.0},
        expected_goal="mu",
    ),
    EvalCase(
        id="challenge_mixed_en_velocity_followup_wordy",
        statement="A 10 kg block on a rough horizontal surface experiences friction f=20 N and applied force Fapp=50 N. It starts from rest with v0=0 and moves for t=3 s. Find its velocity v.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "f": 20.0, "Fapp": 50.0, "v0": 0.0, "t": 3.0},
        expected_goal="v",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="challenge_mixed_gr_displacement_followup_wordy",
        statement="Σώμα m=10 kg σε τραχεία οριζόντια επιφάνεια δέχεται Fapp=80 N και τριβή f=40 N. Ξεκινά από ηρεμία με v0=0 και κινείται για t=5 s. Να βρεθεί η μετατόπιση s.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "Fapp": 80.0, "f": 40.0, "v0": 0.0, "t": 5.0},
        expected_goal="s",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="challenge_unsupported_en_pendulum_energy",
        statement="A pendulum swings from one point to another. Use conservation of energy to find its speed at the lowest point.",
        expected_scenario_id="",
        expected_givens={},
        expected_goal="",
        expected_allowed_skill_codes=(),
    ),
    EvalCase(
        id="challenge_unsupported_gr_oblique_projectile",
        statement="Σώμα εκτοξεύεται λοξά με αρχική ταχύτητα 20 m/s υπό γωνία 30 μοιρών. Να βρεθεί το μέγιστο ύψος.",
        expected_scenario_id="",
        expected_givens={},
        expected_goal="",
        expected_allowed_skill_codes=(),
    ),
)


ADVERSARIAL_EVAL_CASES: tuple[EvalCase, ...] = (
    # ------------------------------------------------------------------
    # Adversarial boundary cases for wrong-family enablement pressure
    # ------------------------------------------------------------------
    EvalCase(
        id="adversarial_rough_gr_find_a_no_motion",
        statement="Σώμα σε τραχεία οριζόντια επιφάνεια με m=10 kg, mu=0.2, g=10 m/s^2, Fapp=30 N. Να βρεθεί η επιτάχυνση a.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "mu": 0.2, "g": 10.0, "Fapp": 30.0},
        expected_goal="a",
    ),
    EvalCase(
        id="adversarial_mixed_gr_find_v_full_pack",
        statement="Σώμα σε τραχεία οριζόντια επιφάνεια με m=10 kg, f=20 N, Fapp=50 N, v0=0 m/s και t=3 s. Να βρεθεί η ταχύτητα v.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "f": 20.0, "Fapp": 50.0, "v0": 0.0, "t": 3.0},
        expected_goal="v",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="adversarial_mixed_en_find_s_full_pack",
        statement="A block on a rough horizontal surface has m=10 kg, f=40 N, Fapp=80 N, v0=0 m/s, and t=5 s. Find displacement s.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 10.0, "f": 40.0, "Fapp": 80.0, "v0": 0.0, "t": 5.0},
        expected_goal="s",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="adversarial_vertical_with_energy_wording",
        statement="A ball is thrown vertically upward with v0=20 m/s. Using energy ideas if helpful, find the maximum height s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 20.0},
        expected_goal="s",
    ),
    EvalCase(
        id="adversarial_kinematics_with_gravity_mention",
        statement="A car has v0=0 m/s, a=2 m/s^2, t=10 s, and assume g=9.8 m/s^2. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 0.0, "a": 2.0, "t": 10.0},
        expected_goal="v",
    ),
    EvalCase(
        id="adversarial_force_word_but_still_kinematics",
        statement="A force causes a particle to move in a straight line with constant acceleration a=3 m/s^2 from v0=2 m/s for t=4 s. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"a": 3.0, "v0": 2.0, "t": 4.0},
        expected_goal="v",
    ),
    EvalCase(
        id="adversarial_horizontal_with_height_word_but_dynamics_only",
        statement="A block on a rough horizontal surface has m=5 kg, mu=0.2, g=10 m/s^2, and Fapp=25 N. Ignore any height changes and find a.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 5.0, "mu": 0.2, "g": 10.0, "Fapp": 25.0},
        expected_goal="a",
    ),
    EvalCase(
        id="adversarial_unsupported_circular_motion",
        statement="Σώμα κινείται σε κυκλική τροχιά ακτίνας R με ταχύτητα v. Να βρεθεί η κεντρομόλος επιτάχυνση.",
        expected_scenario_id="",
        expected_givens={},
        expected_goal="",
        expected_allowed_skill_codes=(),
    ),
    EvalCase(
        id="adversarial_unsupported_two_phase_motion",
        statement="Σώμα κινείται πρώτα σε τραχεία επιφάνεια και μετά σε λείο επίπεδο. Να βρεθεί η ταχύτητα στο δεύτερο τμήμα.",
        expected_scenario_id="",
        expected_givens={},
        expected_goal="",
        expected_allowed_skill_codes=(),
    ),
    EvalCase(
        id="adversarial_vertical_reverse_v0",
        statement="Σε κατακόρυφη βολή το μέγιστο ύψος είναι s=20 m και g=10 m/s^2. Να βρεθεί v0.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"s": 20.0, "g": 10.0},
        expected_goal="v0",
    ),
)


IN_SCOPE_STRESS_EVAL_CASES: tuple[EvalCase, ...] = (
    # ------------------------------------------------------------------
    # Harder supported cases within the current scenario catalog
    # ------------------------------------------------------------------
    EvalCase(
        id="in_scope_kin_rest_paraphrase",
        statement="A car starts from rest and moves with constant acceleration a=3 m/s^2 for t=6 s. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 0.0, "a": 3.0, "t": 6.0},
        expected_goal="v",
    ),
    EvalCase(
        id="in_scope_kin_comes_to_rest",
        statement="A body moves with initial speed v0=12 m/s and constant acceleration a=-3 m/s^2 until it comes to rest. Find t.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 12.0, "a": -3.0, "v": 0.0},
        expected_goal="t",
    ),
    EvalCase(
        id="in_scope_kin_wordy_displacement",
        statement="A particle has initial velocity v0=4 m/s and constant acceleration a=2 m/s^2 for t=5 s. Determine the displacement.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 4.0, "a": 2.0, "t": 5.0},
        expected_goal="s",
    ),
    EvalCase(
        id="in_scope_vertical_momentarily_at_rest",
        statement="A stone is thrown vertically upward with v0=18 m/s and is momentarily at rest at the top point. Find the maximum height s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 18.0},
        expected_goal="s",
    ),
    EvalCase(
        id="in_scope_vertical_reverse_v0",
        statement="In a vertical throw, the maximum height is s=12.8 m and g=10 m/s^2. Find the initial speed v0.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"s": 12.8, "g": 10.0},
        expected_goal="v0",
    ),
    EvalCase(
        id="in_scope_vertical_extra_mass",
        statement="A ball is thrown vertically upward with v0=20 m/s. Take g=10 m/s^2 and m=2 kg. Find the maximum height s.",
        expected_scenario_id="vertical_throw_to_top",
        expected_givens={"v0": 20.0, "g": 10.0},
        expected_goal="s",
    ),
    EvalCase(
        id="in_scope_rough_reverse_force",
        statement="A 4 kg block on a rough horizontal surface has acceleration a=3 m/s^2, g=10 m/s^2, and mu=0.25. Find Fapp.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 4.0, "a": 3.0, "g": 10.0, "mu": 0.25},
        expected_goal="Fapp",
    ),
    EvalCase(
        id="in_scope_rough_reverse_mu_greek",
        statement="Σώμα σε τραχεία οριζόντια επιφάνεια έχει m=6 kg, Fapp=42 N, a=4 m/s^2 και g=10 m/s^2. Να βρεθεί ο συντελεστής τριβής mu.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 6.0, "Fapp": 42.0, "a": 4.0, "g": 10.0},
        expected_goal="mu",
    ),
    EvalCase(
        id="in_scope_mixed_velocity_variation",
        statement="A block on a rough horizontal surface is pulled with Fapp=60 N, experiences friction f=20 N, has mass m=10 kg, and starts from rest. After t=4 s, find its speed v.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"Fapp": 60.0, "f": 20.0, "m": 10.0, "t": 4.0},
        expected_goal="v",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="in_scope_mixed_displacement_greek",
        statement="Σώμα m=8 kg σε τραχεία οριζόντια επιφάνεια δέχεται Fapp=50 N και τριβή f=18 N. Ξεκινά από ηρεμία και κινείται για t=5 s. Να βρεθεί η μετατόπιση s.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 8.0, "Fapp": 50.0, "f": 18.0, "t": 5.0},
        expected_goal="s",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
    EvalCase(
        id="in_scope_kin_angle_reference_supported",
        statement="A car moves in one dimension and the diagram marks an angle of 0 degrees. Given v0=0 m/s, a=2 m/s^2, and t=10 s. Find v.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v0": 0.0, "a": 2.0, "t": 10.0},
        expected_goal="v",
    ),
    EvalCase(
        id="in_scope_kin_reverse_v0_wordy",
        statement="A body reaches final speed v=18 m/s after moving with constant acceleration a=3 m/s^2 for t=6 s. Determine the initial speed v0.",
        expected_scenario_id="kinematics_1d_const_accel",
        expected_givens={"v": 18.0, "a": 3.0, "t": 6.0},
        expected_goal="v0",
    ),
    EvalCase(
        id="in_scope_rough_motion_wording_no_extra_pack",
        statement="A block moves on a rough horizontal surface with m=5 kg, mu=0.2, g=10 m/s^2, and Fapp=30 N. Determine its acceleration a.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 5.0, "mu": 0.2, "g": 10.0, "Fapp": 30.0},
        expected_goal="a",
    ),
    EvalCase(
        id="in_scope_mixed_direct_fnet_displacement",
        statement="A 5 kg block on a rough horizontal surface has Fnet=15 N, starts from rest with v0=0 m/s, and moves for t=4 s. Find displacement s.",
        expected_scenario_id="horizontal_rough_surface",
        expected_givens={"m": 5.0, "Fnet": 15.0, "v0": 0.0, "t": 4.0},
        expected_goal="s",
        expected_allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    ),
)


def get_eval_cases() -> list[EvalCase]:
    """Return a copy of the stable core regression eval cases."""
    return list(CORE_EVAL_CASES)


def get_core_eval_cases() -> list[EvalCase]:
    """Return a copy of the stable core regression eval cases."""
    return list(CORE_EVAL_CASES)


def get_challenge_eval_cases() -> list[EvalCase]:
    """Return a copy of the separate challenge eval cases."""
    return list(CHALLENGE_EVAL_CASES)


def get_adversarial_eval_cases() -> list[EvalCase]:
    """Return a copy of the separate adversarial eval cases."""
    return list(ADVERSARIAL_EVAL_CASES)


def get_in_scope_stress_eval_cases() -> list[EvalCase]:
    """Return a copy of the separate harder in-scope eval cases."""
    return list(IN_SCOPE_STRESS_EVAL_CASES)


def get_all_eval_cases() -> list[EvalCase]:
    """Return a combined copy of all current eval sets."""
    return list(
        CORE_EVAL_CASES
        + CHALLENGE_EVAL_CASES
        + ADVERSARIAL_EVAL_CASES
        + IN_SCOPE_STRESS_EVAL_CASES
    )
