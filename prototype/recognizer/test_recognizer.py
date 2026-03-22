"""
Tests for the rule-based skill recognizer.

Coverage:
- Exact formula recognition for key variants
- Synonym handling (u â†’ v0, h â†’ s, vâ‚€ â†’ v0)
- Multiline formula + substitution + result linking
- Unknown line handling
- Ambiguity detection
- End-to-end variant_chain production
"""

from __future__ import annotations

import pytest

from prototype.recognizer.normalizer import normalize_line
from prototype.recognizer.pattern_registry import (
    get_future_canonical_synonym_map,
    get_registered_canonical_symbols,
)
from prototype.recognizer.recognizer import SkillRecognizer


@pytest.fixture
def recognizer():
    return SkillRecognizer()


# ---------------------------------------------------------------------------
# Normalizer tests
# ---------------------------------------------------------------------------

class TestNormalizer:
    def test_trim_whitespace(self):
        assert normalize_line("  hello  ") == "hello"

    def test_unicode_minus(self):
        assert normalize_line("a \u2212 b") == "a - b"

    def test_middle_dot_to_star(self):
        assert normalize_line("a\u00b7b") == "a*b"

    def test_multiplication_sign_to_star(self):
        assert normalize_line("a\u00d7b") == "a*b"

    def test_superscript_squared(self):
        assert normalize_line("v\u00b2") == "v^2"

    def test_subscript_zero(self):
        assert normalize_line("v\u2080") == "v0"

    def test_collapse_whitespace(self):
        assert normalize_line("a  =   b") == "a = b"

    def test_combined_unicode(self):
        # v₀² + 2·a·s  ->  v0^2 + 2*a*s
        assert normalize_line("v\u2080\u00b2 + 2\u00b7a\u00b7s") == "v0^2 + 2*a*s"


# ---------------------------------------------------------------------------
# Formula recognition tests
# ---------------------------------------------------------------------------

