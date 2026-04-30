"""Direct unit tests for `shared_kernel/domain/compute_fn_factories.py`.

These factories are exercised indirectly by every rule generator test in
`tests/physics/test_dynamics_laws.py`, `test_structural_laws.py`, and
`test_inclined_plane_laws.py`. The tests below pin the **direct** API
contract so that a future caller (e.g. `energy_laws.py` PR-10) can rely
on it without going through a rule generator.
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain.compute_fn_factories import (
    make_signed_solve_fn,
    make_signed_sum_fn,
    make_unsigned_solve_fn,
    make_unsigned_sum_fn,
)


# ======================================================================
# make_unsigned_sum_fn — Σ kwargs[name]
# ======================================================================
class TestMakeUnsignedSumFn:
    def test_two_terms(self) -> None:
        fn = make_unsigned_sum_fn(("a", "b"))
        assert fn(a=2.0, b=3.0) == 5.0

    def test_three_terms(self) -> None:
        fn = make_unsigned_sum_fn(("x", "y", "z"))
        assert fn(x=1.0, y=2.0, z=4.0) == 7.0

    def test_single_term(self) -> None:
        fn = make_unsigned_sum_fn(("only",))
        assert fn(only=42.0) == 42.0

    def test_empty_term_list_returns_zero(self) -> None:
        fn = make_unsigned_sum_fn(())
        assert fn() == 0

    def test_distinct_factories_are_independent(self) -> None:
        """Late-binding gotcha protection: each factory captures its own names."""
        f1 = make_unsigned_sum_fn(("a", "b"))
        f2 = make_unsigned_sum_fn(("c", "d"))
        assert f1(a=1.0, b=2.0) == 3.0
        assert f2(c=10.0, d=20.0) == 30.0


# ======================================================================
# make_unsigned_solve_fn — target = lhs - Σ others
# ======================================================================
class TestMakeUnsignedSolveFn:
    def test_two_other_terms(self) -> None:
        fn = make_unsigned_solve_fn("lhs", ("a", "b"))
        # target = 10 - (3 + 4) = 3
        assert fn(lhs=10.0, a=3.0, b=4.0) == 3.0

    def test_zero_others_target_equals_lhs(self) -> None:
        fn = make_unsigned_solve_fn("lhs", ())
        assert fn(lhs=7.0) == 7.0

    def test_distinct_lhs_names(self) -> None:
        f1 = make_unsigned_solve_fn("fnx", ("fx1",))
        f2 = make_unsigned_solve_fn("fns", ("fs1",))
        # f1: target = fnx - fx1
        assert f1(fnx=10.0, fx1=4.0) == 6.0
        # f2 uses different lhs name
        assert f2(fns=10.0, fs1=4.0) == 6.0


# ======================================================================
# make_signed_sum_fn — Σ sign·kwargs[name]
# ======================================================================
class TestMakeSignedSumFn:
    def test_mixed_signs(self) -> None:
        # fny = +n - w + fy1
        fn = make_signed_sum_fn((("n", +1), ("w", -1), ("fy1", +1)))
        assert fn(n=100.0, w=80.0, fy1=5.0) == pytest.approx(25.0)

    def test_all_negative(self) -> None:
        fn = make_signed_sum_fn((("a", -1), ("b", -1)))
        assert fn(a=2.0, b=3.0) == -5.0

    def test_empty_returns_zero(self) -> None:
        fn = make_signed_sum_fn(())
        assert fn() == 0

    def test_signed_pairs_independent(self) -> None:
        """Each factory closes over its own signed_names tuple."""
        f1 = make_signed_sum_fn((("a", +1), ("b", -1)))
        f2 = make_signed_sum_fn((("a", -1), ("b", +1)))
        assert f1(a=10.0, b=4.0) == 6.0
        assert f2(a=10.0, b=4.0) == -6.0


# ======================================================================
# make_signed_solve_fn — target = (lhs - Σ s·other) / target_sign
# ======================================================================
class TestMakeSignedSolveFn:
    def test_solve_n_in_flat_fy_sum(self) -> None:
        """fny = n - w + fy1 ⇒ n = fny + w - fy1 (target sign +1)."""
        fn = make_signed_solve_fn(
            lhs_name="fny",
            target_sign=+1,
            others_signed=(("w", -1), ("fy1", +1)),
        )
        # n = (fny - (-w + fy1)) / +1 = fny + w - fy1
        assert fn(fny=0.0, w=80.0, fy1=5.0) == pytest.approx(75.0)

    def test_solve_w_in_flat_fy_sum(self) -> None:
        """fny = n - w + fy1 ⇒ w = (fny - n - fy1) / (-1)."""
        fn = make_signed_solve_fn(
            lhs_name="fny",
            target_sign=-1,
            others_signed=(("n", +1), ("fy1", +1)),
        )
        # w = (0 - (100 + 5)) / -1 = 105
        assert fn(fny=0.0, n=100.0, fy1=5.0) == pytest.approx(105.0)

    def test_zero_others(self) -> None:
        """target = lhs / target_sign when no other terms."""
        fn = make_signed_solve_fn(lhs_name="lhs", target_sign=-1, others_signed=())
        assert fn(lhs=10.0) == -10.0

    def test_target_sign_plus_one_is_simple(self) -> None:
        fn = make_signed_solve_fn(lhs_name="lhs", target_sign=+1, others_signed=(("a", +1),))
        # target = (lhs - a) / +1
        assert fn(lhs=10.0, a=3.0) == 7.0
