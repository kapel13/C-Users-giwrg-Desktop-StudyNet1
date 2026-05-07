"""scripts/validate_fixtures.py — offline fixture validator (PR-23).

Per ARCHITECTURE.md §"Offline fixture validator" (line 3570) + pr-details PR-23 §4.

For every fixture under `tests/fixtures/acceptance/*.parsed_exercise.json`:
  Stage 1: Pydantic load via `ParsedExercise.model_validate_json`
  Stage 2: `validate_parsed_exercise(parsed)` cross-reference checks
  Stage 3: `check_solve_preconditions(parsed)` per-goal preconditions
  Stage 4: every `goal_id` has a key σε `<fixture>.expected_paths.json`

Exits 0 on full pass, 1 on any failure με joined error list.

Wrapped as a single pytest test in `prototype_v3/conftest.py` so CI runs it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_FIXTURES_DIR = _REPO_ROOT / "prototype_v3" / "tests" / "fixtures" / "acceptance"

# Fixtures whose Stage 3 reachability is intentionally a fallback (DRAFT
# fixtures, encounter scenarios deferred to v3.x, etc.). Per
# `tests/physics/test_acceptance.py::_DRAFT_FIXTURES` and PR-B1 of unified
# implementation plan (Stage 3 reachability wiring, closes finding 1.3) —
# the validator now actually runs the reachability walk, so these
# legitimate-fallback fixtures must be excluded from Stage 3 enforcement.
#
# TODO(v3.x): remove `encounter_simple` when collision rules ship.
# Adding any new fixture here without a tracked v3.x follow-up issue
# silently masks reachability regressions — don't.
_STAGE3_FALLBACK_ALLOWED: frozenset[str] = frozenset({"encounter_simple"})

sys.path.insert(0, str(_REPO_ROOT))

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (  # noqa: E402
    ParsedExercise,
    check_solve_preconditions,
    validate_parsed_exercise,
)


def validate_one(fixture_path: Path) -> list[str]:
    """Return a list of error strings for `fixture_path`. Empty list = OK."""
    errors: list[str] = []
    name = fixture_path.stem.replace(".parsed_exercise", "")

    # Stage 1: Pydantic
    try:
        parsed = ParsedExercise.model_validate_json(fixture_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{name}: Stage 1 (Pydantic): {exc}"]

    # Stage 2: cross-reference validation
    stage2_errors = validate_parsed_exercise(parsed)
    blocking = [e for e in stage2_errors if e.severity == "error"]
    if blocking:
        for e in blocking:
            errors.append(f"{name}: Stage 2: [{e.code}] {e.message}")

    # Stage 3: solve preconditions per goal
    report = check_solve_preconditions(parsed)
    if name not in _STAGE3_FALLBACK_ALLOWED:
        for goal_id, outcome in report.per_goal_outcome.items():
            if outcome == "fallback":
                blocked = report.blocking_fields.get(goal_id, ())
                errors.append(
                    f"{name}: Stage 3: goal {goal_id!r} unreachable "
                    f"(blocking_fields={list(blocked)})"
                )

    # Stage 4: expected_paths.json keys cover every goal
    expected_path = fixture_path.with_name(f"{name}.expected_paths.json")
    if not expected_path.exists():
        errors.append(f"{name}: Stage 4: missing {expected_path.name}")
    else:
        try:
            blob = json.loads(expected_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{name}: Stage 4: malformed expected_paths.json: {exc}")
            return errors
        expected_keys = set(blob.keys()) if isinstance(blob, dict) else set()
        for g in parsed.goals:
            if g.id not in expected_keys:
                errors.append(
                    f"{name}: Stage 4: goal {g.id!r} not in expected_paths keys "
                    f"(found: {sorted(expected_keys)})"
                )

    return errors


def main() -> int:
    fixtures = sorted(_FIXTURES_DIR.glob("*.parsed_exercise.json"))
    if not fixtures:
        print(f"No fixtures found under {_FIXTURES_DIR}", file=sys.stderr)
        return 1

    all_errors: list[str] = []
    for f in fixtures:
        all_errors.extend(validate_one(f))

    if all_errors:
        print("--- fixture validation errors ---", file=sys.stderr)
        for e in all_errors:
            print(f"  {e}", file=sys.stderr)
        return 1

    print(f"OK — {len(fixtures)} fixture(s) validated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
