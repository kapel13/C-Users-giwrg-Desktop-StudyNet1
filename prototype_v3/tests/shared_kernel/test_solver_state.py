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

        s_ab = SolverState().with_quantity(a, 9.81).with_quantity(b, 2.0).with_quantity(c, 5.0)
        s_ba = SolverState().with_quantity(c, 5.0).with_quantity(b, 2.0).with_quantity(a, 9.81)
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


# ----------------------------------------------------------------------
# implied_keys (PR-13e)
# ----------------------------------------------------------------------
class TestImpliedKeys:
    def test_default_implied_keys_is_empty(self) -> None:
        # Backward compatibility: pre-PR-13e callers that don't pass
        # implied_keys must still get a valid SolverState with empty implied set.
        s = SolverState()
        assert s.implied_keys == frozenset()

    def test_explicit_state_has_no_implied_keys(self) -> None:
        # SolverState built only from exercise.known should have no implied keys.
        ref = QuantityRef(name="g")
        s = SolverState(quantities={ref: 9.81})
        assert s.implied_keys == frozenset()

    def test_implied_keys_carries_through_constructor(self) -> None:
        # When the preloader passes implied_keys, they must round-trip into
        # the dataclass without modification.
        a = QuantityRef(name="ax", phase="launch_0", body=1)
        b = QuantityRef(name="ay", phase="launch_0", body=1)
        m = QuantityRef(name="m", body=1)
        s = SolverState(
            quantities={a: 0.0, b: -10.0, m: 2.0},
            implied_keys=frozenset({a, b}),
        )
        assert s.implied_keys == frozenset({a, b})
        # m is explicit (not in implied_keys)
        assert m not in s.implied_keys

    def test_with_quantity_does_not_add_to_implied_keys(self) -> None:
        # Critical invariant: BFS-produced quantities are derivations, NOT
        # implied givens. with_quantity must preserve implied_keys exactly.
        ax = QuantityRef(name="ax", phase="launch_0", body=1)
        s1 = SolverState(
            quantities={ax: 0.0},
            implied_keys=frozenset({ax}),
        )
        # BFS fires a rule producing vx
        vx = QuantityRef(name="vx", phase="launch_0", body=1)
        s2 = s1.with_quantity(vx, 14.14)
        # vx must NOT be in implied_keys (it's a derivation)
        assert vx not in s2.implied_keys
        # ax stays implied
        assert ax in s2.implied_keys
        assert s2.implied_keys == frozenset({ax})

    def test_with_quantity_preserves_implied_keys_when_overwriting(self) -> None:
        # Edge case: with_quantity called for a key already in implied_keys.
        # Per the BFS contract, state.has(rule.produces) skips firing — so
        # this case shouldn't happen in practice. But if it does, the new
        # value wins and the key stays implied (it was implied originally).
        ax = QuantityRef(name="ax", body=1)
        s1 = SolverState(quantities={ax: 0.0}, implied_keys=frozenset({ax}))
        s2 = s1.with_quantity(ax, 0.0)  # idempotent
        assert ax in s2.implied_keys
        assert s2.get(ax) == 0.0

    def test_implied_keys_subset_of_quantities(self) -> None:
        # Documented invariant: implied_keys ⊆ quantities.keys(). The
        # SolverState dataclass doesn't validate this (it's caller's
        # responsibility), but the preloader and the BFS engine must
        # respect it. This test checks the contract on a well-formed state.
        ax = QuantityRef(name="ax", body=1)
        m = QuantityRef(name="m", body=1)
        s = SolverState(
            quantities={ax: 0.0, m: 2.0},
            implied_keys=frozenset({ax}),
        )
        assert s.implied_keys.issubset(s.quantities.keys())

    def test_merge_preserves_implied_keys_for_non_overlapping_extras(self) -> None:
        # Common case: per-goal extras add NEW quantities (e.g. mu=0.5 for a
        # parameter-variant goal). implied_keys carries through unchanged.
        ax = QuantityRef(name="ax", phase="p0", end_phase="p1", body=1)
        base = SolverState(
            quantities={ax: 0.0, QuantityRef(name="m", body=1): 2.0},
            implied_keys=frozenset({ax}),
        )
        merged = base.merge({"mu|b1": 0.5})
        assert merged.implied_keys == frozenset({ax})
        assert merged.get(QuantityRef.from_render("mu|b1")) == 0.5

    def test_merge_strips_overridden_keys_from_implied_keys(self) -> None:
        # Per-goal extras OVERRIDE an implied-key value. The new value is
        # treated as an EXPLICIT given (it came from the goal spec, which
        # the LLM extracts from the exercise statement) — NOT as an
        # implied/auxiliary fact. So merging MUST subtract overridden keys
        # from implied_keys.
        #
        # Without this subtraction, the matcher would treat student
        # omission of an explicitly-overridden quantity as an
        # auxiliary-implied (silently OK) rather than a real error.
        #
        # Closes finding 1.6 of post-implementation review 2026-05-04.
        # Previously documented as «audit S2 — current wrong behavior»
        # (see PR-13e.1 audit context); upgraded to pin the corrected
        # behavior in PR-A3.
        ay = QuantityRef(name="ay", phase="p0", end_phase="p1", body=1)
        base = SolverState(
            quantities={ay: -10.0},
            implied_keys=frozenset({ay}),
        )
        merged = base.merge({"ay|p0|p1|b1": -9.81})
        # Value updated.
        assert merged.get(ay) == -9.81
        # And — the fix — ay is REMOVED from implied_keys (now explicit).
        assert ay not in merged.implied_keys
        assert merged.implied_keys == frozenset()

    def test_merge_strips_only_overridden_keys_not_other_implied(self) -> None:
        # Mixed case: state has two implied keys; extras override only one.
        # The non-overridden implied key must stay in implied_keys.
        ax = QuantityRef(name="ax", phase="p0", end_phase="p1", body=1)
        mu = QuantityRef(name="mu", body=1)
        base = SolverState(
            quantities={ax: 0.0, mu: 0.3},
            implied_keys=frozenset({ax, mu}),
        )
        # Override only mu via per-goal extras.
        merged = base.merge({"mu|b1": 0.5})
        # mu is overridden → removed from implied_keys.
        assert mu not in merged.implied_keys
        assert merged.get(mu) == 0.5
        # ax was not overridden → still implied.
        assert ax in merged.implied_keys
        assert merged.implied_keys == frozenset({ax})

    def test_merge_with_empty_implied_keys_works_normally(self) -> None:
        # Sanity counterpart: no implied keys at all → merge behaves as a
        # plain key→value override. The corrected merge() must not regress
        # this common case.
        m = QuantityRef(name="m", body=1)
        base = SolverState(quantities={m: 2.0})
        merged = base.merge({"mu|b1": 0.5})
        assert merged.implied_keys == frozenset()
        assert merged.get(m) == 2.0
        assert merged.get(QuantityRef.from_render("mu|b1")) == 0.5

    def test_merge_extras_with_no_overlap_does_not_touch_implied_keys(self) -> None:
        # Defensive: extras introduce a completely new key. implied_keys is
        # unchanged (subtracting the new key from implied_keys is a no-op).
        # This test complements the existing
        # `test_merge_preserves_implied_keys_for_non_overlapping_extras`
        # by exercising the corrected merge() behaviour explicitly.
        ax = QuantityRef(name="ax", phase="p0", end_phase="p1", body=1)
        base = SolverState(
            quantities={ax: 0.0},
            implied_keys=frozenset({ax}),
        )
        merged = base.merge({"new_key|b1": 1.5})
        # implied_keys unchanged: ax still implied, new_key never was.
        assert merged.implied_keys == frozenset({ax})
