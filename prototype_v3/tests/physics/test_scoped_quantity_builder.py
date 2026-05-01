"""Tests for `scoped_quantity_builder` — three-tier symbol canonicalization (PR-14).

Per ARCHITECTURE.md §"Canonicalization policy (C5 — RESOLVED)" + pr-details PR-14.

Verifies:
  - CANONICAL_SET entries return identity.
  - SAFE_ALIASES entries map to their documented canonical (silent rewrite).
  - AMBIGUOUS_FORBIDDEN entries raise AmbiguousSymbol with helpful suggestions.
  - Indexed-force regex matches F<i>, fx<i>, fy<i>, fs<i>, fn<i>, th_F<i>, W_F<i>
    and only those forms.
  - Unknown / malformed symbols raise UnknownSymbol.
  - build_scoped_quantity validates symbol's scope binding and raises
    ScopeMismatch on disagreement.
  - Module-import-time invariant validates the three sets are disjoint and that
    every SAFE_ALIASES value is in CANONICAL_SET.
  - Greek aliases round-trip cleanly (UTF-8).
"""

from __future__ import annotations

import pytest

from prototype_v3.shared_kernel.domain import (
    AmbiguousSymbol,
    InvariantViolation,
    QuantityRef,
    ScopeMismatch,
    UnknownSymbol,
)
from prototype_v3.subject_modules.physics.ingestion.engine.scoped_quantity_builder import (
    AMBIGUOUS_FORBIDDEN,
    CANONICAL_SET,
    SAFE_ALIASES,
    ScopeKind,
    build_scoped_quantity,
    canonicalize,
)


# ======================================================================
# CANONICAL_SET — every entry returns identity
# ======================================================================
class TestCanonicalSet:
    @pytest.mark.parametrize(
        "symbol",
        [
            # kinematics
            "x",
            "y",
            "vx",
            "vy",
            "vm",
            "vs",
            "ax",
            "ay",
            "as",
            "an_perp",
            "dx",
            "dy",
            "ds",
            "dt",
            # dynamics
            "g",
            "m",
            "mu",
            "n",
            "w",
            "f",
            "phi",
            "th",
            "fx_friction",
            "fs_friction",
            "fnx",
            "fny",
            "fns",
            "fnn",
            "gs",
            "gn",
            # energy / work
            "Ek",
            "Ug",
            "Em",
            "W_gravity",
            "W_friction",
            "W_net",
            "W_applied",
        ],
    )
    def test_canonical_returns_identity(self, symbol: str) -> None:
        assert canonicalize(symbol) == symbol


# ======================================================================
# SAFE_ALIASES — silent rewrite to canonical
# ======================================================================
class TestSafeAliases:
    @pytest.mark.parametrize(
        ("alias", "expected_canonical"),
        [
            # Unicode → ASCII (degree/angle/coefficient)
            ("θ", "th"),
            ("Θ", "th"),
            ("φ", "phi"),
            ("Φ", "phi"),
            ("μ", "mu"),
            # Energy textbook short forms
            ("K", "Ek"),
            ("Kc", "Ek"),
            ("K_c", "Ek"),
            ("U", "Ug"),
            ("U_g", "Ug"),
            ("Up", "Ug"),
            ("E", "Em"),
            ("E_mech", "Em"),
            # Greek work forms
            ("W_β", "W_gravity"),
            ("W_βάρους", "W_gravity"),
            ("W_w", "W_gravity"),
            ("W_τ", "W_friction"),
            ("W_τριβής", "W_friction"),
            ("W_ολ", "W_net"),
            ("W_ολικό", "W_net"),
            ("W_total", "W_net"),
            ("W_F_ολ", "W_applied"),
            ("W_εξ", "W_applied"),
            ("W_F_total", "W_applied"),
            ("W_applied_total", "W_applied"),
            ("W_F_sum", "W_applied"),
        ],
    )
    def test_alias_maps_to_canonical(self, alias: str, expected_canonical: str) -> None:
        assert canonicalize(alias) == expected_canonical

    def test_e_mech_with_unicode_subscript_round_trips(self) -> None:
        # Verifies Greek-aware key (E_μηχ) survives UTF-8 lookup.
        assert canonicalize("E_μηχ") == "Em"


