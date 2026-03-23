"""Focused tests for the first prototype_v2 student parser/binder slice."""

from __future__ import annotations

import prototype_v2.student_input_parser.engine.parsed_step_builder as parsed_step_builder_module
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.student_input_parser.engine.parsed_step_builder import (
    parse_submission_to_physics_steps,
)
from prototype_v2.student_input_parser.engine.skill_recognizer import recognize_skill
from prototype_v2.student_input_parser.engine.step_splitter import split_submission_steps
from prototype_v2.subject_modules.physics.engine.rule_selector import select_bound_step


def test_step_splitter_skips_empty_lines_and_normalizes_theta():
    parsed = split_submission_steps("\n  vx = v cos(θ)  \n\n fny = m·ay \n")

    assert tuple(step.raw_text for step in parsed.steps) == ("vx = v cos(θ)", "fny = m·ay")
    assert tuple(step.normalized_text for step in parsed.steps) == (
        "vx=vcos(theta)",
        "fny=m*ay",
    )


def test_step_splitter_normalizes_school_unicode_notation():
    parsed = split_submission_steps("Δy = vy₀·t - g·t²/2\nf = μ*N")

    assert tuple(step.normalized_text for step in parsed.steps) == (
        "dy=vy0*t-g*t^2/2",
        "f=mu*n",
    )


def test_surface_recognizer_matches_projectile_forms_without_canonical_binding():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)
    parsed = split_submission_steps("vy = v*sin(theta)\nfny = m*ay")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_proj_decomp_y_with_vmag"
    assert first.normalized_text == "vy=v*sin(theta)".replace(" ", "")

    assert second is not None
    assert second.surface_id == "surface_newton_y_solve_fn"
    assert second.normalized_text == "fny=m*ay"


def test_surface_recognizer_matches_compressed_gravity_shortcuts_without_canonical_binding():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t\ndy = vy0*t - 0.5*g*t^2")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_proj_vel_update_y_with_g"

    assert second is not None
    assert second.surface_id == "surface_proj_disp_update_y_with_g"


def test_surface_recognizer_matches_vertical_throw_to_top_forms_without_canonical_binding():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = 0\nvy = vy0 - g*t")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_vert_top_vy_zero"

    assert second is not None
    assert second.surface_id == "surface_proj_vel_update_y_with_g"


def test_surface_recognizer_matches_1d_kinematics_forms_without_canonical_binding():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)
    parsed = split_submission_steps("vx = vx0 + t*ax\nx = t*vx0 + ax*t^2/2")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_kin_vel_update_x"

    assert second is not None
    assert second.surface_id == "surface_kin_disp_update_x"


def test_surface_recognizer_matches_scalar_1d_velocity_form_only_in_1d_context():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)
    parsed = split_submission_steps("v = v0 + a*t")

    first = recognize_skill(parsed.steps[0], context)

    assert first is not None
    assert first.surface_id == "surface_scalar_kin_vel_update_x"


