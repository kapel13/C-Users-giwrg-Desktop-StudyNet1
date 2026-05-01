"""Tests for `physics/ingestion/engine/regime_rule_registry.py`.

Per ARCHITECTURE.md §"regime_rule_registry.py" + §DF-2.

Provides the tag → rule-family translation that PR-12's skill_rules
consumes. Per-segment excludes (NOT global) — fix for v2 bug where
`no_friction` on one segment silently suppressed friction on all
segments of the same exercise.
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.parsed_exercise import SegmentRegime
from prototype_v3.subject_modules.physics.ingestion.engine.regime_rule_registry import (
    _BOOTSTRAP_KEYWORD_TAGS,
    KNOWN_REGIME_TAGS,
    TAG_RULE_EFFECTS,
    TagRuleEffect,
    resolve_rule_families_from_tags,
    resolve_segment_rule_families,
)


# ======================================================================
# TagRuleEffect dataclass — frozen, hashable
# ======================================================================
class TestTagRuleEffectDataclass:
    def test_default_empty_includes_excludes(self) -> None:
        eff = TagRuleEffect()
        assert eff.includes == frozenset()
        assert eff.excludes == frozenset()

    def test_with_includes(self) -> None:
        eff = TagRuleEffect(includes=frozenset({"a", "b"}))
        assert "a" in eff.includes

    def test_frozen_hashable(self) -> None:
        eff = TagRuleEffect(includes=frozenset({"a"}))
        assert hash(eff) == hash(eff)


# ======================================================================
# KNOWN_REGIME_TAGS — must equal TAG_RULE_EFFECTS keys
# ======================================================================
class TestKnownRegimeTags:
    def test_thirteen_tags(self) -> None:
        assert len(KNOWN_REGIME_TAGS) == 13

    def test_known_tags_match_table_keys(self) -> None:
        assert frozenset(TAG_RULE_EFFECTS.keys()) == KNOWN_REGIME_TAGS

    def test_each_named_tag_present(self) -> None:
        expected = {
            "free_flight",
            "constant_acceleration",
            "uniform_velocity",
            "constant_acceleration_shared",
            "contact",
            "no_friction",
            "rough_surface",
            "moving_right",
            "moving_left",
            "inclined_plane",
            "sliding_down",
            "sliding_up",
            "projectile_launch",
        }
        assert frozenset(expected) == KNOWN_REGIME_TAGS


# ======================================================================
# resolve_rule_families_from_tags — single-segment resolution
# ======================================================================
class TestResolveRuleFamiliesFromTags:
    def test_empty_input_empty_output(self) -> None:
        assert resolve_rule_families_from_tags(frozenset()) == frozenset()

    def test_unknown_tag_silently_ignored(self) -> None:
        """Defensive: unknown tag should not crash; just contribute nothing."""
        # Stage 2 catches unknown tags upstream, but registry is forgiving
        result = resolve_rule_families_from_tags(frozenset({"not_a_real_tag"}))
        assert result == frozenset()

    def test_contact_includes_flat_fy_families(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"contact"}))
        assert "flat.fy_force_sum" in result
        assert "flat.fy_equilibrium" in result
        assert "dynamics.weight_y" in result

    def test_rough_surface_includes_friction_only(self) -> None:
        """Slimmed in v3: only `dynamics.friction`, no v2 shortcut families."""
        result = resolve_rule_families_from_tags(frozenset({"rough_surface"}))
        assert "dynamics.friction" in result
        # v2 shortcut families MUST NOT appear
        assert "rough_surface.constraint_normal_horizontal" not in result
        assert "rough_surface.constraint_horizontal_net_force" not in result

    def test_moving_right_includes_signed_friction(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"moving_right"}))
        assert "flat.fx_friction_moving_right" in result
        assert "energy.work_friction_flat" in result

    def test_no_friction_includes_mechanical_conservation(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"no_friction"}))
        assert "energy.mechanical_conservation" in result

    def test_no_friction_excludes_friction(self) -> None:
        # When `no_friction` is the only tag, dynamics.friction is excluded
        result = resolve_rule_families_from_tags(frozenset({"no_friction"}))
        assert "dynamics.friction" not in result

    def test_inclined_plane_includes_slope_families(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"inclined_plane"}))
        assert "inclined_plane.gravity_decomposition" in result
        assert "inclined_plane.path_geometry" in result
        assert "inclined_plane.perp_force_sum" in result
        assert "inclined_plane.perp_equilibrium" in result
        assert "inclined_plane.newton_perp" in result
        assert "inclined_plane.newton_slope" in result
        assert "inclined_plane.velocity_magnitude_definition" in result

    def test_inclined_plane_excludes_flat_frame_families(self) -> None:
        """inclined_plane suppresses flat-frame conflicts."""
        result = resolve_rule_families_from_tags(frozenset({"inclined_plane"}))
        assert "dynamics.weight_y" not in result
        assert "flat.fy_force_sum" not in result
        assert "flat.fy_equilibrium" not in result
        assert "kinematics.const_accel" not in result
        assert "kinematics.uniform" not in result

    def test_sliding_down_includes_signed_friction_and_velocity_sign(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"sliding_down"}))
        assert "inclined_plane.fs_friction_down" in result
        assert "energy.work_friction_inclined" in result
        assert "inclined_plane.velocity_sign_down" in result

    def test_sliding_up_includes_signed_friction_and_velocity_sign(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"sliding_up"}))
        assert "inclined_plane.fs_friction_up" in result
        assert "energy.work_friction_inclined" in result
        assert "inclined_plane.velocity_sign_up" in result

    def test_constant_acceleration_includes_both_kinematic_variants(self) -> None:
        """Tag activates BOTH flat and inclined kinematic families;
        natural gating: vs/as/ds never appear on flat → inclined never fires."""
        result = resolve_rule_families_from_tags(frozenset({"constant_acceleration"}))
        assert "kinematics.const_accel" in result
        assert "inclined_plane.kinematics_const_accel" in result

    def test_uniform_velocity_includes_both_kinematic_variants(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"uniform_velocity"}))
        assert "kinematics.uniform" in result
        assert "inclined_plane.kinematics_uniform" in result

    def test_free_flight_includes_projectile_motion_and_conservation(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"free_flight"}))
        assert "projectile.velocity_update_x" in result
        assert "projectile.velocity_update_y" in result
        assert "projectile.displacement_update_x" in result
        assert "projectile.displacement_update_y" in result
        assert "energy.mechanical_conservation" in result

    def test_free_flight_excludes_friction(self) -> None:
        result = resolve_rule_families_from_tags(frozenset({"free_flight"}))
        assert "dynamics.friction" not in result

    def test_projectile_launch_includes_decomposition_gate(self) -> None:
        """projectile_launch tag carries the gate flag for the launch
        decomposition (read by skill_rules dispatcher)."""
        result = resolve_rule_families_from_tags(frozenset({"projectile_launch"}))
        assert "kinematics.projectile_launch_decomposition" in result

    def test_constant_acceleration_shared_includes_self_marker(self) -> None:
        """Gate flag readable by skill_rules dispatcher."""
        result = resolve_rule_families_from_tags(frozenset({"constant_acceleration_shared"}))
        assert "constant_acceleration_shared" in result


# ======================================================================
# resolve_rule_families_from_tags — multi-tag combinations
# ======================================================================
class TestResolveCombinations:
    def test_inclined_no_friction_combo(self) -> None:
        """inclined_plane + no_friction: flat excludes hold; energy
        conservation included."""
        result = resolve_rule_families_from_tags(frozenset({"inclined_plane", "no_friction"}))
        # Excludes from inclined_plane apply
        assert "kinematics.const_accel" not in result
        assert "flat.fy_force_sum" not in result
        # no_friction's exclude (dynamics.friction) applies
        assert "dynamics.friction" not in result
        # no_friction adds energy conservation
        assert "energy.mechanical_conservation" in result
        # Inclined-frame families present
        assert "inclined_plane.gravity_decomposition" in result

    def test_rough_surface_moving_right_combo(self) -> None:
        result = resolve_rule_families_from_tags(
            frozenset({"contact", "rough_surface", "moving_right", "constant_acceleration"})
        )
        assert "dynamics.friction" in result
        assert "flat.fx_friction_moving_right" in result
        assert "energy.work_friction_flat" in result
        assert "kinematics.const_accel" in result

    def test_inclined_sliding_down_full_chain(self) -> None:
        result = resolve_rule_families_from_tags(
            frozenset({"inclined_plane", "rough_surface", "sliding_down", "constant_acceleration"})
        )
        assert "inclined_plane.gravity_decomposition" in result
        assert "inclined_plane.fs_friction_down" in result
        assert "inclined_plane.velocity_sign_down" in result
        assert "inclined_plane.kinematics_const_accel" in result
        assert "dynamics.friction" in result
        # Flat-frame still excluded
        assert "kinematics.const_accel" not in result


# ======================================================================
# resolve_segment_rule_families — per-segment, NO global excludes (v2 bug fix)
# ======================================================================
class TestResolveSegmentRuleFamilies:
    def test_empty_input_empty_dict(self) -> None:
        assert resolve_segment_rule_families([]) == {}

    def test_single_segment(self) -> None:
        seg = SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])
        result = resolve_segment_rule_families([seg])
        assert ("a", "b") in result
        assert "flat.fy_force_sum" in result[("a", "b")]

    def test_v2_bug_fix_excludes_per_segment(self) -> None:
        """The v2 bug: `no_friction` on one segment suppressed `dynamics.friction`
        on ALL segments. v3: excludes apply per-segment only."""
        seg1 = SegmentRegime(from_phase="a", to_phase="b", tags=["contact", "rough_surface"])
        seg2 = SegmentRegime(from_phase="b", to_phase="c", tags=["no_friction"])
        result = resolve_segment_rule_families([seg1, seg2])
        # Segment 1 has friction (rough surface)
        assert "dynamics.friction" in result[("a", "b")]
        # Segment 2 has no_friction → excludes dynamics.friction (locally)
        assert "dynamics.friction" not in result[("b", "c")]

    def test_inclined_segment_isolated_from_flat(self) -> None:
        seg1 = SegmentRegime(from_phase="a", to_phase="b", tags=["contact", "no_friction"])
        seg2 = SegmentRegime(from_phase="b", to_phase="c", tags=["inclined_plane", "no_friction"])
        result = resolve_segment_rule_families([seg1, seg2])
        # Flat segment retains flat-frame families
        assert "flat.fy_force_sum" in result[("a", "b")]
        assert "kinematics.const_accel" not in result[("a", "b")]  # but no kinematic tag
        # Inclined segment excludes flat-frame
        assert "flat.fy_force_sum" not in result[("b", "c")]
        assert "inclined_plane.gravity_decomposition" in result[("b", "c")]

    def test_returns_frozenset_values(self) -> None:
        seg = SegmentRegime(from_phase="a", to_phase="b", tags=["contact"])
        result = resolve_segment_rule_families([seg])
        assert isinstance(result[("a", "b")], frozenset)


# ======================================================================
# _BOOTSTRAP_KEYWORD_TAGS — DF-2 bootstrap
# ======================================================================
class TestBootstrapKeywordTags:
    def test_at_least_twenty_entries(self) -> None:
        """Spec line 4603: ≥20 unambiguous bootstrap entries."""
        assert len(_BOOTSTRAP_KEYWORD_TAGS) >= 20

    def test_all_values_are_known_tags(self) -> None:
        """Every value must be in KNOWN_REGIME_TAGS."""
        for keyword, tag in _BOOTSTRAP_KEYWORD_TAGS.items():
            assert tag in KNOWN_REGIME_TAGS, f"{keyword!r} → {tag!r} not in KNOWN_REGIME_TAGS"

    def test_keys_are_lowercase_greek_strings(self) -> None:
        """Keys are matched against `statement.lower()` per spec."""
        for keyword in _BOOTSTRAP_KEYWORD_TAGS:
            assert keyword == keyword.lower(), f"{keyword!r} should be lowercase"
            # Must contain at least one Greek character
            assert any("Ͱ" <= ch <= "Ͽ" or "ἀ" <= ch <= "῿" for ch in keyword), (
                f"{keyword!r} must contain Greek letters"
            )

    def test_covers_acceptance_fixture_vocabulary(self) -> None:
        """Sanity: bootstrap covers the recurring tag set used by acceptance fixtures."""
        values = set(_BOOTSTRAP_KEYWORD_TAGS.values())
        # Tags expected to be reachable from bootstrap keywords:
        expected_coverage = {
            "no_friction",
            "rough_surface",
            "inclined_plane",
            "free_flight",
            "projectile_launch",
            "uniform_velocity",
            "constant_acceleration",
            "constant_acceleration_shared",
        }
        assert expected_coverage <= values
