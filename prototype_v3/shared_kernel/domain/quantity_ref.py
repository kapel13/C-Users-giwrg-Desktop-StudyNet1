"""Scoped quantity references for the v3 solver.

Per ARCHITECTURE.md §"Core Data Structures" → QuantityRef + §IBD-1 + §RQ-1.

Breaking change vs v2: `render()` uses `|` as separator instead of `_`.
Required because semantic phase names contain `_` (e.g. `contact_start_1`,
`launch_0`), making `_`-separated render strings ambiguous to parse.

The `b` prefix on the body field disambiguates it from phase names.
The class includes `from_render()` as the canonical inverse parser —
no parallel `parse_quantity_ref` function exists in the system.
"""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v3.shared_kernel.domain.exceptions import InvariantViolation
from prototype_v3.shared_kernel.domain.value_object import ValueObject


@dataclass(frozen=True)
class QuantityRef(ValueObject):
    """Reference to a global, body-constant, state, or segment quantity.

    Four scope kinds (mutually exclusive):
      global         — `name` only (e.g. `g`).
      body_constant  — `name` + `body` (e.g. `m|b1`).
      state          — `name` + `phase` + `body` (e.g. `vx|launch_0|b1`).
      segment        — `name` + `phase` + `end_phase` + `body`
                       (e.g. `dx|launch_0|impact_2|b1`).

    Invariants enforced in `__post_init__`:
      - `name` must not be empty.
      - `end_phase` requires `phase` (segments span two phases).
      - `phase` requires `body` (a phase belongs to a specific body).
      - `body` (when set) must be positive.
      - Global / body_constant cannot carry an `end_phase`.
    """

    name: str
    phase: str | None = None
    body: int | None = None
    end_phase: str | None = None

    def __post_init__(self) -> None:
        if not self.name:
            raise InvariantViolation("QuantityRef.name must not be empty")
        if self.end_phase is not None and self.phase is None:
            raise InvariantViolation("Segment quantities need both phase and end_phase")
        if self.phase is not None and self.body is None:
            raise InvariantViolation("Scoped quantities need a body index")
        if self.body is not None and self.body <= 0:
            raise InvariantViolation("body index must be positive")
        # Per finding 3.3 of post-implementation review 2026-05-04: the `|`
        # separator is reserved for `render()` / `from_render()` round-trip.
        # If it appeared inside a name/phase/end_phase token it would silently
        # break the round-trip — `from_render` already rejects `|` in inputs
        # via the empty-parts check (line 105-106), but construction was
        # previously unguarded. Tighten construction to fail at the same
        # boundary as parsing.
        for token, label in (
            (self.name, "name"),
            (self.phase, "phase"),
            (self.end_phase, "end_phase"),
        ):
            if token is not None and "|" in token:
                raise InvariantViolation(
                    f"QuantityRef.{label} must not contain the '|' separator "
                    f"(reserved for render/from_render round-trip): {token!r}"
                )

    # ------------------------------------------------------------------
    # Scope predicates
    # ------------------------------------------------------------------
    @property
    def is_global(self) -> bool:
        return self.phase is None and self.end_phase is None and self.body is None

    @property
    def is_body_constant(self) -> bool:
        return self.phase is None and self.end_phase is None and self.body is not None

    @property
    def is_state(self) -> bool:
        return self.phase is not None and self.end_phase is None

    @property
    def is_segment(self) -> bool:
        return self.end_phase is not None

    # ------------------------------------------------------------------
    # Render / parse
    # ------------------------------------------------------------------
    def render(self) -> str:
        """Stable string id used for cycle-detection keys, JSON persistence,
        and the `compute_fn` kwargs fallback (multi-body rules).

        `|` never appears inside any name/phase/body component, so the format
        is unambiguous to parse.
        """
        if self.is_global:
            return self.name
        if self.is_body_constant:
            return f"{self.name}|b{self.body}"
        if self.is_segment:
            return f"{self.name}|{self.phase}|{self.end_phase}|b{self.body}"
        # state
        return f"{self.name}|{self.phase}|b{self.body}"

    @classmethod
    def from_render(cls, s: str) -> QuantityRef:
        """Inverse of `render()`. The single canonical parser in the system.

        Validates that the body segment starts with `b` BEFORE calling `int(...)`
        on it — without that guard, malformed strings like `"m|badphase"` would
        raise `ValueError` from `int(...)` instead of a clean `InvariantViolation`.
        """
        if not s:
            raise InvariantViolation("Cannot parse empty render string")
        parts = s.split("|")
        if any(p == "" for p in parts):
            raise InvariantViolation(f"Cannot parse render string with empty parts: {s!r}")

        # global: single token, no body
        if len(parts) == 1:
            return cls(name=parts[0])

        # body_constant: name|b{body}
        if len(parts) == 2:
            return cls(name=parts[0], body=_parse_body(parts[1], s))

        # state: name|phase|b{body}
        if len(parts) == 3:
            return cls(name=parts[0], phase=parts[1], body=_parse_body(parts[2], s))

        # segment: name|phase|end_phase|b{body}
        if len(parts) == 4:
            return cls(
                name=parts[0],
                phase=parts[1],
                end_phase=parts[2],
                body=_parse_body(parts[3], s),
            )

        raise InvariantViolation(f"Cannot parse render string: {s!r}")


def _parse_body(token: str, original: str) -> int:
    """Parse the `b{int}` body suffix; raise InvariantViolation on malformed input."""
    if not token.startswith("b"):
        raise InvariantViolation(
            f"Cannot parse render string {original!r}: body field {token!r} missing 'b' prefix"
        )
    body_str = token[1:]
    if not body_str.isdigit():
        raise InvariantViolation(
            f"Cannot parse render string {original!r}: body index {body_str!r} is not an integer"
        )
    return int(body_str)