# ======================================================================
# AMBIGUOUS_FORBIDDEN — hard reject with helpful suggestions
# ======================================================================
class TestAmbiguousForbidden:
    @pytest.mark.parametrize(
        ("symbol", "must_mention"),
        [
            ("v", ["vx", "vy", "vm"]),
            ("v0", ["vx", "vy", "vm"]),
            ("v_0", ["vx", "vy", "vm"]),
            ("u", ["vx", "vy", "vm"]),
            ("a", ["ax", "ay", "as"]),
            ("a0", ["ax", "ay", "as"]),
            ("fx", ["fnx"]),
            ("fy", ["fny"]),
            ("F", ["F1"]),
            ("W_F", ["W_F1", "W_applied"]),
        ],
    )
    def test_ambiguous_raises_with_suggestions(self, symbol: str, must_mention: list[str]) -> None:
        with pytest.raises(AmbiguousSymbol) as excinfo:
            canonicalize(symbol)
        msg = str(excinfo.value)
        for fragment in must_mention:
            assert fragment in msg, f"expected {fragment!r} in error message {msg!r}"


# ======================================================================
# Indexed-force regex
# ======================================================================
class TestIndexedForms:
    @pytest.mark.parametrize(
        "symbol",
        [
            # F<i>
            "F1",
            "F2",
            "F10",
            "F100",
            # fx<i> / fy<i> / fs<i> / fn<i>
            "fx1",
            "fx2",
            "fx99",
            "fy1",
            "fy3",
            "fs1",
            "fs2",
            "fn1",
            "fn2",
            # th_F<i>
            "th_F1",
            "th_F2",
            # W_F<i>
            "W_F1",
            "W_F2",
            "W_F100",
        ],
    )
    def test_indexed_returns_identity(self, symbol: str) -> None:
        assert canonicalize(symbol) == symbol

    @pytest.mark.parametrize(
        "symbol",
        [
            "F",  # bare F (in AMBIGUOUS_FORBIDDEN)
            "f1",  # no axis after f
            "F-1",  # negative index
            "F1.5",  # decimal index
            "Fa",  # non-digit suffix
            "fxa",  # non-digit suffix
            "fxn1",  # both x and n axis chars
            "fxx1",  # double axis char
            "Fone",  # spelled-out index
            "fX1",  # capital X (case-sensitive)
        ],
    )
    def test_malformed_indexed_falls_through(self, symbol: str) -> None:
        # These are NOT valid indexed forms — should raise either AmbiguousSymbol
        # (if the symbol happens to be in the forbidden set) or UnknownSymbol.
        with pytest.raises((AmbiguousSymbol, UnknownSymbol)):
            canonicalize(symbol)


# ======================================================================
# UnknownSymbol — anything else
# ======================================================================
class TestUnknownSymbol:
    @pytest.mark.parametrize(
        "symbol",
        [
            "xyz",
            "force",
            "velocity",
            "V_βάρους",  # mixed Latin/Greek (V instead of W)
            "q",
            "Ekε",  # canonical with extra char
            "Eks",
            "K_extra",
        ],
    )
    def test_unknown_symbol_raises(self, symbol: str) -> None:
        with pytest.raises(UnknownSymbol):
            canonicalize(symbol)

    def test_empty_string_raises(self) -> None:
        with pytest.raises(UnknownSymbol):
            canonicalize("")

    def test_whitespace_padded_raises(self) -> None:
        # Strict policy: no auto-strip. Pre-cleaning is caller's job.
        with pytest.raises(UnknownSymbol):
            canonicalize(" vx")
        with pytest.raises(UnknownSymbol):
            canonicalize("vx ")
        with pytest.raises(UnknownSymbol):
            canonicalize(" vx ")


# ======================================================================
# Disjoint-set invariant
# ======================================================================
class TestDisjointSetsInvariant:
    def test_canonical_and_aliases_disjoint(self) -> None:
        overlap = CANONICAL_SET & SAFE_ALIASES.keys()
        assert overlap == set(), f"overlap = {overlap}"

    def test_canonical_and_forbidden_disjoint(self) -> None:
        overlap = CANONICAL_SET & AMBIGUOUS_FORBIDDEN
        assert overlap == set(), f"overlap = {overlap}"

    def test_aliases_keys_and_forbidden_disjoint(self) -> None:
        overlap = SAFE_ALIASES.keys() & AMBIGUOUS_FORBIDDEN
        assert overlap == set(), f"overlap = {overlap}"

    def test_every_alias_value_is_canonical(self) -> None:
        non_canonical_targets = set(SAFE_ALIASES.values()) - CANONICAL_SET
        assert non_canonical_targets == set(), (
            f"these alias targets are not in CANONICAL_SET: {non_canonical_targets}"
        )

    def test_module_import_does_not_raise(self) -> None:
        # Re-importing should not raise — the disjoint-sets check ran at first
        # import and would have raised then if anything was wrong.
        import importlib

        from prototype_v3.subject_modules.physics.ingestion.engine import (
            scoped_quantity_builder,
        )

        importlib.reload(scoped_quantity_builder)


