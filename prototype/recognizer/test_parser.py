from __future__ import annotations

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


def test_parser_collects_expected_symbols():
    result = parse_equation_line("v = v0 + a*t")

    assert result.parsed_ok is True
    assert set(result.symbols_found) == {"v", "v0", "a", "t"}


def test_parser_handles_sqrt_when_explicitly_supported():
    result = parse_equation_line("v0 = sqrt(2*g*s)")

    assert result.parsed_ok is True
    assert result.parsed_equation is not None
    assert result.canonical_equation is not None
    assert set(result.symbols_found) == {"v0", "g", "s"}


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
    assert set(ALLOWED_SYMBOL_NAMES) == {
        "v0", "v", "a", "t", "s", "m", "g", "mu",
        "Fapp", "f", "w", "N", "Fnet",
    }
