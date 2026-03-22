from __future__ import annotations

from prototype.recognizer.canonical_rules import (
    get_parser_registered_canonical_symbols,
)
from prototype.recognizer.matcher import (
    apply_rule_match_to_step,
    match_parsed_equation,
)
from prototype.recognizer.parser import parse_equation_line
from prototype.recognizer.student_models import StudentStep


def test_parser_registry_knows_future_canonical_symbols():
    assert {"vx", "vx0", "vy", "vy0", "v_mag", "x", "h", "theta", "Fnet_x"} <= (
        get_parser_registered_canonical_symbols()
    )


def test_canonical_velocity_solve_v_matches():
    match = match_parsed_equation(parse_equation_line("v = v0 + a*t"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_vel_solve_vx"
    assert match.skill_code == "kinematics.velocity"
    assert match.produced == "vx"


def test_swapped_velocity_solve_v_matches():
    match = match_parsed_equation(parse_equation_line("v0 + a*t = v"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_vel_solve_vx"
    assert match.skill_code == "kinematics.velocity"


def test_velocity_solve_a_matches():
    match = match_parsed_equation(parse_equation_line("a = (v - v0)/t"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_vel_solve_a"
    assert match.skill_code == "kinematics.velocity"
    assert match.produced == "a"


def test_swapped_velocity_solve_a_matches():
    match = match_parsed_equation(parse_equation_line("(v - v0)/t = a"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_vel_solve_a"
    assert match.skill_code == "kinematics.velocity"
    assert match.produced == "a"


def test_displacement_solve_s_matches():
    match = match_parsed_equation(parse_equation_line("s = v0*t + 0.5*a*t^2"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_disp_solve_x"
    assert match.skill_code == "kinematics.displacement"
    assert match.produced == "x"


def test_swapped_displacement_solve_s_matches():
    match = match_parsed_equation(parse_equation_line("v0*t + 0.5*a*t^2 = s"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_disp_solve_x"
    assert match.skill_code == "kinematics.displacement"
    assert match.produced == "x"


def test_displacement_solve_a_matches():
    match = match_parsed_equation(parse_equation_line("a = 2*(s - v0*t)/t^2"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_disp_solve_a"
    assert match.skill_code == "kinematics.displacement"
    assert match.produced == "a"


def test_newton2_solve_fnet_matches():
    match = match_parsed_equation(parse_equation_line("Fnet = m*a"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_n2_solve_Fnet"
    assert match.skill_code == "dynamics.newton2"
    assert match.produced == "Fnet_x"


def test_swapped_newton2_solve_fnet_matches():
    match = match_parsed_equation(parse_equation_line("m*a = Fnet"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_n2_solve_Fnet"
    assert match.skill_code == "dynamics.newton2"
    assert match.produced == "Fnet_x"


def test_newton2_solve_a_matches():
    match = match_parsed_equation(parse_equation_line("a = Fnet/m"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_n2_solve_a"
    assert match.skill_code == "dynamics.newton2"
    assert match.produced == "a"


def test_weight_solve_w_matches():
    match = match_parsed_equation(parse_equation_line("w = m*g"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_weight_solve_w"
    assert match.skill_code == "dynamics.weight"
    assert match.produced == "w"


def test_weight_surface_alias_W_matches_weight_rule():
    match = match_parsed_equation(parse_equation_line("W = m*g"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_weight_solve_w"
    assert match.skill_code == "dynamics.weight"
    assert match.produced == "w"


def test_normal_solve_N_matches():
    match = match_parsed_equation(parse_equation_line("N = w"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_normal_solve_N"
    assert match.skill_code == "dynamics.normal_horizontal"
    assert match.produced == "N"


def test_friction_solve_f_matches():
    match = match_parsed_equation(parse_equation_line("f = mu*N"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_friction_solve_f"
    assert match.skill_code == "dynamics.friction"
    assert match.produced == "f"


def test_net_force_surface_aliases_match():
    match = match_parsed_equation(parse_equation_line("F_net = F_app - f"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_netf_solve_Fnet"
    assert match.skill_code == "dynamics.net_force_horizontal"
    assert match.produced == "Fnet_x"


def test_swapped_newton2_solve_a_matches():
    match = match_parsed_equation(parse_equation_line("Fnet/m = a"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "dyn_n2_solve_a"
    assert match.skill_code == "dynamics.newton2"
    assert match.produced == "a"


def test_relation_only_newton2_form_is_family_level():
    match = match_parsed_equation(parse_equation_line("Fnet - m*a = 0"))

    assert match.matched is True
    assert match.match_level == "family"
    assert match.variant_id is None
    assert match.skill_code == "dynamics.newton2"
    assert match.produced is None
    assert match.notes == ("relation-level family match without isolated target",)


def test_relation_only_velocity_form_is_family_level():
    match = match_parsed_equation(parse_equation_line("v - v0 - a*t = 0"))

    assert match.matched is True
    assert match.match_level == "family"
    assert match.variant_id is None
    assert match.skill_code == "kinematics.velocity"
    assert match.produced is None
    assert match.notes == ("relation-level family match without isolated target",)


def test_swapped_vertical_velocity_legacy_surface_form_matches():
    match = match_parsed_equation(parse_equation_line("v0 - g*t = v"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_vel_y_solve_vy"
    assert match.skill_code == "kinematics.vertical_velocity"
    assert match.produced == "vy"


def test_swapped_vertical_displacement_legacy_surface_form_matches():
    match = match_parsed_equation(parse_equation_line("v0*t - 0.5*g*t^2 = h"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_disp_y_solve_h"
    assert match.skill_code == "kinematics.vertical_displacement"
    assert match.produced == "h"


def test_vertical_v_squared_relation_with_squared_target_matches():
    match = match_parsed_equation(parse_equation_line("v^2 = v0^2 - 2*g*h"))

    assert match.matched is True
    assert match.match_level == "variant"
    assert match.variant_id == "kin_vsq_y_solve_vy"
    assert match.skill_code == "kinematics.vertical_v_squared"
    assert match.produced == "vy"


def test_unknown_parsed_equation_returns_no_match_cleanly():
    match = match_parsed_equation(parse_equation_line("F = m*a"))

    assert match.matched is False
    assert match.match_level == "none"
    assert match.variant_id is None
    assert match.skill_code is None
    assert match.notes == ("no parser rule match",)


def test_apply_rule_match_to_step_populates_student_step_fields():
    step = StudentStep(
        line_index=1,
        raw_line="a = Fnet/m",
        normalized_line="a = Fnet/m",
    )
    match = match_parsed_equation(parse_equation_line("a = Fnet/m"))

    updated = apply_rule_match_to_step(step, match)

    assert updated is step
    assert step.matched_rule_id == "dyn_n2_solve_a"
    assert step.matched_rule_family == "dynamics.newton2"
