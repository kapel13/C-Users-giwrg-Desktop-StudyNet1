"""Tests for `physics/domain/quantities.py` — QuantityRef helper functions.

Per pr-details PR-06 §2–3 + ARCHITECTURE.md §"New quantities in quantities.py".

Each helper returns a `QuantityRef` of the documented scope and name.
Tests pin both the scope kind and the render string so future renames
are caught immediately.
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import QuantityRef
from prototype_v3.subject_modules.physics.domain.quantities import (
    body_constant,
    flat_fx_friction,
    force_angle,
    force_magnitude,
    force_x,
    force_y,
    global_quantity,
    gravitational_pe,
    gravity,
    incline_an_perp,
    incline_angle,
    incline_as,
    incline_ds,
    incline_fn,
    incline_fnn,
    incline_fns,
    incline_fs,
    incline_fs_friction,
    incline_gn,
    incline_gs,
    incline_vs,
    kinetic_energy,
    mechanical_energy,
    net_force_x,
    net_force_y,
    normal_force,
    segment,
    state,
    work_applied,
    work_external,
    work_friction,
    work_gravity,
    work_net,
)


# ----------------------------------------------------------------------
# Core builders — gravity / body_constant / state / segment / global
# ----------------------------------------------------------------------
class TestCoreBuilders:
    def test_gravity_returns_global_g(self) -> None:
        ref = gravity()
        assert ref == QuantityRef(name="g")
        assert ref.is_global
        assert ref.render() == "g"

    def test_global_quantity_with_arbitrary_name(self) -> None:
        ref = global_quantity("c")
        assert ref == QuantityRef(name="c")
        assert ref.is_global

    def test_body_constant(self) -> None:
        ref = body_constant("m", body=1)
        assert ref == QuantityRef(name="m", body=1)
        assert ref.is_body_constant
        assert ref.render() == "m|b1"

    def test_state_helper(self) -> None:
        ref = state("vx", phase="p0", body=1)
        assert ref == QuantityRef(name="vx", phase="p0", body=1)
        assert ref.is_state
        assert ref.render() == "vx|p0|b1"

    def test_segment_helper(self) -> None:
        ref = segment("dx", start_phase="p0", end_phase="p1", body=1)
        assert ref == QuantityRef(name="dx", phase="p0", end_phase="p1", body=1)
        assert ref.is_segment
        assert ref.render() == "dx|p0|p1|b1"


# ----------------------------------------------------------------------
# Energy state quantities — Ek, Ug, Em
# ----------------------------------------------------------------------
class TestEnergyStateHelpers:
    def test_kinetic_energy(self) -> None:
        ref = kinetic_energy(phase="p1", body=1)
        assert ref.name == "Ek"
        assert ref.is_state
        assert ref.render() == "Ek|p1|b1"

    def test_gravitational_pe(self) -> None:
        ref = gravitational_pe(phase="p1", body=2)
        assert ref.name == "Ug"
        assert ref.is_state
        assert ref.render() == "Ug|p1|b2"

    def test_mechanical_energy(self) -> None:
        ref = mechanical_energy(phase="apex_1", body=1)
        assert ref.name == "Em"
        assert ref.is_state
        assert ref.render() == "Em|apex_1|b1"


# ----------------------------------------------------------------------
# Work segment quantities — W_gravity / W_friction / W_F<i> / W_applied / W_net
# ----------------------------------------------------------------------
class TestWorkSegmentHelpers:
    def test_work_gravity(self) -> None:
        ref = work_gravity(start="p0", end="p1", body=1)
        assert ref.name == "W_gravity"
        assert ref.is_segment
        assert ref.render() == "W_gravity|p0|p1|b1"

    def test_work_friction(self) -> None:
        ref = work_friction(start="p0", end="p1", body=1)
        assert ref.name == "W_friction"
        assert ref.render() == "W_friction|p0|p1|b1"

    def test_work_external_indexed(self) -> None:
        ref = work_external(i=1, start="p0", end="p1", body=1)
        assert ref.name == "W_F1"
        assert ref.render() == "W_F1|p0|p1|b1"

    def test_work_external_indexed_high_number(self) -> None:
        ref = work_external(i=42, start="p0", end="p1", body=2)
        assert ref.name == "W_F42"
        assert ref.render() == "W_F42|p0|p1|b2"

    def test_work_applied(self) -> None:
        ref = work_applied(start="p0", end="p1", body=1)
        assert ref.name == "W_applied"
        assert ref.is_segment

    def test_work_net(self) -> None:
        ref = work_net(start="p0", end="p1", body=1)
        assert ref.name == "W_net"
        assert ref.is_segment


# ----------------------------------------------------------------------
# Slope-frame quantities — phi / vs / as / ds / gn / gs / fns / fnn / fs_friction / an_perp
# ----------------------------------------------------------------------
class TestSlopeHelpers:
    def test_incline_angle(self) -> None:
        ref = incline_angle(start="p0", end="p1", body=1)
        assert ref.name == "phi"
        assert ref.is_segment

    def test_incline_vs_state(self) -> None:
        ref = incline_vs(phase="p0", body=1)
        assert ref.name == "vs"
        assert ref.is_state

    def test_incline_as_segment(self) -> None:
        ref = incline_as(start="p0", end="p1", body=1)
        assert ref.name == "as"
        assert ref.is_segment

    def test_incline_ds_segment(self) -> None:
        ref = incline_ds(start="p0", end="p1", body=1)
        assert ref.name == "ds"
        assert ref.is_segment

    def test_incline_gs(self) -> None:
        ref = incline_gs(start="p0", end="p1", body=1)
        assert ref.name == "gs"
        assert ref.is_segment

    def test_incline_gn(self) -> None:
        ref = incline_gn(start="p0", end="p1", body=1)
        assert ref.name == "gn"
        assert ref.is_segment

    def test_incline_fns(self) -> None:
        ref = incline_fns(start="p0", end="p1", body=1)
        assert ref.name == "fns"
        assert ref.is_segment

    def test_incline_fnn(self) -> None:
        ref = incline_fnn(start="p0", end="p1", body=1)
        assert ref.name == "fnn"
        assert ref.is_segment

    def test_incline_fs_friction_signed(self) -> None:
        ref = incline_fs_friction(start="p0", end="p1", body=1)
        assert ref.name == "fs_friction"
        assert ref.is_segment

    def test_incline_an_perp(self) -> None:
        ref = incline_an_perp(start="p0", end="p1", body=1)
        assert ref.name == "an_perp"
        assert ref.is_segment


# ----------------------------------------------------------------------
# Indexed slope-frame force components — fs<i> / fn<i>
# ----------------------------------------------------------------------
class TestSlopeIndexedHelpers:
    @pytest.mark.parametrize("i", [1, 2, 12])
    def test_incline_fs_indexed(self, i: int) -> None:
        ref = incline_fs(i=i, start="p0", end="p1", body=1)
        assert ref.name == f"fs{i}"
        assert ref.is_segment
        assert ref.render() == f"fs{i}|p0|p1|b1"

    @pytest.mark.parametrize("i", [1, 2, 12])
    def test_incline_fn_indexed(self, i: int) -> None:
        ref = incline_fn(i=i, start="p0", end="p1", body=1)
        assert ref.name == f"fn{i}"
        assert ref.is_segment


# ----------------------------------------------------------------------
# Flat-frame extensions
# ----------------------------------------------------------------------
class TestFlatFrameHelpers:
    def test_flat_fx_friction_signed(self) -> None:
        ref = flat_fx_friction(start="p0", end="p1", body=1)
        assert ref.name == "fx_friction"
        assert ref.is_segment
        assert ref.render() == "fx_friction|p0|p1|b1"


# ----------------------------------------------------------------------
# Indexed external-force components (PR-08 additions)
# ----------------------------------------------------------------------
class TestIndexedForceHelpers:
    @pytest.mark.parametrize("i", [1, 2, 7])
    def test_force_magnitude(self, i: int) -> None:
        ref = force_magnitude(i=i, start="p0", end="p1", body=1)
        assert ref.name == f"F{i}"
        assert ref.is_segment
        assert ref.render() == f"F{i}|p0|p1|b1"

    @pytest.mark.parametrize("i", [1, 2, 7])
    def test_force_angle(self, i: int) -> None:
        ref = force_angle(i=i, start="p0", end="p1", body=1)
        assert ref.name == f"th_F{i}"
        assert ref.is_segment
        assert ref.render() == f"th_F{i}|p0|p1|b1"

    @pytest.mark.parametrize("i", [1, 2, 7])
    def test_force_x_indexed(self, i: int) -> None:
        ref = force_x(i=i, start="p0", end="p1", body=1)
        assert ref.name == f"fx{i}"
        assert ref.is_segment
        assert ref.render() == f"fx{i}|p0|p1|b1"

    @pytest.mark.parametrize("i", [1, 2, 7])
    def test_force_y_indexed(self, i: int) -> None:
        ref = force_y(i=i, start="p0", end="p1", body=1)
        assert ref.name == f"fy{i}"
        assert ref.is_segment
        assert ref.render() == f"fy{i}|p0|p1|b1"

    def test_force_helpers_distinct_per_body(self) -> None:
        """Different `body` arg ⇒ different QuantityRef."""
        a = force_x(i=1, start="p0", end="p1", body=1)
        b = force_x(i=1, start="p0", end="p1", body=2)
        assert a != b


# ----------------------------------------------------------------------
# Net / normal force helpers (PR-08 additions)
# ----------------------------------------------------------------------
class TestNetAndNormalForceHelpers:
    def test_net_force_x(self) -> None:
        ref = net_force_x(start="p0", end="p1", body=1)
        assert ref.name == "fnx"
        assert ref.is_segment
        assert ref.render() == "fnx|p0|p1|b1"

    def test_net_force_y(self) -> None:
        ref = net_force_y(start="p0", end="p1", body=1)
        assert ref.name == "fny"
        assert ref.is_segment
        assert ref.render() == "fny|p0|p1|b1"

    def test_normal_force(self) -> None:
        ref = normal_force(start="p0", end="p1", body=1)
        assert ref.name == "n"
        assert ref.is_segment
        assert ref.render() == "n|p0|p1|b1"

    def test_with_semantic_phase_names(self) -> None:
        """Semantic phase names (per v3 canonicalizer) work identically."""
        ref = net_force_x(start="contact_0", end="release_1", body=2)
        assert ref.render() == "fnx|contact_0|release_1|b2"


# ----------------------------------------------------------------------
# Sanity: helpers are deterministic + hashable (frozen dataclass)
# ----------------------------------------------------------------------
class TestPolicies:
    """`policies.py` ships a single constant — pin its content."""

    def test_additive_segment_names_kinematic_axes(self) -> None:
        from prototype_v3.subject_modules.physics.domain.policies import (
            ADDITIVE_SEGMENT_NAMES,
        )

        # v2/v3 kinematic axes — must always be present.
        for name in ("dt", "dx", "dy", "ds"):
            assert name in ADDITIVE_SEGMENT_NAMES

    def test_additive_segment_names_path_integral_work_axes(self) -> None:
        """PR-α (2026-05-10) added 4 path-integral work quantities."""
        from prototype_v3.subject_modules.physics.domain.policies import (
            ADDITIVE_SEGMENT_NAMES,
        )

        for name in ("W_friction", "W_gravity", "W_net", "W_applied"):
            assert name in ADDITIVE_SEGMENT_NAMES

    def test_additive_segment_names_is_tuple(self) -> None:
        from prototype_v3.subject_modules.physics.domain.policies import (
            ADDITIVE_SEGMENT_NAMES,
        )

        # Must be tuple (immutable) — not a list (mutable, mutation would
        # leak across consumers).
        assert isinstance(ADDITIVE_SEGMENT_NAMES, tuple)


class TestHelperContract:
    def test_helpers_produce_equal_refs_for_same_args(self) -> None:
        a = state("vx", phase="p0", body=1)
        b = state("vx", phase="p0", body=1)
        assert a == b
        assert hash(a) == hash(b)

    def test_helpers_produce_distinct_refs_for_different_args(self) -> None:
        a = state("vx", phase="p0", body=1)
        b = state("vx", phase="p0", body=2)  # different body
        assert a != b
