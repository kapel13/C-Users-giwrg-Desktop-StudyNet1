"""Tests for QuantityRef render/from_render round-trip and invariants.

PR-01 acceptance criteria:
  - from_render(render(ref)) == ref for all four scope kinds
  - Round-trips for indexed force names: th_F1, fx2, W_F3
  - Phase names with underscores: launch_0, contact_start_1 round-trip cleanly
  - Malformed strings raise InvariantViolation (NOT ValueError)
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import InvariantViolation, QuantityRef


# ----------------------------------------------------------------------
# Construction invariants
# ----------------------------------------------------------------------
class TestConstructionInvariants:
    def test_empty_name_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="name must not be empty"):
            QuantityRef(name="")

    def test_end_phase_without_phase_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="phase and end_phase"):
            QuantityRef(name="dx", end_phase="impact_1", body=1)

    def test_phase_without_body_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="need a body index"):
            QuantityRef(name="vx", phase="launch_0")

    def test_zero_body_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="body index must be positive"):
            QuantityRef(name="m", body=0)

    def test_negative_body_raises(self) -> None:
        with pytest.raises(InvariantViolation, match="body index must be positive"):
            QuantityRef(name="m", body=-1)

    # Per finding 3.3 of post-implementation review 2026-05-04 (PR-A4):
    # the `|` separator is reserved for render/from_render round-trip, so
    # construction must reject it inside name / phase / end_phase tokens.
    def test_pipe_in_name_raises(self) -> None:
        with pytest.raises(InvariantViolation, match=r"'\|' separator"):
            QuantityRef(name="a|b")

    def test_pipe_in_phase_raises(self) -> None:
        with pytest.raises(InvariantViolation, match=r"'\|' separator"):
            QuantityRef(name="vx", phase="launch|0", body=1)

    def test_pipe_in_end_phase_raises(self) -> None:
        with pytest.raises(InvariantViolation, match=r"'\|' separator"):
            QuantityRef(
                name="dx", phase="launch_0", end_phase="impact|1", body=1
            )

    def test_pipe_check_does_not_break_normal_names(self) -> None:
        # Sanity counterpart: typical names with underscores / digits still work.
        QuantityRef(name="dx", phase="launch_0", end_phase="impact_1", body=1)
        QuantityRef(name="th_F1", body=1)
        QuantityRef(name="W_gravity", phase="p0", end_phase="p1", body=1)


# ----------------------------------------------------------------------
# Scope predicates
# ----------------------------------------------------------------------
class TestScopePredicates:
    def test_global(self) -> None:
        ref = QuantityRef(name="g")
        assert ref.is_global
        assert not ref.is_body_constant
        assert not ref.is_state
        assert not ref.is_segment

    def test_body_constant(self) -> None:
        ref = QuantityRef(name="m", body=1)
        assert not ref.is_global
        assert ref.is_body_constant
        assert not ref.is_state
        assert not ref.is_segment

    def test_state(self) -> None:
        ref = QuantityRef(name="vx", phase="launch_0", body=1)
        assert not ref.is_global
        assert not ref.is_body_constant
        assert ref.is_state
        assert not ref.is_segment

    def test_segment(self) -> None:
        ref = QuantityRef(name="dx", phase="launch_0", end_phase="impact_2", body=1)
        assert not ref.is_global
        assert not ref.is_body_constant
        assert not ref.is_state
        assert ref.is_segment


# ----------------------------------------------------------------------
# render() format — exact strings per IBD-1
# ----------------------------------------------------------------------
class TestRenderFormat:
    def test_global_renders_bare_name(self) -> None:
        assert QuantityRef(name="g").render() == "g"

    def test_body_constant_renders_with_b_prefix(self) -> None:
        assert QuantityRef(name="m", body=1).render() == "m|b1"

    def test_state_renders_three_parts(self) -> None:
        ref = QuantityRef(name="vx", phase="launch_0", body=1)
        assert ref.render() == "vx|launch_0|b1"

    def test_segment_renders_four_parts(self) -> None:
        ref = QuantityRef(name="dx", phase="launch_0", end_phase="impact_2", body=1)
        assert ref.render() == "dx|launch_0|impact_2|b1"


# ----------------------------------------------------------------------
# from_render(render(ref)) == ref — round-trip for all 4 scope kinds
# ----------------------------------------------------------------------
class TestRoundTripAllScopes:
    @pytest.mark.parametrize(
        "ref",
        [
            QuantityRef(name="g"),
            QuantityRef(name="mu"),
            QuantityRef(name="m", body=1),
            QuantityRef(name="m", body=42),
            QuantityRef(name="vx", phase="launch_0", body=1),
            QuantityRef(name="vy", phase="apex_1", body=2),
            QuantityRef(name="dx", phase="launch_0", end_phase="impact_2", body=1),
            QuantityRef(name="dt", phase="p0", end_phase="p1", body=3),
        ],
        ids=[
            "global_g",
            "global_mu",
            "body_const_b1",
            "body_const_b42",
            "state_b1",
            "state_b2",
            "segment_b1",
            "segment_b3",
        ],
    )
    def test_round_trip(self, ref: QuantityRef) -> None:
        assert QuantityRef.from_render(ref.render()) == ref


# ----------------------------------------------------------------------
# Indexed force names — th_F1, fx2, W_F3
# ----------------------------------------------------------------------
class TestIndexedForceNames:
    @pytest.mark.parametrize(
        "name",
        ["th_F1", "th_F10", "fx1", "fx2", "fy3", "W_F1", "W_F100", "F1", "F12"],
    )
    def test_indexed_force_round_trips_state(self, name: str) -> None:
        ref = QuantityRef(name=name, phase="launch_0", body=1)
        assert QuantityRef.from_render(ref.render()) == ref

    @pytest.mark.parametrize(
        "name",
        ["th_F1", "fx2", "W_F3"],
    )
    def test_indexed_force_round_trips_segment(self, name: str) -> None:
        ref = QuantityRef(name=name, phase="p0", end_phase="p1", body=2)
        assert QuantityRef.from_render(ref.render()) == ref


# ----------------------------------------------------------------------
# Phase names containing underscores
# ----------------------------------------------------------------------
class TestUnderscorePhaseNames:
    @pytest.mark.parametrize(
        "phase",
        ["launch_0", "apex_1", "impact_2", "contact_start_1", "ground_impact_5"],
    )
    def test_state_with_underscore_phase(self, phase: str) -> None:
        ref = QuantityRef(name="vx", phase=phase, body=1)
        assert QuantityRef.from_render(ref.render()) == ref

    def test_segment_with_two_underscore_phases(self) -> None:
        ref = QuantityRef(
            name="fx1",
            phase="contact_start_1",
            end_phase="ground_impact_5",
            body=2,
        )
        assert QuantityRef.from_render(ref.render()) == ref


# ----------------------------------------------------------------------
# Malformed input must raise InvariantViolation, not ValueError
# (this is the IBD-1 / RQ-1 invariant — int(...) must NEVER leak)
# ----------------------------------------------------------------------
class TestMalformedInputs:
    @pytest.mark.parametrize(
        "bad",
        [
            "",  # empty string
            "m|badphase",  # 2 parts, body field starts with 'b' but non-digit
            "m|x1",  # 2 parts, body field missing 'b' prefix entirely
            "x|p1|b0",  # body=0 (must be positive)
            "x|p1|bnotanumber",  # 'b' prefix but non-digit body
            "a|b|c|d|e|f",  # too many parts
            "vx||b1",  # empty phase
            "||",  # all empty
        ],
    )
    def test_malformed_raises_invariant_violation(self, bad: str) -> None:
        with pytest.raises(InvariantViolation):
            QuantityRef.from_render(bad)
