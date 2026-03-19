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


def get_eval_cases() -> list[EvalCase]:
    """Return a copy of the curated eval cases."""
    return list(EVAL_CASES)
