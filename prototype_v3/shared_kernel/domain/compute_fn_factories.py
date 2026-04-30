"""Closure factories for variable-arity `RuleVariant.compute_fn` callbacks.

Subject-agnostic. Centralized here (PR-09b) to remove triple duplication
across `dynamics_laws`, `structural_laws`, and `inclined_plane_laws`.

Why factories instead of lambdas:
    Variable-arity sums require closing over a name list, which Python's
    late-binding lambda gotcha breaks when generated inside a loop. Real
    `def` factories with default-argument capture avoid the bug and keep
    the kwargs-keyword convention required by `RuleVariant.compute_fn`.

Two pairs:
    Unsigned (all coefficients +1):
        make_unsigned_sum_fn(names)               — produces = Σ kwargs[name]
        make_unsigned_solve_fn(lhs_name, others)  — target = lhs - Σ others

    Signed (each term has its own ±1 coefficient):
        make_signed_sum_fn(signed_names)
            — produces = Σ sign·kwargs[name]
        make_signed_solve_fn(lhs_name, target_sign, others_signed)
            — target = (lhs − Σ s·other) / target_sign

These callbacks are passed to `RuleVariant.compute_fn`. The kwargs keys
must match the rule's `input_names` tuple. See `RuleVariant` docstring
for the kwargs convention.
"""

from __future__ import annotations

from prototype_v3.shared_kernel.domain.rule_variant import ComputeFn


def make_unsigned_sum_fn(names: tuple[str, ...]) -> ComputeFn:
    """`compute_fn` for `produces = Σ kwargs[name]` (all +1 coefficients)."""

    def fn(**kwargs: float) -> float:
        return sum(kwargs[n] for n in names)

    return fn


def make_unsigned_solve_fn(lhs_name: str, other_names: tuple[str, ...]) -> ComputeFn:
    """Inverse of an all-+1-coefficient sum: `target = lhs - Σ others`."""

    def fn(**kwargs: float) -> float:
        return kwargs[lhs_name] - sum(kwargs[n] for n in other_names)

    return fn


def make_signed_sum_fn(
    signed_names: tuple[tuple[str, int], ...],
) -> ComputeFn:
    """`compute_fn` for `produces = Σ sign · kwargs[name]`.

    `signed_names` is a tuple of `(kwarg_name, sign_coefficient)` pairs.
    Coefficients are ±1 in this codebase; the helper does not enforce it
    but the inverse pair `make_signed_solve_fn` assumes integer-exact
    division by `target_sign`.
    """

    def fn(**kwargs: float) -> float:
        return sum(sign * kwargs[n] for n, sign in signed_names)

    return fn


def make_signed_solve_fn(
    lhs_name: str,
    target_sign: int,
    others_signed: tuple[tuple[str, int], ...],
) -> ComputeFn:
    """Inverse of a signed sum equation `lhs = target_sign·target + Σ s·other`.

    Solves for `target = (lhs - Σ s·other) / target_sign`. Coefficients are
    ±1 in this codebase, so the division is integer-exact.
    """

    def fn(**kwargs: float) -> float:
        return (kwargs[lhs_name] - sum(s * kwargs[n] for n, s in others_signed)) / target_sign

    return fn


__all__ = [
    "make_signed_solve_fn",
    "make_signed_sum_fn",
    "make_unsigned_solve_fn",
    "make_unsigned_sum_fn",
]
