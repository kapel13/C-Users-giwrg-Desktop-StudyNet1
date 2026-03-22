from __future__ import annotations

from prototype.physics_quantities import SUPPORTED_QUANTITY_KEYS
from prototype.recognizer.parser import (
    ALLOWED_SYMBOL_NAMES,
    is_equation_line,
    parse_equation_line,
)


def test_is_equation_line_positive():
    assert is_equation_line("v = v0 + a*t") is True
    assert is_equation_line("Fnet=m*a") is True


def test_is_equation_line_negative():
    assert is_equation_line("v = v0 = a*t") is False
    assert is_equation_line("v + v0") is False
    assert is_equation_line("= a*t") is False
    assert is_equation_line("v = ") is False


def test_velocity_equation_forms_share_canonical_equation():
    results = (
        parse_equation_line("v = v0 + a*t"),
        parse_equation_line("v - v0 = a*t"),
        parse_equation_line("v - v0 - a*t = 0"),
    )
    canonical_forms = {result.canonical_equation for result in results}

    assert all(result.parsed_ok for result in results)
    assert len(canonical_forms) == 1
    assert next(iter(canonical_forms)) is not None


def test_newton2_equation_forms_share_canonical_equation():
    results = (
        parse_equation_line("Fnet = m*a"),
        parse_equation_line("a = Fnet/m"),
    )
    canonical_forms = {result.canonical_equation for result in results}

    assert all(result.parsed_ok for result in results)
    assert len(canonical_forms) == 1
    assert next(iter(canonical_forms)) is not None


def test_weight_equation_forms_share_canonical_equation():
    results = (
        parse_equation_line("w = m*g"),
        parse_equation_line("W = m*g"),
        parse_equation_line("m = W/g"),
    )
    canonical_forms = {result.canonical_equation for result in results}

    assert all(result.parsed_ok for result in results)
    assert len(canonical_forms) == 1
    assert next(iter(canonical_forms)) is not None


def test_parser_accepts_dynamics_surface_aliases():
    result = parse_equation_line("F_net = F_app - f")

    assert result.parsed_ok is True
    assert result.lhs_text == "Fnet_x"
    assert result.rhs_text == "Fapp - f"
    assert set(result.symbols_found) == {"Fapp", "Fnet_x", "f"}


def test_parser_accepts_mu_alias_with_explicit_multiplication():
    result = parse_equation_line("f = μ*N")

    assert result.parsed_ok is True
    assert set(result.symbols_found) == {"N", "f", "mu"}


def test_parser_collects_expected_symbols():
    result = parse_equation_line("v = v0 + a*t")

    assert result.parsed_ok is True
    assert set(result.symbols_found) == {"vx", "vx0", "a", "t"}


def test_parser_handles_sqrt_when_explicitly_supported():
    result = parse_equation_line("v0 = sqrt(2*g*s)")

    assert result.parsed_ok is True
    assert result.parsed_equation is not None
    assert result.canonical_equation is not None
    assert set(result.symbols_found) == {"vy0", "g", "h"}


def test_parser_prefers_vertical_aliases_in_gravity_context():
    result = parse_equation_line("v0 - g*t = v")

    assert result.parsed_ok is True
    assert result.lhs_text == "vy0 - g*t"
    assert result.rhs_text == "vy"
    assert set(result.symbols_found) == {"g", "t", "vy", "vy0"}


def test_parser_maps_legacy_vertical_displacement_aliases_to_h():
    result = parse_equation_line("s = v0*t - 0.5*g*t^2")

    assert result.parsed_ok is True
    assert result.lhs_text == "h"
    assert result.rhs_text == "vy0*t - 0.5*g*t^2"
    assert set(result.symbols_found) == {"g", "h", "t", "vy0"}


def test_parser_accepts_future_canonical_velocity_symbols():
    result = parse_equation_line("vx = vx0 + a*t")

    assert result.parsed_ok is True
    assert set(result.symbols_found) == {"vx", "vx0", "a", "t"}


def test_parser_accepts_future_canonical_magnitude_and_angle_symbols():
    magnitude_result = parse_equation_line("x = v_mag*t")
    angle_result = parse_equation_line("theta = 30")

    assert magnitude_result.parsed_ok is True
    assert set(magnitude_result.symbols_found) == {"x", "v_mag", "t"}
    assert angle_result.parsed_ok is True
    assert set(angle_result.symbols_found) == {"theta"}


def test_parse_failure_returns_note_instead_of_raising():
    result = parse_equation_line("v = sqrt(")

    assert result.parsed_ok is False
    assert result.notes
    assert result.notes[0].startswith("parse failure:")


def test_disallowed_symbol_fails_cleanly():
    result = parse_equation_line("velocity = v0 + a*t")

    assert result.parsed_ok is False
    assert result.notes == ("disallowed symbol/function(s): velocity",)


def test_only_known_prototype_symbols_are_allowed():
    assert set(ALLOWED_SYMBOL_NAMES) == SUPPORTED_QUANTITY_KEYS
