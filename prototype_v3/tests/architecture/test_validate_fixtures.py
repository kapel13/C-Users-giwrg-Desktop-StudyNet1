"""Pytest wrapper for `scripts/validate_fixtures.py` (PR-23).

Per pr-details PR-23 §4 + ARCHITECTURE.md §"Offline fixture validator"
line 3574: «pytest collects the script as a single test that fails με
joined error list if any fixture is invalid».
"""

from __future__ import annotations

from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_FIXTURES_DIR = _REPO_ROOT / "prototype_v3" / "tests" / "fixtures" / "acceptance"


def test_all_fixtures_pass_offline_validation() -> None:
    import sys

    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))
    from scripts.validate_fixtures import validate_one

    fixtures = sorted(_FIXTURES_DIR.glob("*.parsed_exercise.json"))
    assert fixtures, f"no fixtures found under {_FIXTURES_DIR}"

    all_errors: list[str] = []
    for f in fixtures:
        all_errors.extend(validate_one(f))

    assert not all_errors, "Fixture validation failures:\n  " + "\n  ".join(all_errors)