# ======================================================================
# build_scoped_quantity — scope binding
# ======================================================================
class TestBuildScopedQuantity:
    # ------- state-scoped -------
    def test_ek_with_state_scope(self) -> None:
        ref = build_scoped_quantity("Ek", ScopeKind.state(phase="p1", body=1))
        assert ref == QuantityRef(name="Ek", phase="p1", body=1)

    def test_ek_with_segment_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch, match="Ek"):
            build_scoped_quantity("Ek", ScopeKind.segment(from_phase="p0", to_phase="p1", body=1))

    def test_th_with_state_scope(self) -> None:
        ref = build_scoped_quantity("th", ScopeKind.state(phase="launch_0", body=1))
        assert ref.name == "th"
        assert ref.phase == "launch_0"

    def test_th_with_segment_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch):
            build_scoped_quantity("th", ScopeKind.segment(from_phase="p0", to_phase="p1", body=1))

    # ------- segment-scoped -------
    def test_w_gravity_with_segment_scope(self) -> None:
        ref = build_scoped_quantity("W_gravity", ScopeKind.segment(from_phase="p0", to_phase="p1", body=1))
        assert ref == QuantityRef(name="W_gravity", phase="p0", end_phase="p1", body=1)

    def test_w_gravity_with_state_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch, match="W_gravity"):
            build_scoped_quantity("W_gravity", ScopeKind.state(phase="p0", body=1))

    def test_phi_with_segment_scope(self) -> None:
        ref = build_scoped_quantity("phi", ScopeKind.segment(from_phase="top_0", to_phase="base_1", body=1))
        assert ref.name == "phi"

    def test_phi_with_state_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch):
            build_scoped_quantity("phi", ScopeKind.state(phase="top_0", body=1))

    def test_indexed_force_with_segment_scope(self) -> None:
        ref = build_scoped_quantity("F1", ScopeKind.segment(from_phase="p0", to_phase="p1", body=1))
        assert ref.name == "F1"

    def test_w_f1_with_segment_scope(self) -> None:
        ref = build_scoped_quantity("W_F1", ScopeKind.segment(from_phase="p0", to_phase="p1", body=1))
        assert ref.name == "W_F1"

    def test_indexed_force_with_state_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch):
            build_scoped_quantity("F1", ScopeKind.state(phase="p0", body=1))

    # ------- body_constant -------
    def test_m_with_body_scope(self) -> None:
        ref = build_scoped_quantity("m", ScopeKind.body_constant(body=1))
        assert ref == QuantityRef(name="m", body=1)

    def test_m_with_state_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch):
            build_scoped_quantity("m", ScopeKind.state(phase="p0", body=1))

    def test_mu_with_body_scope(self) -> None:
        ref = build_scoped_quantity("mu", ScopeKind.body_constant(body=1))
        assert ref.name == "mu"

    # ------- global -------
    def test_g_with_global_scope(self) -> None:
        ref = build_scoped_quantity("g", ScopeKind.global_())
        assert ref == QuantityRef(name="g")

    def test_g_with_body_scope_raises(self) -> None:
        with pytest.raises(ScopeMismatch):
            build_scoped_quantity("g", ScopeKind.body_constant(body=1))

    # ------- alias canonicalization in build_scoped_quantity -------
    def test_alias_input_canonicalizes_then_validates(self) -> None:
        # `K` is an alias for Ek (state-scoped).
        ref = build_scoped_quantity("K", ScopeKind.state(phase="p0", body=1))
        assert ref.name == "Ek"

    def test_alias_input_with_wrong_scope_still_raises(self) -> None:
        # `K → Ek` is state-scoped; segment scope must still raise.
        with pytest.raises(ScopeMismatch):
            build_scoped_quantity("K", ScopeKind.segment(from_phase="p0", to_phase="p1", body=1))

    def test_ambiguous_input_raises_before_scope_check(self) -> None:
        # `v` is in AMBIGUOUS_FORBIDDEN. Should raise AmbiguousSymbol BEFORE any
        # scope check (canonicalize runs first).
        with pytest.raises(AmbiguousSymbol):
            build_scoped_quantity("v", ScopeKind.state(phase="p0", body=1))

    def test_unknown_input_raises(self) -> None:
        with pytest.raises(UnknownSymbol):
            build_scoped_quantity("xyz", ScopeKind.state(phase="p0", body=1))


