"""Acceptance fixtures parse cleanly under Stage 1 + Stage 2.

Per ARCHITECTURE.md §"Validation strategy" + pr-details PR-05 acceptance
criterion #2: «The 8 acceptance fixtures' parsed_exercise.json files all
parse successfully (Stage 1 + 2 clean)».

Each fixture is loaded via Pydantic (Stage 1) and then run through
validate_parsed_exercise (Stage 2). Both must pass with zero errors
on every fixture.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    ParsedExercise,
    validate_parsed_exercise,
)

_FIXTURES_ROOT = (
    Path(__file__).resolve().parents[3]
    / "tests"
    / "fixtures"
    / "acceptance"
)


def _fixture_ids() -> list[str]:
    return sorted(
        p.stem.removesuffix(".parsed_exercise")
        for p in _FIXTURES_ROOT.glob("*.parsed_exercise.json")
    )


@pytest.mark.parametrize("fixture_id", _fixture_ids())
def test_fixture_passes_stage_1(fixture_id: str) -> None:
    """Stage 1 = Pydantic round-trip (model_validate_json)."""
    raw = (_FIXTURES_ROOT / f"{fixture_id}.parsed_exercise.json").read_text(
        encoding="utf-8"
    )
    exercise = ParsedExercise.model_validate_json(raw)
    assert exercise.body_count >= 1
    assert len(exercise.goals) >= 1


@pytest.mark.parametrize("fixture_id", _fixture_ids())
def test_fixture_passes_stage_2_clean_or_warnings_only(fixture_id: str) -> None:
    """Stage 2 = cross-reference catalogue.

    Acceptance fixtures must produce zero ERRORS. They MAY produce warnings
    (e.g. goal_extra_known_overrides_known for parameter-variation
    sub-questions like multi_goal_simple). Errors are blocking;
    warnings are operational signals.
    """
    raw = (_FIXTURES_ROOT / f"{fixture_id}.parsed_exercise.json").read_text(
        encoding="utf-8"
    )
    exercise = ParsedExercise.model_validate_json(raw)
    errors = validate_parsed_exercise(exercise)
    blocking = [e for e in errors if e.severity == "error"]
    assert blocking == [], (
        f"{fixture_id} has Stage 2 errors:\n"
        + "\n".join(f"  • [{e.code}] {e.field}: {e.message}" for e in blocking)
    )


@pytest.mark.parametrize("fixture_id", _fixture_ids())
def test_fixture_round_trips_through_pydantic(fixture_id: str) -> None:
    """Pydantic-level round-trip: load → model_dump_json → load → equal."""
    raw = (_FIXTURES_ROOT / f"{fixture_id}.parsed_exercise.json").read_text(
        encoding="utf-8"
    )
    a = ParsedExercise.model_validate_json(raw)
    b = ParsedExercise.model_validate_json(a.model_dump_json())
    assert a == b


def test_eight_fixtures_present() -> None:
    """Sanity: confirm the expected 8 fixtures exist on disk."""
    ids = _fixture_ids()
    assert len(ids) == 8, f"Expected 8 acceptance fixtures; got {len(ids)}: {ids}"


def test_multi_goal_fixture_has_three_distinct_goals() -> None:
    """multi_goal_simple is the canonical multi-goal fixture per spec.

    pr-details PR-05 acceptance #4: «multi_goal_simple.parsed_exercise.json
    produces 3 GoalSpecs with distinct ids, all validate.»
    """
    raw = (_FIXTURES_ROOT / "multi_goal_simple.parsed_exercise.json").read_text(
        encoding="utf-8"
    )
    exercise = ParsedExercise.model_validate_json(raw)
    assert len(exercise.goals) == 3
    ids = {g.id for g in exercise.goals}
    assert len(ids) == 3, f"Goal ids should be distinct; got {ids}"
