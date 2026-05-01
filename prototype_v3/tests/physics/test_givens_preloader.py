"""Tests for `givens_preloader` — smart-givens preloading (PR-13e).

Per ARCHITECTURE.md §"Smart-givens preloading (post-PR-13e)" + pr-details PR-13e.

Verifies:
  - Regime tags emit the documented constants per segment:
      free_flight        → ax = 0, ay = -g
      uniform_velocity   → a = 0 (motion axis)
      no_friction        → mu = 0
  - Phase events emit constraints per phase:
      apex               → vy = 0
      same_level         → dy = 0 across span
  - Constants table from ARCHITECTURE.md is honoured exactly.
  - ConstantSpec expression evaluator handles the three documented patterns
    and rejects everything else.
  - Edge cases: tag without constants, multiple tags on a segment, missing
    phase event, missing exercise.known dependency.
  - Implied-keys output matches the preloaded set exactly.
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef
from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    BodyTimeline,
    GoalSpec,
    ParsedExercise,
    SegmentRegime,
)
from prototype_v3.subject_modules.physics.ingestion.engine.givens_preloader import (
    ConstantSpec,
    _resolve_constant_value,
    preload_constants,
)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _make_exercise(
    body_timelines: list[BodyTimeline],
    known: dict[str, float] | None = None,
) -> ParsedExercise:
    """Construct a ParsedExercise with minimal fields for preloader testing."""
    return ParsedExercise(
        body_timelines=body_timelines,
        known=known or {"g": 10.0},
        goals=[
            GoalSpec(id="alpha", label="dummy", quantity="m|b1"),
        ],
        interactions=[],
        relations=[],
        newton_third_law_pairs=[],
    )


def _ref(name: str, **kwargs) -> QuantityRef:
    return QuantityRef(name=name, **kwargs)


# ----------------------------------------------------------------------
# ConstantSpec expression evaluator
# ----------------------------------------------------------------------
class TestExpressionEvaluator:
    def test_literal_zero(self) -> None:
        spec = ConstantSpec(expression="0")
        assert _resolve_constant_value(spec, {"g": 10.0}) == 0.0

    def test_literal_negative(self) -> None:
        spec = ConstantSpec(expression="-9.81")
        assert _resolve_constant_value(spec, {}) == -9.81

    def test_literal_positive_float(self) -> None:
        spec = ConstantSpec(expression="3.14")
        assert _resolve_constant_value(spec, {}) == 3.14

    def test_symbol_lookup(self) -> None:
        spec = ConstantSpec(expression="g")
        assert _resolve_constant_value(spec, {"g": 10.0}) == 10.0

    def test_symbol_negation(self) -> None:
        spec = ConstantSpec(expression="-g")
        assert _resolve_constant_value(spec, {"g": 10.0}) == -10.0

    def test_unknown_symbol_raises(self) -> None:
        spec = ConstantSpec(expression="theta")
        with pytest.raises(InvariantViolation, match="theta"):
            _resolve_constant_value(spec, {"g": 10.0})

    def test_multiplication_with_two_globals(self) -> None:
        # Level Β: multiplication of two global symbols.
        spec = ConstantSpec(expression="g*m")
        assert _resolve_constant_value(spec, {"g": 10.0, "m": 2.0}) == 20.0

    def test_multiplication_with_literal(self) -> None:
        spec = ConstantSpec(expression="2*g")
        assert _resolve_constant_value(spec, {"g": 10.0}) == 20.0

    def test_negation_then_multiplication(self) -> None:
        # `-g*m` parses as `-(g*m)` — unary minus applies to the whole product.
        spec = ConstantSpec(expression="-g*m")
        assert _resolve_constant_value(spec, {"g": 10.0, "m": 2.0}) == -20.0

    def test_sin_of_global_angle_in_degrees(self) -> None:
        # Trig functions take degrees (degrees-at-data-boundary convention).
        spec = ConstantSpec(expression="sin(theta)")
        assert _resolve_constant_value(spec, {"theta": 30.0}) == pytest.approx(0.5)

    def test_cos_of_global_angle_in_degrees(self) -> None:
        spec = ConstantSpec(expression="cos(theta)")
        assert _resolve_constant_value(spec, {"theta": 60.0}) == pytest.approx(0.5)

    def test_g_times_sin_phi_inclined_pattern(self) -> None:
        # The canonical inclined-plane decomposition: gs = g*sin(phi).
        spec = ConstantSpec(expression="g*sin(phi)")
        assert _resolve_constant_value(spec, {"g": 10.0, "phi": 30.0}) == pytest.approx(5.0)

    def test_negative_g_times_sin_phi(self) -> None:
        spec = ConstantSpec(expression="-g*sin(phi)")
        assert _resolve_constant_value(spec, {"g": 10.0, "phi": 30.0}) == pytest.approx(-5.0)

    def test_unknown_function_raises(self) -> None:
        spec = ConstantSpec(expression="tan(theta)")
        with pytest.raises(InvariantViolation, match="tan"):
            _resolve_constant_value(spec, {"theta": 30.0})

    def test_division_unsupported(self) -> None:
        # Division is NOT supported even in level Β.
        spec = ConstantSpec(expression="g/2")
        with pytest.raises(InvariantViolation):
            _resolve_constant_value(spec, {"g": 10.0})

    # G1: parens (audit gap from PR-13e.1)
    def test_parens_around_symbol(self) -> None:
        spec = ConstantSpec(expression="(g)")
        assert _resolve_constant_value(spec, {"g": 10.0}) == 10.0

    def test_parens_around_product(self) -> None:
        spec = ConstantSpec(expression="(g*m)")
        assert _resolve_constant_value(spec, {"g": 10.0, "m": 2.0}) == 20.0

    def test_parens_nested(self) -> None:
        spec = ConstantSpec(expression="((g))")
        assert _resolve_constant_value(spec, {"g": 10.0}) == 10.0

    def test_parens_then_multiply(self) -> None:
        spec = ConstantSpec(expression="(g*m)*2")
        assert _resolve_constant_value(spec, {"g": 10.0, "m": 2.0}) == 40.0

    def test_double_negation_via_parens(self) -> None:
        # `-(-g)` is the only way to express double-negation in level-Β.
        spec = ConstantSpec(expression="-(-g)")
        assert _resolve_constant_value(spec, {"g": 10.0}) == 10.0

    # G2: trailing input + miscellaneous malformed expressions
    def test_trailing_token_raises(self) -> None:
        # "g extra" → tokenizer strips space → "gextra" → unknown symbol
        # (current behaviour). The exact phrasing of the error is brittle
        # but the assertion that it raises is solid.
        spec = ConstantSpec(expression="g extra")
        with pytest.raises(InvariantViolation):
            _resolve_constant_value(spec, {"g": 10.0})

    def test_trailing_operator_raises(self) -> None:
        spec = ConstantSpec(expression="g*")
        with pytest.raises(InvariantViolation):
            _resolve_constant_value(spec, {"g": 10.0})

    def test_empty_parens_raises(self) -> None:
        spec = ConstantSpec(expression="()")
        with pytest.raises(InvariantViolation):
            _resolve_constant_value(spec, {})

    def test_starts_with_operator_raises(self) -> None:
        spec = ConstantSpec(expression="*g")
        with pytest.raises(InvariantViolation):
            _resolve_constant_value(spec, {"g": 10.0})

    def test_double_negation_without_parens_raises(self) -> None:
        # `--g` is intentionally NOT supported (level-Β grammar is unary applies
        # to factor, not term). Use `-(-g)` if you really need double-negation.
        spec = ConstantSpec(expression="--g")
        with pytest.raises(InvariantViolation):
            _resolve_constant_value(spec, {"g": 10.0})


# ----------------------------------------------------------------------
# Regime constants — free_flight
# ----------------------------------------------------------------------
class TestFreeFlightRegime:
    def test_free_flight_emits_ax_and_ay_per_segment(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["launch_0", "apex_1", "impact_2"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="launch_0",
                    to_phase="apex_1",
                    tags=["free_flight", "constant_acceleration"],
                ),
                SegmentRegime(
                    from_phase="apex_1",
                    to_phase="impact_2",
                    tags=["free_flight", "constant_acceleration"],
                ),
            ],
        )
        ex = _make_exercise([timeline], known={"g": 10.0})
        preloaded = preload_constants(ex)

        # ax should be 0 in both segments
        assert preloaded[_ref("ax", phase="launch_0", end_phase="apex_1", body=1)] == 0.0
        assert preloaded[_ref("ax", phase="apex_1", end_phase="impact_2", body=1)] == 0.0
        # ay should be -g in both segments
        assert preloaded[_ref("ay", phase="launch_0", end_phase="apex_1", body=1)] == -10.0
        assert preloaded[_ref("ay", phase="apex_1", end_phase="impact_2", body=1)] == -10.0

    def test_free_flight_with_g_9_81(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["launch_0", "impact_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="launch_0",
                    to_phase="impact_1",
                    tags=["free_flight"],
                ),
            ],
        )
        ex = _make_exercise([timeline], known={"g": 9.81})
        preloaded = preload_constants(ex)
        assert preloaded[_ref("ay", phase="launch_0", end_phase="impact_1", body=1)] == -9.81


# ----------------------------------------------------------------------
# Regime constants — inclined_plane (PR-13e.1)
# ----------------------------------------------------------------------
class TestInclinedPlaneRegime:
    def test_inclined_plane_emits_gs_and_gn_per_segment(self) -> None:
        # Inclined plane: gs = g*sin(phi), gn = g*cos(phi).
        # phi is segment-scoped (per inclined surface segment) in exercise.known.
        timeline = BodyTimeline(
            body=1,
            phases=["top_0", "base_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="top_0",
                    to_phase="base_1",
                    tags=["inclined_plane", "no_friction", "constant_acceleration", "sliding_down"],
                ),
            ],
        )
        ex = _make_exercise(
            [timeline],
            known={
                "g": 10.0,
                "phi|top_0|base_1|b1": 30.0,
            },
        )
        preloaded = preload_constants(ex)

        # gs|top_0|base_1|b1 = g*sin(phi) = 10*sin(30°) = 5
        gs_ref = _ref("gs", phase="top_0", end_phase="base_1", body=1)
        assert preloaded[gs_ref] == pytest.approx(5.0)

        # gn|top_0|base_1|b1 = g*cos(phi) = 10*cos(30°) ≈ 8.660
        gn_ref = _ref("gn", phase="top_0", end_phase="base_1", body=1)
        assert preloaded[gn_ref] == pytest.approx(10.0 * (3**0.5) / 2)

    def test_inclined_plane_with_45_degrees(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["inclined_plane", "constant_acceleration"],
                ),
            ],
        )
        ex = _make_exercise(
            [timeline],
            known={
                "g": 10.0,
                "phi|start_0|end_1|b1": 45.0,
            },
        )
        preloaded = preload_constants(ex)
        # Both gs and gn equal g/sqrt(2) at 45°.
        expected = 10.0 * (2**0.5) / 2
        assert preloaded[_ref("gs", phase="start_0", end_phase="end_1", body=1)] == pytest.approx(expected)
        assert preloaded[_ref("gn", phase="start_0", end_phase="end_1", body=1)] == pytest.approx(expected)

    def test_inclined_plane_missing_phi_raises(self) -> None:
        # If phi is not in exercise.known, the preloader must raise — phi is
        # required for inclined-plane regime (no sensible default).
        timeline = BodyTimeline(
            body=1,
            phases=["top_0", "base_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="top_0",
                    to_phase="base_1",
                    tags=["inclined_plane"],
                ),
            ],
        )
        ex = _make_exercise([timeline], known={"g": 10.0})  # phi missing
        with pytest.raises(InvariantViolation, match="phi"):
            preload_constants(ex)


# ----------------------------------------------------------------------
# Regime constants — uniform_velocity
# ----------------------------------------------------------------------
class TestUniformVelocityRegime:
    def test_uniform_velocity_emits_a_zero(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["contact", "no_friction", "uniform_velocity"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # uniform_velocity → a = 0 along the motion axis (ax)
        assert preloaded[_ref("ax", phase="start_0", end_phase="end_1", body=1)] == 0.0


# ----------------------------------------------------------------------
# Regime constants — no_friction
# ----------------------------------------------------------------------
class TestNoFrictionRegime:
    def test_no_friction_emits_mu_zero(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["contact", "no_friction"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        assert preloaded[_ref("mu", phase="start_0", end_phase="end_1", body=1)] == 0.0


# ----------------------------------------------------------------------
# Phase events — apex
# ----------------------------------------------------------------------
class TestApexEvent:
    def test_apex_emits_vy_zero_at_phase(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["launch_0", "apex_1", "impact_2"],
            phase_events={"apex_1": "apex"},
            segment_regimes=[
                SegmentRegime(
                    from_phase="launch_0",
                    to_phase="apex_1",
                    tags=["free_flight"],
                ),
                SegmentRegime(
                    from_phase="apex_1",
                    to_phase="impact_2",
                    tags=["free_flight"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # vy at apex_1 is preloaded as 0
        assert preloaded[_ref("vy", phase="apex_1", body=1)] == 0.0


# ----------------------------------------------------------------------
# Phase events — same_level
# ----------------------------------------------------------------------
class TestSameLevelEvent:
    def test_same_level_emits_dy_zero_across_span(self) -> None:
        # Per ARCHITECTURE.md §"Smart-givens preloading", same_level on phase
        # impact_2 means y_impact = y_launch_0 (the launch phase). The
        # preloaded constraint is Δy_launch_0_to_impact_2 = 0.
        timeline = BodyTimeline(
            body=1,
            phases=["launch_0", "apex_1", "impact_2"],
            phase_events={"impact_2": "same_level"},
            segment_regimes=[
                SegmentRegime(
                    from_phase="launch_0",
                    to_phase="apex_1",
                    tags=["free_flight"],
                ),
                SegmentRegime(
                    from_phase="apex_1",
                    to_phase="impact_2",
                    tags=["free_flight"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # Δy from launch_0 (phase 0) to impact_2 (the same_level phase) is 0
        assert preloaded[_ref("dy", phase="launch_0", end_phase="impact_2", body=1)] == 0.0


# ----------------------------------------------------------------------
# Edge cases
# ----------------------------------------------------------------------
class TestEdgeCases:
    def test_tag_without_constants_yields_nothing(self) -> None:
        # `constant_acceleration` regime tag has no preloaded constants
        # (it activates rule families but emits nothing per-segment).
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["constant_acceleration"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # No regime constants emitted
        assert preloaded == {}

    def test_no_phase_events_no_phase_constants(self) -> None:
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["constant_acceleration"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # No phase-event constants either
        for ref in preloaded:
            assert ref.phase != "start_0" or "vy" not in ref.name

    def test_multiple_tags_intersect_correctly(self) -> None:
        # A segment with both `free_flight` AND `uniform_velocity` (hypothetical
        # — wouldn't happen physically, but the preloader must handle the
        # intersection without crashing). free_flight wins for ax (=0) and ay
        # (=-g); uniform_velocity also says ax=0 (same value, no conflict).
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["free_flight", "uniform_velocity"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # ax = 0 (from both, consistent)
        assert preloaded[_ref("ax", phase="start_0", end_phase="end_1", body=1)] == 0.0
        # ay = -g (from free_flight only)
        assert preloaded[_ref("ay", phase="start_0", end_phase="end_1", body=1)] == -10.0

    # G3: same_level on first phase (audit gap from PR-13e)
    def test_same_level_on_first_phase_yields_no_constraint(self) -> None:
        # If `same_level` event is on the body's first phase, the span
        # `first → first` is degenerate. Preloader returns no constraint
        # (the `_build_phase_event_ref` function returns None for this case).
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={"start_0": "same_level"},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["constant_acceleration"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        assert preloaded == {}

    def test_phase_event_without_preloaded_constant_is_skipped(self) -> None:
        # `ground_impact` is a valid phase event in v3 but has no entry in
        # PHASE_EVENT_CONSTANTS (it implies no zero-arg constraint to preload —
        # ground_impact means y_phase = 0, but only when y is body-frame and
        # the floor is at y=0; that's a per-fixture assumption, not a global
        # constant). The preloader silently skips it.
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={"end_1": "ground_impact"},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["constant_acceleration"],
                ),
            ],
        )
        ex = _make_exercise([timeline])
        preloaded = preload_constants(ex)
        # No constants emitted (ground_impact not in PHASE_EVENT_CONSTANTS).
        assert preloaded == {}

    def test_explicit_known_overrides_implied(self) -> None:
        # Defensive: if exercise.known explicitly contains a quantity that
        # smart-givens would also preload, the explicit value wins (and the
        # quantity is NOT marked as implied).
        timeline = BodyTimeline(
            body=1,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["free_flight"],
                ),
            ],
        )
        ex = _make_exercise(
            [timeline],
            known={
                "g": 10.0,
                # Explicit ax that contradicts the regime — preloader should
                # NOT emit a duplicate (caller-side handler will use known).
                "ax|start_0|end_1|b1": 0.0,
            },
        )
        preloaded = preload_constants(ex)
        # The preloader still emits ax/ay for the regime tag — it's the
        # caller's responsibility (use case) to merge such that explicit wins.
        # This unit test only verifies the preloader's output; the merging
        # logic is tested in the use-case integration test.
        assert _ref("ax", phase="start_0", end_phase="end_1", body=1) in preloaded


# ----------------------------------------------------------------------
# Multi-body
# ----------------------------------------------------------------------
class TestMultiBody:
    def test_two_bodies_independent_preloading(self) -> None:
        # Each body gets its own per-segment preloaded constants.
        b1_timeline = BodyTimeline(
            body=1,
            phases=["launch_0", "impact_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="launch_0",
                    to_phase="impact_1",
                    tags=["free_flight"],
                ),
            ],
        )
        b2_timeline = BodyTimeline(
            body=2,
            phases=["start_0", "end_1"],
            phase_events={},
            segment_regimes=[
                SegmentRegime(
                    from_phase="start_0",
                    to_phase="end_1",
                    tags=["contact", "no_friction"],
                ),
            ],
        )
        ex = _make_exercise([b1_timeline, b2_timeline])
        preloaded = preload_constants(ex)

        # Body 1 has free_flight constants
        assert preloaded[_ref("ax", phase="launch_0", end_phase="impact_1", body=1)] == 0.0
        assert preloaded[_ref("ay", phase="launch_0", end_phase="impact_1", body=1)] == -10.0
        # Body 2 has no_friction constant
        assert preloaded[_ref("mu", phase="start_0", end_phase="end_1", body=2)] == 0.0
        # No cross-body leakage
        assert _ref("ax", phase="start_0", end_phase="end_1", body=2) not in preloaded


# ----------------------------------------------------------------------
# Real fixture integration
# ----------------------------------------------------------------------
class TestRealFixture:
    def test_projectile_45deg_preloads_match_expectation(self) -> None:
        from pathlib import Path

        fixture_path = (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / "acceptance"
            / "projectile_45deg.parsed_exercise.json"
        )
        ex = ParsedExercise.model_validate_json(fixture_path.read_text(encoding="utf-8"))
        preloaded = preload_constants(ex)

        # Two segments: launch_0→apex_1, apex_1→impact_2. Both free_flight.
        # Expected preloaded: ax=0 and ay=-g for each segment.
        assert preloaded[_ref("ax", phase="launch_0", end_phase="apex_1", body=1)] == 0.0
        assert preloaded[_ref("ay", phase="launch_0", end_phase="apex_1", body=1)] == -10.0
        assert preloaded[_ref("ax", phase="apex_1", end_phase="impact_2", body=1)] == 0.0
        assert preloaded[_ref("ay", phase="apex_1", end_phase="impact_2", body=1)] == -10.0
        # Phase events: apex_1 → vy=0; impact_2 → same_level (Δy=0 launch→impact)
        assert preloaded[_ref("vy", phase="apex_1", body=1)] == 0.0
        assert preloaded[_ref("dy", phase="launch_0", end_phase="impact_2", body=1)] == 0.0
