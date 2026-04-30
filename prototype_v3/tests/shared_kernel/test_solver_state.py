"""Tests for SolverState merge collision overrides and signature stability.

PR-01 acceptance criteria:
  - merge collision overrides (extras win on key collision)
  - signature stability across permutations (same content → same signature)
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain import QuantityRef, SolverState


# ----------------------------------------------------------------------
# Membership
# ----------------------------------------------------------------------
class TestMembership:
    def test_empty_state_has_nothing(self) -> None:
        s = SolverState()
        ref = QuantityRef(name="g")
        assert not s.has(ref)
        assert not s.has_all((ref,))

    def test_with_quantity_adds_one(self) -> None:
        ref = QuantityRef(name="g")
        s = SolverState().with_quantity(ref, 9.81)
        assert s.has(ref)
        assert s.get(ref) == 9.81

    def test_has_all_partial_match(self) -> None:
        a = QuantityRef(name="g")
        b = QuantityRef(name="m", body=1)
        s = SolverState().with_quantity(a, 9.81)
        assert s.has_all((a,))
        assert not s.has_all((a, b))

    def test_with_quantity_is_immutable(self) -> None:
        ref = QuantityRef(name="g")
        s1 = SolverState()
        s2 = s1.with_quantity(ref, 9.81)
        assert not s1.has(ref)
        assert s2.has(ref)


# ----------------------------------------------------------------------
# merge — collision overrides per RQ-3
# ----------------------------------------------------------------------
class TestMerge:
    def test_merge_adds_new_keys(self) -> None:
        base = SolverState().with_quantity(QuantityRef(name="g"), 9.81)
        merged = base.merge({"m|b1": 2.0})
        assert merged.has(QuantityRef(name="g"))
        assert merged.has(QuantityRef(name="m", body=1))
        assert merged.get(QuantityRef(name="m", body=1)) == 2.0

    def test_merge_collision_extras_win(self) -> None:
        # μ=0.3 in base, extras override to μ=0.5
        mu = QuantityRef(name="mu", body=1)
        base = SolverState().with_quantity(mu, 0.3)
        merged = base.merge({"mu|b1": 0.5})
        assert merged.get(mu) == 0.5

    def test_merge_does_not_mutate_base(self) -> None:
        mu = QuantityRef(name="mu", body=1)
        base = SolverState().with_quantity(mu, 0.3)
        _ = base.merge({"mu|b1": 0.5})
        # base unchanged
        assert base.get(mu) == 0.3

    def test_merge_empty_extras_returns_equivalent_state(self) -> None:
        ref = QuantityRef(name="g")
        base = SolverState().with_quantity(ref, 9.81)
        merged = base.merge({})
        assert merged.signature() == base.signature()


# ----------------------------------------------------------------------
# signature — deterministic across permutations (same content → same string)
# ----------------------------------------------------------------------
class TestSignature:
    def test_empty_state_signature(self) -> None:
        assert SolverState().signature() == ""

    def test_signature_stable_across_insertion_order(self) -> None:
        a = QuantityRef(name="g")
        b = QuantityRef(name="m", body=1)
        c = QuantityRef(name="vx", phase="p0", body=1)

        s_ab = (
            SolverState()
            .with_quantity(a, 9.81)
            .with_quantity(b, 2.0)
            .with_quantity(c, 5.0)
        )
        s_ba = (
            SolverState()
            .with_quantity(c, 5.0)
            .with_quantity(b, 2.0)
            .with_quantity(a, 9.81)
        )
        assert s_ab.signature() == s_ba.signature()

    def test_signature_includes_values(self) -> None:
        # Different values → different signatures
        ref = QuantityRef(name="g")
        s1 = SolverState().with_quantity(ref, 9.81)
        s2 = SolverState().with_quantity(ref, 9.80)
        assert s1.signature() != s2.signature()

    def test_signature_distinguishes_close_floats(self) -> None:
        # Cycle-detection must NOT collapse 0.1+0.2 (=0.30000000000000004) and 0.3
        ref = QuantityRef(name="g")
        s1 = SolverState().with_quantity(ref, 0.1 + 0.2)
        s2 = SolverState().with_quantity(ref, 0.3)
        assert s1.signature() != s2.signature()

    def test_signature_distinguishes_different_keys(self) -> None:
        a = QuantityRef(name="g")
        b = QuantityRef(name="m", body=1)
        s1 = SolverState().with_quantity(a, 1.0)
        s2 = SolverState().with_quantity(b, 1.0)
        assert s1.signature() != s2.signature()
