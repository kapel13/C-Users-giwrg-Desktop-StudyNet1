from __future__ import annotations

from prototype.physics_quantities import (
    CANONICAL_QUANTITY_KEYS,
    ENGINE_SAFE_DEFAULT_QUANTITY_KEYS,
    LEGACY_ALIAS_KEYS,
    SUPPORTED_QUANTITY_KEYS,
    canonicalize_horizontal_force_quantity_mapping,
    canonicalize_horizontal_quantity_mapping,
    canonicalize_vertical_quantity_mapping,
    get_horizontal_force_canonical_symbol,
    get_horizontal_canonical_symbol,
    get_quantity_policy,
    get_quantity_registry,
    get_vertical_canonical_symbol,
)


def test_registry_contains_expected_canonical_direction():
    assert {"vx", "vx0", "vy", "vy0", "v_mag", "x", "h", "theta"} <= (
        CANONICAL_QUANTITY_KEYS
    )
    assert "a" in CANONICAL_QUANTITY_KEYS
    assert "Fnet_x" in CANONICAL_QUANTITY_KEYS


def test_registry_retains_legacy_aliases_for_compatibility():
    assert LEGACY_ALIAS_KEYS == {"v", "v0", "s", "Fnet"}
    assert LEGACY_ALIAS_KEYS <= SUPPORTED_QUANTITY_KEYS


def test_engine_safe_defaults_stay_legacy_compatible_for_now():
    assert {"v", "v0", "s", "Fnet"} <= ENGINE_SAFE_DEFAULT_QUANTITY_KEYS
    assert "vx" not in ENGINE_SAFE_DEFAULT_QUANTITY_KEYS
    assert "v_mag" not in ENGINE_SAFE_DEFAULT_QUANTITY_KEYS
    assert "x" not in ENGINE_SAFE_DEFAULT_QUANTITY_KEYS


def test_policy_notes_do_not_allow_hidden_alias_rewrites():
    assert "Do not silently rewrite" in get_quantity_policy("v").notes
    assert "Do not silently rewrite" in get_quantity_policy("v0").notes
    assert "Do not silently rewrite" in get_quantity_policy("s").notes


def test_registry_symbols_are_unique():
    symbols = [policy.symbol for policy in get_quantity_registry()]
    assert len(symbols) == len(set(symbols))


def test_horizontal_boundary_canonicalization_rewrites_legacy_aliases():
    canonicalized = canonicalize_horizontal_quantity_mapping(
        {"v0": 0.0, "a": 2.0, "t": 10.0, "v": 20.0, "s": 100.0}
    )

    assert canonicalized == {"vx0": 0.0, "a": 2.0, "t": 10.0, "vx": 20.0, "x": 100.0}


def test_horizontal_boundary_canonicalization_keeps_explicit_canonical_values():
    canonicalized = canonicalize_horizontal_quantity_mapping(
        {"v0": 0.0, "vx0": 1.0, "v": 20.0, "vx": 21.0, "s": 100.0, "x": 101.0}
    )

    assert canonicalized["vx0"] == 1.0
    assert canonicalized["vx"] == 21.0
    assert canonicalized["x"] == 101.0
    assert "v0" not in canonicalized
    assert "v" not in canonicalized
    assert "s" not in canonicalized


def test_horizontal_goal_canonicalization_is_boundary_only():
    assert get_horizontal_canonical_symbol("v") == "vx"
    assert get_horizontal_canonical_symbol("v0") == "vx0"
    assert get_horizontal_canonical_symbol("s") == "x"
    assert get_horizontal_canonical_symbol("h") == "h"


def test_horizontal_force_boundary_canonicalization_rewrites_legacy_aliases():
    canonicalized = canonicalize_horizontal_force_quantity_mapping(
        {"Fnet": 20.0, "m": 10.0, "a": 2.0}
    )

    assert canonicalized == {"Fnet_x": 20.0, "m": 10.0, "a": 2.0}


def test_horizontal_force_goal_canonicalization_is_boundary_only():
    assert get_horizontal_force_canonical_symbol("Fnet") == "Fnet_x"
    assert get_horizontal_force_canonical_symbol("Fapp") == "Fapp"


def test_vertical_boundary_canonicalization_rewrites_legacy_aliases():
    canonicalized = canonicalize_vertical_quantity_mapping(
        {"v0": 20.0, "v": 0.0, "g": 10.0, "s": 20.0}
    )

    assert canonicalized == {"vy0": 20.0, "vy": 0.0, "g": 10.0, "h": 20.0}


def test_vertical_boundary_canonicalization_keeps_explicit_canonical_values():
    canonicalized = canonicalize_vertical_quantity_mapping(
        {"v0": 20.0, "vy0": 21.0, "v": 0.0, "vy": 1.0, "s": 20.0, "h": 22.0}
    )

    assert canonicalized["vy0"] == 21.0
    assert canonicalized["vy"] == 1.0
    assert canonicalized["h"] == 22.0
    assert "v0" not in canonicalized
    assert "v" not in canonicalized
    assert "s" not in canonicalized


def test_vertical_goal_canonicalization_is_boundary_only():
    assert get_vertical_canonical_symbol("v") == "vy"
    assert get_vertical_canonical_symbol("v0") == "vy0"
    assert get_vertical_canonical_symbol("s") == "h"
    assert get_vertical_canonical_symbol("x") == "x"