def test_parsed_step_builder_symbolically_recognizes_scalar_1d_v0_rearrangement():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("v0 = v - a*t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_vel_solve_vx0"
    assert parsed_steps[0].variant_id == "kin_vel_x_solve_vx_p0"


def test_parsed_step_builder_symbolically_recognizes_scalar_1d_acceleration_rearrangement():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("a = (v - v0)/t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_vel_solve_ax"
    assert parsed_steps[0].variant_id == "kin_vel_x_solve_ax_p0_p1"


def test_parsed_step_builder_symbolically_recognizes_scalar_1d_time_rearrangement():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("t = (v - v0)/a", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_vel_solve_t"
    assert parsed_steps[0].variant_id == "kin_vel_x_solve_dt_p0_p1"


def test_parsed_step_builder_symbolically_recognizes_vertical_throw_vy0_rearrangement_with_g():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("vy0 = vy + gt", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_solve_vy0_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_update_y_solve_vy_start_p0_p1"
    assert parsed_steps[0].needs == ("vy_p1_b1", "g", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "vy_p0_b1"
    assert parsed_steps[0].canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_lower_landing_time_rearrangement_with_g():
    context = ExerciseContext(scenario_id="oblique_lower_landing", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("t = (vy0 - vy)/g", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_solve_t_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_update_y_solve_dt_p0_p1"
    assert parsed_steps[0].needs == ("vy_p0_b1", "vy_p1_b1", "g")
    assert parsed_steps[0].produces == "dt_p0_p1_b1"
    assert parsed_steps[0].canonical_variant_ids == (
        "lower_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_vertical_relation_form_with_g():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("gt = vy0 - vy", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_relation_y_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_relation_y_with_g_p0_p1"
    assert parsed_steps[0].canonical_variant_ids == ("vert_constraint_ay_free_flight_p0_p1",)
    assert parsed_steps[0].match_variant_ids == (
        "proj_vel_update_y_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_parsed_step_builder_keeps_same_level_symbolic_vertical_solved_form_unrecognized_due_to_phase_ambiguity():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    parsed_steps = parse_submission_to_physics_steps("vy0 = vy + gt", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False


def test_parsed_step_builder_symbolically_recognizes_vertical_throw_displacement_vy0_rearrangement():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("vy0 = (dy + gt^2/2)/t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_disp_solve_vy0_with_g"
    assert parsed_steps[0].variant_id == "proj_disp_update_y_solve_vy_start_p0_p1"
    assert parsed_steps[0].needs == ("dy_p0_p1_b1", "g", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "vy_p0_b1"
    assert parsed_steps[0].canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_disp_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_vertical_displacement_relation_form_with_g():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("2dy = 2vy0*t - g*t^2", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_disp_relation_y_with_g"
    assert parsed_steps[0].variant_id == "proj_disp_relation_y_with_g_p0_p1"
    assert parsed_steps[0].canonical_variant_ids == ("vert_constraint_ay_free_flight_p0_p1",)
    assert parsed_steps[0].match_variant_ids == (
        "proj_disp_update_y_p0_p1",
        "proj_disp_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_relation_only_scalar_product_form():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("at = v - v0", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_vel_relation_x"
    assert parsed_steps[0].variant_id == "kin_vel_x_relation"
    assert parsed_steps[0].needs == ()
    assert parsed_steps[0].produces == ""
    assert parsed_steps[0].canonical_variant_ids == ()
    assert parsed_steps[0].match_variant_ids == (
        "kin_vel_x_solve_vx_p1",
        "kin_vel_x_solve_vx_p0",
        "kin_vel_x_solve_ax_p0_p1",
        "kin_vel_x_solve_dt_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_relation_form_with_product_on_right():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("v - v0 = at", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_vel_relation_x"
    assert parsed_steps[0].variant_id == "kin_vel_x_relation"


def test_parsed_step_builder_symbolically_recognizes_1d_displacement_relation_form():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("2dx = 2v0*t + a*t^2", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_disp_relation_x"
    assert parsed_steps[0].variant_id == "kin_disp_x_relation"
    assert parsed_steps[0].needs == ()
    assert parsed_steps[0].produces == ""
    assert parsed_steps[0].canonical_variant_ids == ()
    assert parsed_steps[0].match_variant_ids == (
        "kin_disp_x_solve_dx_p0_p1",
        "kin_disp_x_solve_vx_p0",
        "kin_disp_x_solve_ax_p0_p1",
        "kin_disp_x_solve_dt_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_1d_average_velocity_relation_form():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("2dx = (v + v0)*t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_avg_relation_x"
    assert parsed_steps[0].variant_id == "kin_avg_x_relation"
    assert parsed_steps[0].needs == ()
    assert parsed_steps[0].produces == ""
    assert parsed_steps[0].canonical_variant_ids == ()
    assert parsed_steps[0].match_variant_ids == (
        "kin_avg_x_solve_dx_p0_p1",
        "kin_avg_x_solve_vx_p0",
        "kin_avg_x_solve_vx_p1",
        "kin_avg_x_solve_dt_p0_p1",
    )


def test_surface_recognizer_matches_rough_surface_forms_without_canonical_binding():
    context = ExerciseContext(scenario_id="horizontal_rough_surface", body_count=1, phase_count=2)
    parsed = split_submission_steps("w = m*g\nn = w\nf = μ*n\nfnetx = fx - f")

    surfaces = [recognize_skill(step, context) for step in parsed.steps]

    assert [surface.surface_id if surface is not None else None for surface in surfaces] == [
        "surface_dyn_weight_magnitude",
        "surface_rough_normal_equals_weight",
        "surface_dyn_friction_solve_f",
        "surface_rough_net_force_solve_fn",
    ]


def test_surface_recognizer_matches_horizontal_launch_forms_without_canonical_binding():
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy0 = 0\ndy = vy0*t - g*t^2/2")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_hlaunch_vy0_zero"

    assert second is not None
    assert second.surface_id == "surface_proj_disp_update_y_with_g"


def test_surface_recognizer_matches_oblique_at_time_safe_forms_without_phase_ambiguity():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t\nv = sqrt(vx^2 + vy^2)")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_proj_vel_update_y_with_g"

    assert second is not None
    assert second.surface_id == "surface_proj_vmag_comp"


def test_surface_recognizer_matches_launch_decomposition_with_school_initial_speed_aliases():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)
    parsed = split_submission_steps("vx₀ = u*cos(θ)\nvy₀ = v₀*sin(θ)")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_proj_decomp_x_with_vmag"

    assert second is not None
    assert second.surface_id == "surface_proj_decomp_y_with_vmag"


def test_surface_recognizer_matches_gravity_forms_with_school_term_ordering():
    context = ExerciseContext(scenario_id="oblique_lower_landing", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - t*g\nΔy = vy₀*t - g*t²/2")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_proj_vel_update_y_with_g"

    assert second is not None
    assert second.surface_id == "surface_proj_disp_update_y_with_g"


def test_surface_recognizer_matches_only_safe_oblique_forms_without_phase_ambiguity():
    context = ExerciseContext(scenario_id="oblique_launch", body_count=1, phase_count=3)
    parsed = split_submission_steps("vx = v*cos(theta)\nvy = 0\nvy = vy0 - g*t")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)
    third = recognize_skill(parsed.steps[2], context)

    assert first is not None
    assert first.surface_id == "surface_proj_decomp_x_with_vmag"

    assert second is not None
    assert second.surface_id == "surface_oblique_top_vy_zero"

    assert third is None


def test_surface_recognizer_matches_lower_landing_safe_forms_without_phase_ambiguity():
    context = ExerciseContext(scenario_id="oblique_lower_landing", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t\ndy = vy0*t - 0.5*g*t^2")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is not None
    assert first.surface_id == "surface_proj_vel_update_y_with_g"

    assert second is not None
    assert second.surface_id == "surface_proj_disp_update_y_with_g"


def test_surface_recognizer_keeps_scalar_v_gravity_form_ambiguous_without_extra_vertical_hint():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)
    parsed = split_submission_steps("v = v0 - g*t")

    first = recognize_skill(parsed.steps[0], context)

    assert first is None


def test_surface_recognizer_keeps_same_level_explicit_vertical_gravity_forms_unrecognized_due_to_phase_ambiguity():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)
    parsed = split_submission_steps("vy = vy0 - g*t\ndy = vy0*t - 0.5*g*t^2")

    first = recognize_skill(parsed.steps[0], context)
    second = recognize_skill(parsed.steps[1], context)

    assert first is None
    assert second is None


def test_surface_recognizer_keeps_same_level_scalar_v_gravity_form_ambiguous_even_with_explicit_vertical_alias_opt_in():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)
    parsed = split_submission_steps("v = v0 - g*t\nv = sqrt(vx^2 + vy^2)")

    first = recognize_skill(
        parsed.steps[0],
        context,
        allow_scalar_vertical_aliases=True,
    )
    second = recognize_skill(parsed.steps[1], context)

    assert first is None

    assert second is not None
    assert second.surface_id == "surface_proj_vmag_comp"


def test_surface_recognizer_keeps_absolute_y_displacement_form_unrecognized_for_now():
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)
    parsed = split_submission_steps("y = vy0*t - g*t^2/2")

    first = recognize_skill(parsed.steps[0], context)

    assert first is None


def test_binder_maps_surface_to_scoped_canonical_quantities():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 + ay*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vel_update_y_with_ay"
    assert bound.variant_id == "proj_vel_update_y_p0_p1"
    assert bound.family == "projectile.velocity_update_y"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vy_p0_b1",
        "ay_p0_p1_b1",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == ("proj_vel_update_y_p0_p1",)


def test_binder_maps_compressed_gravity_shortcut_to_visible_needs_and_hidden_canonical_path():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vel_update_y_with_g"
    assert bound.variant_id == "proj_vel_update_y_p0_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vy_p0_b1",
        "g",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == (
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_binder_maps_vertical_throw_top_constraint_to_checkpoint_constraint():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = 0")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_vert_top_vy_zero"
    assert bound.variant_id == "vert_constraint_top_vy_zero_p1"
    assert bound.family == "projectile.constraint_top_vertical_velocity"
    assert bound.needs == ()
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == ("vert_constraint_top_vy_zero_p1",)


def test_binder_maps_vertical_throw_gravity_shortcut_to_hidden_vertical_subpath():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vel_update_y_with_g"
    assert bound.variant_id == "proj_vel_update_y_p0_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vy_p0_b1",
        "g",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_binder_maps_vertical_relation_surface_to_family_level_match_variants():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("gt = vy0 - vy", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_relation_y_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_relation_y_with_g_p0_p1"
    assert parsed_steps[0].match_variant_ids == (
        "proj_vel_update_y_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_binder_maps_1d_kinematics_surface_to_scoped_x_quantities():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)
    parsed = split_submission_steps("vx = vx0 + ax*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_kin_vel_update_x"
    assert bound.variant_id == "kin_vel_x_solve_vx_p1"
    assert bound.family == "kinematics.velocity_x"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vx_p0_b1",
        "ax_p0_p1_b1",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vx_p1_b1"
    assert bound.canonical_variant_ids == ("kin_vel_x_solve_vx_p1",)


def test_binder_maps_scalar_1d_velocity_surface_to_scoped_x_quantities():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)
    parsed = split_submission_steps("v = v0 + a*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_scalar_kin_vel_update_x"
    assert bound.variant_id == "kin_vel_x_solve_vx_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vx_p0_b1",
        "ax_p0_p1_b1",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vx_p1_b1"
    assert bound.canonical_variant_ids == ("kin_vel_x_solve_vx_p1",)


def test_binder_maps_symbolic_scalar_1d_v0_surface_to_scoped_x_quantities():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("v0 = v - a*t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].needs == ("vx_p1_b1", "ax_p0_p1_b1", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "vx_p0_b1"
    assert parsed_steps[0].canonical_variant_ids == ("kin_vel_x_solve_vx_p0",)


def test_binder_maps_symbolic_scalar_1d_a_surface_to_scoped_x_quantities():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("a = (v - v0)/t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].needs == ("vx_p0_b1", "vx_p1_b1", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "ax_p0_p1_b1"
    assert parsed_steps[0].canonical_variant_ids == ("kin_vel_x_solve_ax_p0_p1",)


def test_binder_maps_symbolic_scalar_1d_t_surface_to_scoped_x_quantities():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("t = (v - v0)/a", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].needs == ("vx_p0_b1", "vx_p1_b1", "ax_p0_p1_b1")
    assert parsed_steps[0].produces == "dt_p0_p1_b1"
    assert parsed_steps[0].canonical_variant_ids == ("kin_vel_x_solve_dt_p0_p1",)


def test_binder_maps_scalar_1d_relation_surface_to_family_level_match_variants():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("at = v - v0", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_vel_relation_x"
    assert parsed_steps[0].variant_id == "kin_vel_x_relation"
    assert parsed_steps[0].match_variant_ids == (
        "kin_vel_x_solve_vx_p1",
        "kin_vel_x_solve_vx_p0",
        "kin_vel_x_solve_ax_p0_p1",
        "kin_vel_x_solve_dt_p0_p1",
    )


def test_binder_maps_scalar_1d_displacement_relation_surface_to_family_level_match_variants():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("2dx = 2v0*t + a*t^2", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_disp_relation_x"
    assert parsed_steps[0].variant_id == "kin_disp_x_relation"
    assert parsed_steps[0].match_variant_ids == (
        "kin_disp_x_solve_dx_p0_p1",
        "kin_disp_x_solve_vx_p0",
        "kin_disp_x_solve_ax_p0_p1",
        "kin_disp_x_solve_dt_p0_p1",
    )


def test_binder_maps_scalar_1d_average_velocity_relation_surface_to_family_level_match_variants():
    context = ExerciseContext(scenario_id="kinematics_1d_const_accel", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("2dx = (v + v0)*t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_scalar_kin_avg_relation_x"
    assert parsed_steps[0].variant_id == "kin_avg_x_relation"
    assert parsed_steps[0].match_variant_ids == (
        "kin_avg_x_solve_dx_p0_p1",
        "kin_avg_x_solve_vx_p0",
        "kin_avg_x_solve_vx_p1",
        "kin_avg_x_solve_dt_p0_p1",
    )


def test_binder_maps_rough_surface_chain_surface_to_scoped_dynamics_quantities():
    context = ExerciseContext(scenario_id="horizontal_rough_surface", body_count=1, phase_count=2)
    parsed = split_submission_steps("fnetx = fx - f")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_rough_net_force_solve_fn"
    assert bound.variant_id == "rough_constraint_fnx_from_fx_minus_f_p0_p1"
    assert bound.family == "rough_surface.constraint_horizontal_net_force"
    assert tuple(ref.render() for ref in bound.needs) == (
        "fx_p0_p1_b1",
        "f_p0_p1_b1",
    )
    assert bound.produces.render() == "fnx_p0_p1_b1"
    assert bound.canonical_variant_ids == ("rough_constraint_fnx_from_fx_minus_f_p0_p1",)


def test_binder_maps_horizontal_launch_zero_vertical_launch_constraint():
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy0 = 0")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_hlaunch_vy0_zero"
    assert bound.variant_id == "hlaunch_constraint_vy0_zero_p0"
    assert bound.family == "projectile.constraint_horizontal_launch"
    assert bound.needs == ()
    assert bound.produces.render() == "vy_p0_b1"
    assert bound.canonical_variant_ids == ("hlaunch_constraint_vy0_zero_p0",)


def test_binder_maps_horizontal_launch_gravity_displacement_surface_to_hidden_subpath():
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)
    parsed = split_submission_steps("dy = vy0*t - 0.5*g*t^2")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_disp_update_y_with_g"
    assert bound.variant_id == "proj_disp_update_y_p0_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vy_p0_b1",
        "g",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "dy_p0_p1_b1"
    assert bound.canonical_variant_ids == (
        "hlaunch_constraint_ay_free_flight_p0_p1",
        "proj_disp_update_y_p0_p1",
    )


def test_binder_maps_oblique_at_time_gravity_velocity_surface_to_hidden_subpath():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vel_update_y_with_g"
    assert bound.variant_id == "proj_vel_update_y_p0_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vy_p0_b1",
        "g",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == (
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_binder_maps_oblique_at_time_speed_composition_to_same_phase_state():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)
    parsed = split_submission_steps("v = sqrt(vx^2 + vy^2)")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vmag_comp"
    assert bound.variant_id == "proj_vmag_comp_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vx_p1_b1",
        "vy_p1_b1",
    )
    assert bound.produces.render() == "vm_p1_b1"
    assert bound.canonical_variant_ids == ("proj_vmag_comp_p1",)


def test_binder_maps_oblique_top_constraint_to_checkpoint_constraint():
    context = ExerciseContext(scenario_id="oblique_launch", body_count=1, phase_count=3)
    parsed = split_submission_steps("vy = 0")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_oblique_top_vy_zero"
    assert bound.variant_id == "oblique_constraint_top_vy_zero_p1"
    assert bound.family == "projectile.constraint_top_vertical_velocity"
    assert bound.needs == ()
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == ("oblique_constraint_top_vy_zero_p1",)


def test_binder_maps_lower_landing_gravity_velocity_surface_to_hidden_subpath():
    context = ExerciseContext(scenario_id="oblique_lower_landing", body_count=1, phase_count=2)
    parsed = split_submission_steps("vy = vy0 - g*t")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vel_update_y_with_g"
    assert bound.variant_id == "proj_vel_update_y_p0_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vy_p0_b1",
        "g",
        "dt_p0_p1_b1",
    )
    assert bound.produces.render() == "vy_p1_b1"
    assert bound.canonical_variant_ids == (
        "lower_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_binder_maps_lower_landing_speed_composition_to_impact_state():
    context = ExerciseContext(scenario_id="oblique_lower_landing", body_count=1, phase_count=2)
    parsed = split_submission_steps("v = sqrt(vx^2 + vy^2)")
    recognition = recognize_skill(parsed.steps[0], context)

    assert recognition is not None
    bound = select_bound_step(recognition.surface_id, context)

    assert bound.surface_id == "surface_proj_vmag_comp"
    assert bound.variant_id == "proj_vmag_comp_p1"
    assert tuple(ref.render() for ref in bound.needs) == (
        "vx_p1_b1",
        "vy_p1_b1",
    )
    assert bound.produces.render() == "vm_p1_b1"
    assert bound.canonical_variant_ids == ("proj_vmag_comp_p1",)


def test_binder_keeps_same_level_scalar_v_gravity_surface_unrecognized_even_with_opt_in():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)
    parsed = split_submission_steps("v = v0 - g*t")
    recognition = recognize_skill(
        parsed.steps[0],
        context,
        allow_scalar_vertical_aliases=True,
    )

    assert recognition is None


def test_parsed_step_builder_keeps_same_level_scalar_v_gravity_form_unrecognized_even_after_vertical_hint():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    parsed_steps = parse_submission_to_physics_steps(
        "vy = v*sin(theta)\nv = v0 - g*t",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is False


def test_parsed_step_builder_allows_scalar_vertical_aliases_after_vertical_throw_top_constraint():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy = 0\nv = v0 - g*t",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_vert_top_vy_zero"
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_vel_update_scalar_vertical_with_g"
    assert parsed_steps[1].canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_scalar_vertical_v0_rearrangement_directly_in_pure_vertical_context():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "v0 = v + gt",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_solve_scalar_v0_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_update_y_solve_vy_start_p0_p1"
    assert parsed_steps[0].needs == ("vy_p1_b1", "g", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "vy_p0_b1"
    assert parsed_steps[0].canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_scalar_vertical_relation_directly_in_pure_vertical_context():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "gt = v0 - v",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_relation_scalar_vertical_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_relation_scalar_vertical_with_g_p0_p1"
    assert parsed_steps[0].canonical_variant_ids == ("vert_constraint_ay_free_flight_p0_p1",)
    assert parsed_steps[0].match_variant_ids == (
        "proj_vel_update_y_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_scalar_vertical_displacement_v0_directly_in_pure_vertical_context():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "v0 = (dy + gt^2/2)/t",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_disp_solve_scalar_v0_with_g"
    assert parsed_steps[0].variant_id == "proj_disp_update_y_solve_vy_start_p0_p1"
    assert parsed_steps[0].needs == ("dy_p0_p1_b1", "g", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "vy_p0_b1"
    assert parsed_steps[0].canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_disp_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_symbolically_recognizes_scalar_vertical_displacement_relation_directly_in_pure_vertical_context():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "2dy = 2v0*t - g*t^2",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_disp_relation_scalar_vertical_with_g"
    assert parsed_steps[0].variant_id == "proj_disp_relation_scalar_vertical_with_g_p0_p1"
    assert parsed_steps[0].canonical_variant_ids == ("vert_constraint_ay_free_flight_p0_p1",)
    assert parsed_steps[0].match_variant_ids == (
        "proj_disp_update_y_p0_p1",
        "proj_disp_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_allows_scalar_vertical_gravity_alias_directly_in_pure_vertical_context():
    context = ExerciseContext(scenario_id="vertical_throw_to_top", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "v = v0 - g*t",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_update_scalar_vertical_with_g"
    assert parsed_steps[0].canonical_variant_ids == (
        "vert_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_parsed_step_builder_allows_scalar_gravity_alias_after_vertical_hint_in_oblique_at_time():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = v0*sin(theta)\nv = v0 - g*t",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_vel_update_scalar_vertical_with_g"
    assert parsed_steps[1].canonical_variant_ids == (
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_parsed_step_builder_keeps_scalar_vertical_relation_ambiguous_without_hint():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "gt = v0 - v",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False


def test_parsed_step_builder_allows_scalar_vertical_relation_after_vertical_hint_in_oblique_at_time():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = v0*sin(theta)\ngt = v0 - v",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_vel_relation_scalar_vertical_with_g"
    assert parsed_steps[1].variant_id == "proj_vel_relation_scalar_vertical_with_g_p0_p1"
    assert parsed_steps[1].canonical_variant_ids == ("oblique_time_constraint_ay_free_flight_p0_p1",)
    assert parsed_steps[1].match_variant_ids == (
        "proj_vel_update_y_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_parsed_step_builder_keeps_scalar_vertical_v0_rearrangement_ambiguous_without_hint():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "v0 = v + gt",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False


def test_parsed_step_builder_allows_scalar_vertical_v0_rearrangement_after_vertical_hint_in_oblique_at_time():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = v0*sin(theta)\nv0 = v + gt",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_vel_solve_scalar_v0_with_g"
    assert parsed_steps[1].variant_id == "proj_vel_update_y_solve_vy_start_p0_p1"
    assert parsed_steps[1].needs == ("vy_p1_b1", "g", "dt_p0_p1_b1")
    assert parsed_steps[1].produces == "vy_p0_b1"
    assert parsed_steps[1].canonical_variant_ids == (
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_allows_scalar_vertical_velocity_update_after_symbolic_vertical_hint():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = vy + gt\nv = v0 - g*t",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_solve_vy0_with_g"
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_vel_update_scalar_vertical_with_g"


def test_parsed_step_builder_allows_scalar_vertical_time_rearrangement_after_explicit_vertical_hint():
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = vy + gt\nt = (v0 - v)/g",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_vel_solve_scalar_t_with_g"
    assert parsed_steps[1].canonical_variant_ids == (
        "hlaunch_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_solve_dt_p0_p1",
    )


def test_parsed_step_builder_allows_scalar_vertical_displacement_update_after_explicit_vertical_hint():
    context = ExerciseContext(scenario_id="horizontal_launch", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = vy + gt\ndy = v0*t - gt^2/2",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_disp_update_scalar_vertical_with_g"
    assert parsed_steps[1].canonical_variant_ids == (
        "hlaunch_constraint_ay_free_flight_p0_p1",
        "proj_disp_update_y_p0_p1",
    )


def test_parsed_step_builder_keeps_scalar_vertical_displacement_relation_ambiguous_without_hint():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "2dy = 2v0*t - g*t^2",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False


def test_parsed_step_builder_allows_scalar_vertical_displacement_relation_after_vertical_hint():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps(
        "vy0 = v0*sin(theta)\n2dy = 2v0*t - g*t^2",
        context,
    )

    assert len(parsed_steps) == 2
    assert parsed_steps[0].recognized is True
    assert parsed_steps[1].recognized is True
    assert parsed_steps[1].surface_id == "surface_proj_disp_relation_scalar_vertical_with_g"
    assert parsed_steps[1].variant_id == "proj_disp_relation_scalar_vertical_with_g_p0_p1"
    assert parsed_steps[1].canonical_variant_ids == ("oblique_time_constraint_ay_free_flight_p0_p1",)
    assert parsed_steps[1].match_variant_ids == (
        "proj_disp_update_y_p0_p1",
        "proj_disp_update_y_solve_vy_start_p0_p1",
    )


def test_parsed_step_builder_returns_shared_bound_steps_and_marks_unknown_lines():
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    parsed_steps = parse_submission_to_physics_steps(
        "vx = v cos(theta)\nunknown = stuff\nfny = m*ay",
        context,
    )

    assert len(parsed_steps) == 3

    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_decomp_x_with_vmag"
    assert parsed_steps[0].variant_id == "proj_decomp_x_p0"
    assert parsed_steps[0].needs == ("vm_p0_b1", "th_p0_b1")
    assert parsed_steps[0].produces == "vx_p0_b1"
    assert parsed_steps[0].canonical_variant_ids == ("proj_decomp_x_p0",)

    assert parsed_steps[1].recognized is False
    assert parsed_steps[1].variant_id == ""

    assert parsed_steps[2].recognized is True
    assert parsed_steps[2].surface_id == "surface_newton_y_solve_fn"
    assert parsed_steps[2].variant_id == "newton_y_solve_fn_p0_p2"
    assert parsed_steps[2].needs == ("m_b1", "ay_p0_p2_b1")
    assert parsed_steps[2].produces == "fny_p0_p2_b1"
    assert parsed_steps[2].canonical_variant_ids == ("newton_y_solve_fn_p0_p2",)


def test_parsed_step_builder_exposes_hidden_canonical_subpath_for_gravity_shortcut():
    context = ExerciseContext(scenario_id="oblique_at_time", body_count=1, phase_count=2)

    parsed_steps = parse_submission_to_physics_steps("vy = vy0 - g*t", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].surface_id == "surface_proj_vel_update_y_with_g"
    assert parsed_steps[0].variant_id == "proj_vel_update_y_p0_p1"
    assert parsed_steps[0].needs == ("vy_p0_b1", "g", "dt_p0_p1_b1")
    assert parsed_steps[0].produces == "vy_p1_b1"
    assert parsed_steps[0].canonical_variant_ids == (
        "oblique_time_constraint_ay_free_flight_p0_p1",
        "proj_vel_update_y_p0_p1",
    )


def test_parsed_step_builder_marks_line_unrecognized_when_surface_binding_drift_occurs(monkeypatch):
    context = ExerciseContext(scenario_id="projectile_same_level", body_count=1, phase_count=3)

    def _raise_binding_error(*args, **kwargs):
        raise ValueError("simulated binding drift")

    monkeypatch.setattr(parsed_step_builder_module, "select_bound_step", _raise_binding_error)

    parsed_steps = parse_submission_to_physics_steps("vy = v*sin(theta)", context)

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False
    assert parsed_steps[0].surface_id == ""
    assert parsed_steps[0].variant_id == ""
