"""Focused tests for redundant/extra givens unlocking alternate valid methods.

These tests answer a specific design question:
if a statement contains more givens than the minimum needed, can the scoped
engine exploit those extra facts to find alternative or shorter valid paths?

This matters for the StudyNet architecture because:
- llm_context keeps givens as a high-recall fact layer
- scenario_id + allowed_skill_codes constrain the admissible rule families
- the deterministic engine should then discover any valid method unlocked by
  the extra in-scope givens, rather than ignoring them
"""

from __future__ import annotations

from prototype.path_discovery.engine import discover_exercise_paths
from prototype.path_discovery.models import ExerciseCase
from prototype.path_discovery.scenarios import PACK_CONST_ACCEL_KINEMATICS
from prototype.path_discovery.skill_rules import get_all_skill_variants


VARIANTS = get_all_skill_variants()


def run_exercise(exercise: ExerciseCase):
    """Run scoped discovery for a controlled exercise fixture."""
    return discover_exercise_paths(exercise, VARIANTS)


def test_vertical_throw_extra_g_unlocks_energy_shortcut():
    """Adding g unlocks h-based energy detours that do not exist in the lean version."""
    lean = ExerciseCase(
        id="lean_vertical_s",
        title="",
        description="",
        givens={"v0": 20.0, "a": -10.0, "v": 0.0},
        goal="s",
        scenario_id="vertical_throw_to_top",
    )
    enriched = ExerciseCase(
        id="enriched_vertical_s",
        title="",
        description="",
        givens={"v0": 20.0, "a": -10.0, "v": 0.0, "g": 10.0},
        goal="s",
        scenario_id="vertical_throw_to_top",
    )

    lean_tree = run_exercise(lean)
    enriched_tree = run_exercise(enriched)

    lean_signatures = {path.signature for path in lean_tree.paths}
    enriched_signatures = {path.signature for path in enriched_tree.paths}

    assert not any("energy_kp_solve_h" in signature for signature in lean_signatures)
    assert any("energy_kp_solve_h" in signature for signature in enriched_signatures)
    assert "kin_vel_solve_t -> energy_kp_solve_h -> kin_disp_solve_s" in enriched_signatures
    assert enriched_tree.path_count > lean_tree.path_count


def test_rough_surface_extra_fnet_unlocks_direct_acceleration_path():
    """Adding Fnet lets the student solve acceleration directly and opens extra valid routes."""
    lean = ExerciseCase(
        id="lean_rough_a",
        title="",
        description="",
        givens={"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0},
        goal="a",
        scenario_id="horizontal_rough_surface",
    )
    enriched = ExerciseCase(
        id="enriched_rough_a",
        title="",
        description="",
        givens={"m": 10.0, "mu": 0.3, "g": 10.0, "Fapp": 50.0, "Fnet": 20.0},
        goal="a",
        scenario_id="horizontal_rough_surface",
    )

    lean_tree = run_exercise(lean)
    enriched_tree = run_exercise(enriched)
    enriched_signatures = {path.signature for path in enriched_tree.paths}

    assert lean_tree.path_count == 1
    assert lean_tree.paths[0].signature == (
        "dyn_weight_solve_w -> dyn_normal_solve_N -> dyn_friction_solve_f "
        "-> dyn_netf_solve_Fnet -> dyn_n2_solve_a"
    )

    assert "dyn_n2_solve_a" in enriched_signatures
    assert enriched_tree.path_count > lean_tree.path_count
    assert min(path.length for path in enriched_tree.paths) < lean_tree.paths[0].length


def test_reverse_force_extra_friction_unlocks_shorter_applied_force_solution():
    """Adding explicit f lets the student bypass the weight/normal/friction chain."""
    lean = ExerciseCase(
        id="lean_find_Fapp",
        title="",
        description="",
        givens={"m": 5.0, "a": 4.0, "g": 10.0, "mu": 0.2},
        goal="Fapp",
        scenario_id="horizontal_rough_surface",
    )
    enriched = ExerciseCase(
        id="enriched_find_Fapp",
        title="",
        description="",
        givens={"m": 5.0, "a": 4.0, "g": 10.0, "mu": 0.2, "f": 10.0},
        goal="Fapp",
        scenario_id="horizontal_rough_surface",
    )

    lean_tree = run_exercise(lean)
    enriched_tree = run_exercise(enriched)

    lean_signatures = {path.signature for path in lean_tree.paths}
    enriched_signatures = {path.signature for path in enriched_tree.paths}

    assert "dyn_n2_solve_Fnet -> dyn_netf_solve_Fapp" not in lean_signatures
    assert "dyn_n2_solve_Fnet -> dyn_netf_solve_Fapp" in enriched_signatures
    assert min(path.length for path in enriched_tree.paths) < min(
        path.length for path in lean_tree.paths
    )


def test_mixed_displacement_extra_acceleration_unlocks_pure_kinematics_methods():
    """Adding a turns a dynamics+kinematics case into one with extra direct kinematic routes."""
    lean = ExerciseCase(
        id="lean_mixed_s",
        title="",
        description="",
        givens={"f": 40.0, "Fapp": 80.0, "m": 10.0, "v0": 0.0, "t": 5.0},
        goal="s",
        scenario_id="horizontal_rough_surface",
        allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    )
    enriched = ExerciseCase(
        id="enriched_mixed_s",
        title="",
        description="",
        givens={
            "f": 40.0,
            "Fapp": 80.0,
            "m": 10.0,
            "v0": 0.0,
            "t": 5.0,
            "a": 4.0,
        },
        goal="s",
        scenario_id="horizontal_rough_surface",
        allowed_skill_codes=PACK_CONST_ACCEL_KINEMATICS,
    )

    lean_tree = run_exercise(lean)
    enriched_tree = run_exercise(enriched)

    lean_signatures = {path.signature for path in lean_tree.paths}
    enriched_signatures = {path.signature for path in enriched_tree.paths}

    assert "kin_disp_solve_s" not in lean_signatures
    assert "kin_disp_solve_s" in enriched_signatures
    assert "kin_vel_solve_v -> kin_avg_solve_s" in enriched_signatures
    assert enriched_tree.path_count > lean_tree.path_count


def test_vertical_reverse_h_input_stays_energy_only():
    """Adding kinematics givens should not bridge h back into s-based reverse methods."""
    lean = ExerciseCase(
        id="lean_vertical_v0",
        title="",
        description="",
        givens={"h": 20.0, "g": 10.0},
        goal="v0",
        scenario_id="vertical_throw_to_top",
    )
    enriched = ExerciseCase(
        id="enriched_vertical_v0",
        title="",
        description="",
        givens={"h": 20.0, "g": 10.0, "a": -10.0, "v": 0.0},
        goal="v0",
        scenario_id="vertical_throw_to_top",
    )

    lean_tree = run_exercise(lean)
    enriched_tree = run_exercise(enriched)

    lean_signatures = {path.signature for path in lean_tree.paths}
    enriched_signatures = {path.signature for path in enriched_tree.paths}

    assert lean_signatures == {"energy_kp_solve_v0"}
    assert enriched_signatures == {"energy_kp_solve_v0"}
    assert enriched_tree.path_count == lean_tree.path_count