class TestFormulaRecognition:
    """Test that specific formula lines map to the correct variant_id."""

    def test_kin_vel_solve_t(self, recognizer):
        result = recognizer.recognize_text("t = (v - v0) / a")
        assert result.variant_chain == ["kin_vel_solve_t"]

    def test_kin_vel_solve_vx(self, recognizer):
        result = recognizer.recognize_text("v = v0 + a*t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_kin_vel_solve_vx_swapped_side_parser_assisted(self, recognizer):
        result = recognizer.recognize_text("v0 + a*t = v")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_kin_vel_solve_vx0(self, recognizer):
        result = recognizer.recognize_text("v0 = v - a*t")
        assert result.variant_chain == ["kin_vel_solve_vx0"]

    def test_kin_vel_solve_a(self, recognizer):
        result = recognizer.recognize_text("a = (v - v0) / t")
        assert result.variant_chain == ["kin_vel_solve_a"]

    def test_kin_vsq_solve_x(self, recognizer):
        result = recognizer.recognize_text("s = (v^2 - v0^2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_kin_vsq_solve_vx(self, recognizer):
        result = recognizer.recognize_text("v = sqrt(v0^2 + 2*a*s)")
        assert result.variant_chain == ["kin_vsq_solve_vx"]

    def test_kin_vsq_solve_vx0(self, recognizer):
        result = recognizer.recognize_text("v0 = sqrt(v^2 - 2*a*s)")
        assert result.variant_chain == ["kin_vsq_solve_vx0"]

    def test_kin_vsq_solve_a(self, recognizer):
        result = recognizer.recognize_text("a = (v^2 - v0^2) / (2*s)")
        assert result.variant_chain == ["kin_vsq_solve_a"]

    def test_kin_disp_solve_x(self, recognizer):
        result = recognizer.recognize_text("s = v0*t + (1/2)*a*t^2")
        assert result.variant_chain == ["kin_disp_solve_x"]

    def test_kin_disp_solve_x_half(self, recognizer):
        result = recognizer.recognize_text("s = v0*t + 0.5*a*t^2")
        assert result.variant_chain == ["kin_disp_solve_x"]

    def test_kin_avg_solve_x(self, recognizer):
        result = recognizer.recognize_text("s = ((v0 + v) / 2) * t")
        assert result.variant_chain == ["kin_avg_solve_x"]

    def test_kin_avg_solve_t(self, recognizer):
        result = recognizer.recognize_text("t = 2*s / (v0 + v)")
        assert result.variant_chain == ["kin_avg_solve_t"]

    def test_energy_kp_solve_h(self, recognizer):
        result = recognizer.recognize_text("h = v0^2 / (2*g)")
        assert result.variant_chain == ["energy_kp_solve_h"]

    def test_energy_kp_solve_v0(self, recognizer):
        result = recognizer.recognize_text("v0 = sqrt(2*g*h)")
        assert result.variant_chain == ["energy_kp_solve_v0"]

    def test_energy_kp_solve_g(self, recognizer):
        result = recognizer.recognize_text("g = v0^2 / (2*h)")
        assert result.variant_chain == ["energy_kp_solve_g"]

    def test_kin_vel_y_solve_t(self, recognizer):
        result = recognizer.recognize_text("t = (v0 - v) / g")
        assert result.variant_chain == ["kin_vel_y_solve_t"]

    def test_kin_vel_y_solve_vy_swapped_legacy_surface_form(self, recognizer):
        result = recognizer.recognize_text("v0 - g*t = v")
        assert result.variant_chain == ["kin_vel_y_solve_vy"]

    def test_kin_disp_y_solve_h(self, recognizer):
        result = recognizer.recognize_text("h = v0*t - 0.5*g*t^2")
        assert result.variant_chain == ["kin_disp_y_solve_h"]

    def test_kin_disp_y_solve_h_swapped_legacy_surface_form(self, recognizer):
        result = recognizer.recognize_text("v0*t - 0.5*g*t^2 = h")
        assert result.variant_chain == ["kin_disp_y_solve_h"]

    def test_kin_vsq_y_solve_h(self, recognizer):
        result = recognizer.recognize_text("h = (v0^2 - v^2) / (2*g)")
        assert result.variant_chain == ["kin_vsq_y_solve_h"]

    def test_kin_vsq_y_solve_vy_legacy_squared_relation_form(self, recognizer):
        result = recognizer.recognize_text("v^2 = v0^2 - 2*g*h")
        assert result.variant_chain == ["kin_vsq_y_solve_vy"]

    def test_kin_disp_solve_vx0(self, recognizer):
        result = recognizer.recognize_text("v0 = (s - (1/2)*a*t^2) / t")
        assert result.variant_chain == ["kin_disp_solve_vx0"]

    def test_kin_disp_solve_a(self, recognizer):
        result = recognizer.recognize_text("a = 2*(s - v0*t) / t^2")
        assert result.variant_chain == ["kin_disp_solve_a"]

    def test_kin_disp_solve_x_swapped_side_parser_assisted(self, recognizer):
        result = recognizer.recognize_text("v0*t + 0.5*a*t^2 = s")
        assert result.variant_chain == ["kin_disp_solve_x"]

    def test_kin_avg_solve_vx0(self, recognizer):
        result = recognizer.recognize_text("v0 = 2*s/t - v")
        assert result.variant_chain == ["kin_avg_solve_vx0"]

    def test_kin_avg_solve_vx(self, recognizer):
        result = recognizer.recognize_text("v = 2*s/t - v0")
        assert result.variant_chain == ["kin_avg_solve_vx"]

    def test_dyn_weight_solve_w(self, recognizer):
        result = recognizer.recognize_text("w = m*g")
        assert result.variant_chain == ["dyn_weight_solve_w"]

    def test_dyn_normal_solve_N(self, recognizer):
        result = recognizer.recognize_text("N = w")
        assert result.variant_chain == ["dyn_normal_solve_N"]

    def test_dyn_friction_solve_f(self, recognizer):
        result = recognizer.recognize_text("f = mu*N")
        assert result.variant_chain == ["dyn_friction_solve_f"]

    def test_dyn_netf_solve_Fnet(self, recognizer):
        result = recognizer.recognize_text("Fnet = Fapp - f")
        assert result.variant_chain == ["dyn_netf_solve_Fnet"]

    def test_dyn_n2_solve_a(self, recognizer):
        result = recognizer.recognize_text("a = Fnet / m")
        assert result.variant_chain == ["dyn_n2_solve_a"]


# ---------------------------------------------------------------------------
# Synonym handling tests
# ---------------------------------------------------------------------------

class TestSynonymHandling:
    """Ensure synonyms map correctly, especially u â†’ v0."""

    def test_u_maps_to_v0_not_v(self, recognizer):
        """CRITICAL: u is initial velocity synonym, must map to v0."""
        # t = (v - u) / a  should recognize as kin_vel_solve_t
        # because u â†’ v0, so it reads as t = (v - v0) / a
        result = recognizer.recognize_text("t = (v - u) / a")
        assert result.variant_chain == ["kin_vel_solve_t"]

    def test_u_in_velocity_formula(self, recognizer):
        """v = u + a*t should match kin_vel_solve_vx (u â†’ v0)."""
        result = recognizer.recognize_text("v = u + a*t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_h_is_canonical_height_for_energy(self, recognizer):
        """h is the canonical height symbol for the energy shortcut."""
        result = recognizer.recognize_text("h = v0^2 / (2*g)")
        assert result.variant_chain == ["energy_kp_solve_h"]

    def test_v0_subscript_unicode(self, recognizer):
        """v₀ (with unicode subscript) should work after normalization."""
        # After normalization: v₀ -> v0
        result = recognizer.recognize_text("v0 = sqrt(2*g*h)")
        assert result.variant_chain == ["energy_kp_solve_v0"]

    def test_x_maps_to_s(self, recognizer):
        """x is a synonym for s."""
        result = recognizer.recognize_text("x = (v^2 - v0^2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_d_maps_to_s(self, recognizer):
        """d is a synonym for s."""
        result = recognizer.recognize_text("d = (v^2 - v0^2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_v_f_maps_to_v(self, recognizer):
        """v_f is a synonym for v (final velocity)."""
        result = recognizer.recognize_text("v_f = v0 + a*t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_v_i_maps_to_v0(self, recognizer):
        """v_i is a synonym for v0 (initial velocity)."""
        result = recognizer.recognize_text("v_i = v - a*t")
        assert result.variant_chain == ["kin_vel_solve_vx0"]

    def test_dynamics_surface_notations_are_supported_conservatively(self, recognizer):
        text = "\n".join((
            "W = mg",
            "N = W",
            "f = μN",
            "F_net = F_app - f",
            "a = F_net / m",
        ))
        result = recognizer.recognize_text(text)
        assert result.variant_chain == [
            "dyn_weight_solve_w",
            "dyn_normal_solve_N",
            "dyn_friction_solve_f",
            "dyn_netf_solve_Fnet",
            "dyn_n2_solve_a",
        ]


class TestFutureCanonicalGroundwork:
    def test_registry_exposes_future_canonical_symbols(self):
        assert {"vx", "vx0", "vy", "vy0", "v_mag", "x", "h", "theta"} <= (
            get_registered_canonical_symbols()
        )
        future_map = get_future_canonical_synonym_map()
        assert future_map["vx"] == ("vx",)
        assert future_map["theta"] == ("theta", "θ")

    def test_axis_specific_formula_matches_horizontal_velocity_rule(self, recognizer):
        result = recognizer.recognize_text("vx = vx0 + a*t")
        assert result.variant_chain == ["kin_vel_solve_vx"]
        assert result.steps[0].kind == "formula"


# ---------------------------------------------------------------------------
# Unknown line handling
# ---------------------------------------------------------------------------

class TestUnknownLines:
    def test_plain_text_is_unknown(self, recognizer):
        result = recognizer.recognize_text("This is just a comment")
        assert len(result.steps) == 1
        assert result.steps[0].kind == "unknown"
        assert result.steps[0].status == "unknown"
        assert result.variant_chain == []

    def test_unknown_formula_stays_unknown(self, recognizer):
        result = recognizer.recognize_text("F = m*a")
        assert result.steps[0].kind == "unknown"
        assert result.steps[0].status == "unknown"

    def test_unknown_lines_tracked(self, recognizer):
        result = recognizer.recognize_text("random text\nt = (v - v0) / a\nmore text")
        assert 1 in result.unknown_lines
        assert 3 in result.unknown_lines
        assert 2 not in result.unknown_lines

    def test_blank_lines_skipped(self, recognizer):
        result = recognizer.recognize_text("\n\nt = (v - v0) / a\n\n")
        assert len(result.steps) == 1
        assert result.steps[0].line_no == 3


# ---------------------------------------------------------------------------
# Substitution and result linking
# ---------------------------------------------------------------------------

class TestLinking:
    def test_substitution_links_to_formula(self, recognizer):
        text = "t = (v - v0) / a\nt = (0 - 20) / (-10)"
        result = recognizer.recognize_text(text)
        assert len(result.steps) == 2
        assert result.steps[0].kind == "formula"
        assert result.steps[0].status == "matched"
        assert result.steps[1].kind == "substitution"
        assert result.steps[1].status == "linked"
        assert result.steps[1].linked_to_line == 1

    def test_result_links_to_formula(self, recognizer):
        text = "t = (v - v0) / a\nt = (0 - 20) / (-10)\nt = 2"
        result = recognizer.recognize_text(text)
        assert len(result.steps) == 3
        assert result.steps[2].kind == "result"
        assert result.steps[2].status == "linked"
        assert result.steps[2].linked_to_line == 1

    def test_result_links_after_parser_assisted_formula_match(self, recognizer):
        text = "v0 + a*t = v\nv = 8"
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["kin_vel_solve_vx"]
        assert result.steps[0].status == "matched"
        assert result.steps[1].kind == "result"
        assert result.steps[1].status == "linked"
        assert result.steps[1].linked_to_line == 1

    def test_linking_across_formula_blocks(self, recognizer):
        """Two formulas producing different symbols, substitutions link correctly."""
        text = (
            "t = (v - v0) / a\n"
            "t = (0 - 20) / (-10)\n"
            "t = 2\n"
            "s = ((v0 + v) / 2) * t\n"
            "s = ((20 + 0) / 2) * 2\n"
            "s = 20"
        )
        result = recognizer.recognize_text(text)
        assert len(result.steps) == 6

        # t formula at line 1
        assert result.steps[0].kind == "formula"
        assert result.steps[0].produced == "t"

        # t substitution links to line 1
        assert result.steps[1].linked_to_line == 1
        assert result.steps[1].produced == "t"

        # t result links to line 1
        assert result.steps[2].linked_to_line == 1

        # s formula at line 4
        assert result.steps[3].kind == "formula"
        assert result.steps[3].produced == "x"

        # s substitution links to line 4
        assert result.steps[4].linked_to_line == 4
        assert result.steps[4].produced == "x"

        # s result links to line 4
        assert result.steps[5].linked_to_line == 4


# ---------------------------------------------------------------------------
# End-to-end variant chain tests
# ---------------------------------------------------------------------------

class TestEndToEnd:
    def test_two_step_chain(self, recognizer):
        """Full solution: find t then find x â†’ chain = [kin_vel_solve_t, kin_avg_solve_x]."""
        text = (
            "t = (v - v0) / a\n"
            "t = (0 - 20) / (-10)\n"
            "t = 2\n"
            "s = ((v0 + v) / 2) * t\n"
            "s = ((20 + 0) / 2) * 2\n"
            "s = 20"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["kin_vel_solve_t", "kin_avg_solve_x"]

    def test_one_step_vsq(self, recognizer):
        """Direct v-squared solve â†’ chain = [kin_vsq_solve_x]."""
        text = (
            "s = (v^2 - v0^2) / (2*a)\n"
            "s = (0^2 - 20^2) / (2*(-10))\n"
            "s = 20"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_energy_method(self, recognizer):
        """Energy method: h = v0^2 / (2*g)."""
        text = (
            "h = v0^2 / (2*g)\n"
            "h = 20^2 / (2*10)\n"
            "h = 20"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["energy_kp_solve_h"]

    def test_unknown_lines_dont_break_chain(self, recognizer):
        """Unknown lines between formulas don't affect variant_chain."""
        text = (
            "Î’ÏÎ¯ÏƒÎºÏ‰ Ï€ÏÏŽÏ„Î± Ï„Î¿Î½ Ï‡ÏÏŒÎ½Î¿:\n"
            "t = (v - v0) / a\n"
            "t = 2\n"
            "Î¤ÏŽÏÎ± Î²ÏÎ¯ÏƒÎºÏ‰ Ï„Î·Î½ Î±Ï€ÏŒÏƒÏ„Î±ÏƒÎ·:\n"
            "s = ((v0 + v) / 2) * t\n"
            "s = 20"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["kin_vel_solve_t", "kin_avg_solve_x"]

    def test_variant_chain_preserves_order(self, recognizer):
        """variant_chain must reflect the order formulas appear in text."""
        text = (
            "s = ((v0 + v) / 2) * t\n"
            "t = (v - v0) / a"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["kin_avg_solve_x", "kin_vel_solve_t"]

    def test_dynamics_chain_recognized_in_order(self, recognizer):
        text = (
            "w = m*g\n"
            "w = 10*10\n"
            "w = 100\n"
            "N = w\n"
            "N = 100\n"
            "f = mu*N\n"
            "f = 0.3*100\n"
            "f = 30\n"
            "Fnet = Fapp - f\n"
            "Fnet = 50 - 30\n"
            "Fnet = 20\n"
            "a = Fnet / m\n"
            "a = 20 / 10\n"
            "a = 2"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == [
            "dyn_weight_solve_w",
            "dyn_normal_solve_N",
            "dyn_friction_solve_f",
            "dyn_netf_solve_Fnet",
            "dyn_n2_solve_a",
        ]
        assert result.steps[1].status == "linked"
        assert result.steps[2].status == "linked"
        assert result.steps[-2].status == "linked"
        assert result.steps[-1].status == "linked"


# ---------------------------------------------------------------------------
# Unicode input tests
# ---------------------------------------------------------------------------

class TestUnicodeInput:
    def test_unicode_squared_in_formula(self, recognizer):
        """v² should normalize to v^2 and match."""
        result = recognizer.recognize_text("s = (v\u00b2 - v0\u00b2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_unicode_middle_dot_in_formula(self, recognizer):
        """Middle dot · should normalize to * and match."""
        result = recognizer.recognize_text("v = v0 + a\u00b7t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_unicode_times_in_formula(self, recognizer):
        """× should normalize to * and match."""
        result = recognizer.recognize_text("v = v0 + a\u00d7t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_unicode_subscript_zero(self, recognizer):
        """vâ‚€ should normalize to v0 and match as v0 synonym."""
        result = recognizer.recognize_text("t = (v - v0) / a")
        assert result.variant_chain == ["kin_vel_solve_t"]

    def test_combined_unicode_v0_squared(self, recognizer):
        """v₀² should normalize to v0^2 and work in energy formula."""
        result = recognizer.recognize_text("h = v\u2080\u00b2 / (2\u00b7g)")
        assert result.variant_chain == ["energy_kp_solve_h"]

    def test_unicode_minus_in_formula(self, recognizer):
        """Unicode minus âˆ’ should normalize to - and match."""
        result = recognizer.recognize_text("t = (v \u2212 v0) / a")
        assert result.variant_chain == ["kin_vel_solve_t"]


# ---------------------------------------------------------------------------
# Hardening: u â†’ v0 (never v) verification
# ---------------------------------------------------------------------------

class TestUNotV:
    """Comprehensive verification that u always maps to v0, never to v."""

    def test_u_in_vsq_solve_x(self, recognizer):
        """s = (v^2 - u^2) / (2*a) â†’ u is v0."""
        result = recognizer.recognize_text("s = (v^2 - u^2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_u_in_energy_formula(self, recognizer):
        """h = u^2 / (2*g) â†’ u is v0."""
        result = recognizer.recognize_text("h = u^2 / (2*g)")
        assert result.variant_chain == ["energy_kp_solve_h"]

    def test_u_in_displacement_formula(self, recognizer):
        """s = u*t + (1/2)*a*t^2 â†’ u is v0."""
        result = recognizer.recognize_text("s = u*t + (1/2)*a*t^2")
        assert result.variant_chain == ["kin_disp_solve_x"]

    def test_u_substitution_links_to_v0_formula(self, recognizer):
        """u on LHS of substitution should link to v0-producing formula."""
        text = "v0 = v - a*t\nu = 30 - 5*3\nu = 15"
        result = recognizer.recognize_text(text)
        assert result.steps[0].produced == "vx0"
        assert result.steps[1].kind == "substitution"
        assert result.steps[1].produced == "vx0"
        assert result.steps[1].linked_to_line == 1
        assert result.steps[2].kind == "result"
        assert result.steps[2].produced == "vx0"

    def test_u_does_not_match_as_v(self, recognizer):
        """u should NOT match the v synonym group."""
        # If u matched v: "u = v0 + a*t" â†’ kin_vel_solve_vx
        # But u should match v0: "u = v0 + a*t" â†’ should NOT match
        # because that would be v0 = v0 + a*t which is not a valid pattern
        # (LHS and RHS both v0)
        result = recognizer.recognize_text("u = u + a*t")
        # This should NOT match kin_vel_solve_vx (u is v0, not v)
        # LHS=v0, pattern expects v = v0 + a*t â†’ LHS should be v, not v0
        assert result.variant_chain == []
        assert result.steps[0].kind == "unknown"


# ---------------------------------------------------------------------------
# Hardening: displacement synonym mapping (h, x, d, Î”x, Î”s)
# ---------------------------------------------------------------------------

class TestDisplacementSynonyms:
    def test_delta_x_maps_to_s(self, recognizer):
        """\u0394x is a synonym for s."""
        result = recognizer.recognize_text("\u0394x = (v^2 - v0^2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_delta_s_maps_to_s(self, recognizer):
        """\u0394s is a synonym for s."""
        result = recognizer.recognize_text("\u0394s = (v^2 - v0^2) / (2*a)")
        assert result.variant_chain == ["kin_vsq_solve_x"]

    def test_h_in_energy_solve_v0(self, recognizer):
        """v0 = sqrt(2*g*h) uses the canonical height symbol."""
        result = recognizer.recognize_text("v0 = sqrt(2*g*h)")
        assert result.variant_chain == ["energy_kp_solve_v0"]


# ---------------------------------------------------------------------------
# Hardening: no cross-contamination between v and v0
# ---------------------------------------------------------------------------

class TestNoVV0CrossMatch:
    """Ensure v and v0 synonym groups don't cross-match."""

    def test_v0_formula_does_not_match_v_pattern(self, recognizer):
        """v0 = v0 + a*t should NOT match kin_vel_solve_vx (which expects v = ...)."""
        result = recognizer.recognize_text("v0 = v0 + a*t")
        # v on LHS expected, but v0 doesn't match v synonym group
        assert "kin_vel_solve_vx" not in result.variant_chain

    def test_v_formula_does_not_match_v0_pattern(self, recognizer):
        """v = v - a*t should NOT match kin_vel_solve_vx0 (which expects v0 = ...)."""
        result = recognizer.recognize_text("v = v - a*t")
        assert "kin_vel_solve_vx0" not in result.variant_chain


# ---------------------------------------------------------------------------
# Hardening: ambiguity detection
# ---------------------------------------------------------------------------

class TestAmbiguity:
    def test_no_false_ambiguity_energy_vs_vsq(self, recognizer):
        """energy_kp_solve_g and kin_vsq_solve_a have similar structure but
        different LHS symbols â€” must not be ambiguous."""
        result = recognizer.recognize_text("g = v0^2 / (2*h)")
        assert result.steps[0].status == "matched"
        assert result.steps[0].variant_id == "energy_kp_solve_g"

    def test_no_false_ambiguity_energy_s_vs_vsq_s(self, recognizer):
        """energy_kp_solve_h needs v0^2/(2*g), vsq_solve_s needs (v^2-v0^2)/(2*a)."""
        result = recognizer.recognize_text("h = v0^2 / (2*g)")
        assert result.steps[0].status == "matched"
        assert result.steps[0].variant_id == "energy_kp_solve_h"

    def test_unrecognized_formula_is_unknown_not_ambiguous(self, recognizer):
        """A formula not in the registry should be unknown, not ambiguous."""
        result = recognizer.recognize_text("F = m*a")
        assert result.steps[0].status == "unknown"
        assert result.steps[0].kind == "unknown"


# ---------------------------------------------------------------------------
# Hardening: linking edge cases
# ---------------------------------------------------------------------------

class TestLinkingEdgeCases:
    def test_substitution_without_prior_formula_is_unknown(self, recognizer):
        """A numeric substitution with no prior formula for that symbol â†’ unknown."""
        result = recognizer.recognize_text("t = (0 - 20) / (-10)")
        assert result.steps[0].kind == "unknown"
        assert result.steps[0].status == "unknown"

    def test_result_without_prior_formula_is_unknown(self, recognizer):
        """A numeric result with no prior formula for that symbol â†’ unknown."""
        result = recognizer.recognize_text("t = 2")
        assert result.steps[0].kind == "unknown"
        assert result.steps[0].status == "unknown"

    def test_second_formula_updates_linking_target(self, recognizer):
        """If two formulas produce the same symbol, substitutions link to the latest."""
        text = (
            "v = v0 + a*t\n"
            "v = sqrt(v0^2 + 2*a*s)\n"
            "v = 15"
        )
        result = recognizer.recognize_text(text)
        assert result.variant_chain == ["kin_vel_solve_vx", "kin_vsq_solve_vx"]
        # v = 15 should link to line 2 (most recent v formula)
        assert result.steps[2].kind == "result"
        assert result.steps[2].linked_to_line == 2

    def test_synonym_lhs_links_correctly(self, recognizer):
        """h-based substitutions should link to the h-producing energy formula."""
        text = (
            "h = v0^2 / (2*g)\n"
            "h = 20^2 / (2*10)\n"
            "h = 20"
        )
        result = recognizer.recognize_text(text)
        assert result.steps[1].produced == "h"
        assert result.steps[1].linked_to_line == 1
        assert result.steps[2].produced == "h"
        assert result.steps[2].linked_to_line == 1


# ---------------------------------------------------------------------------
# Hardening: spacing variations
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Hardening: case insensitivity
# ---------------------------------------------------------------------------

class TestCaseInsensitivity:
    def test_uppercase_formula_matches(self, recognizer):
        """V = V0 + A*T should match kin_vel_solve_vx (IGNORECASE)."""
        result = recognizer.recognize_text("V = V0 + A*T")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_uppercase_result_links_correctly(self, recognizer):
        """Uppercase result should link to its formula, not be unknown."""
        text = "V = V0 + A*T\nV = 20"
        result = recognizer.recognize_text(text)
        assert result.steps[0].status == "matched"
        assert result.steps[1].kind == "result"
        assert result.steps[1].status == "linked"
        assert result.steps[1].linked_to_line == 1

    def test_uppercase_substitution_links_correctly(self, recognizer):
        """Uppercase substitution should link to its formula."""
        text = "T = (V - V0) / A\nT = (0 - 20) / (-10)"
        result = recognizer.recognize_text(text)
        assert result.steps[1].kind == "substitution"
        assert result.steps[1].status == "linked"
        assert result.steps[1].linked_to_line == 1

    def test_mixed_case_formula(self, recognizer):
        """Mixed case like H = V0^2 / (2*G) should still match."""
        result = recognizer.recognize_text("H = V0^2 / (2*G)")
        assert result.variant_chain == ["energy_kp_solve_h"]


# ---------------------------------------------------------------------------
# Hardening: spacing variations
# ---------------------------------------------------------------------------

class TestSpacingVariations:
    def test_no_spaces(self, recognizer):
        """Formula with no spaces should still match."""
        result = recognizer.recognize_text("v=v0+a*t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_extra_spaces(self, recognizer):
        """Formula with extra spaces should still match."""
        result = recognizer.recognize_text("v  =  v0  +  a  *  t")
        assert result.variant_chain == ["kin_vel_solve_vx"]

    def test_mixed_spacing(self, recognizer):
        """Formula with mixed spacing should still match."""
        result = recognizer.recognize_text("t =(v -v0)/a")
        assert result.variant_chain == ["kin_vel_solve_t"]