# ======================================================================
# Greek alias UTF-8 round-trip
# ======================================================================
class TestGreekRoundTrip:
    @pytest.mark.parametrize(
        ("greek_alias", "canonical"),
        [
            ("θ", "th"),
            ("Θ", "th"),
            ("φ", "phi"),
            ("Φ", "phi"),
            ("μ", "mu"),
            ("W_βάρους", "W_gravity"),
            ("W_τριβής", "W_friction"),
            ("W_ολ", "W_net"),
            ("W_ολικό", "W_net"),
            ("W_F_ολ", "W_applied"),
            ("W_εξ", "W_applied"),
            ("E_μηχ", "Em"),
        ],
    )
    def test_greek_alias_canonical(self, greek_alias: str, canonical: str) -> None:
        # Encode + decode via UTF-8 to verify the alias survives a JSON round-trip.
        round_tripped = greek_alias.encode("utf-8").decode("utf-8")
        assert round_tripped == greek_alias  # sanity
        assert canonicalize(round_tripped) == canonical


# ======================================================================
# Synthetic invariant violation (would catch a future drift)
# ======================================================================
class TestSyntheticInvariantViolation:
    def test_synthetic_overlap_raises(self, monkeypatch) -> None:
        # Verify the disjoint-sets validator would fire if a contributor
        # accidentally introduced overlap. We patch the sets at module
        # level and re-run the validator manually.
        from prototype_v3.subject_modules.physics.ingestion.engine import (
            scoped_quantity_builder as sqb,
        )

        # Inject overlap: K is in SAFE_ALIASES (→ Ek); also add to CANONICAL_SET.
        monkeypatch.setattr(sqb, "CANONICAL_SET", sqb.CANONICAL_SET | {"K"})
        with pytest.raises(InvariantViolation, match="SAFE_ALIASES keys"):
            sqb._validate_disjoint_sets()

    def test_synthetic_canonical_forbidden_overlap_raises(self, monkeypatch) -> None:
        from prototype_v3.subject_modules.physics.ingestion.engine import (
            scoped_quantity_builder as sqb,
        )

        # Inject overlap: 'v' is in AMBIGUOUS_FORBIDDEN; also add to CANONICAL_SET.
        monkeypatch.setattr(sqb, "CANONICAL_SET", sqb.CANONICAL_SET | {"v"})
        with pytest.raises(InvariantViolation, match="AMBIGUOUS_FORBIDDEN"):
            sqb._validate_disjoint_sets()

    def test_synthetic_alias_forbidden_overlap_raises(self, monkeypatch) -> None:
        from prototype_v3.subject_modules.physics.ingestion.engine import (
            scoped_quantity_builder as sqb,
        )

        # Inject overlap: alias 'v' (forbidden) → some canonical.
        # Add 'v' as a key in SAFE_ALIASES.
        monkeypatch.setattr(sqb, "SAFE_ALIASES", {**sqb.SAFE_ALIASES, "v": "vx"})
        with pytest.raises(InvariantViolation, match="SAFE_ALIASES keys overlap"):
            sqb._validate_disjoint_sets()

    def test_synthetic_alias_target_not_in_canonical_raises(self, monkeypatch) -> None:
        from prototype_v3.subject_modules.physics.ingestion.engine import (
            scoped_quantity_builder as sqb,
        )

        # Inject alias whose target is NOT in CANONICAL_SET.
        monkeypatch.setattr(sqb, "SAFE_ALIASES", {**sqb.SAFE_ALIASES, "qwerty": "not_a_canonical"})
        with pytest.raises(InvariantViolation, match="targets not in CANONICAL_SET"):
            sqb._validate_disjoint_sets()
