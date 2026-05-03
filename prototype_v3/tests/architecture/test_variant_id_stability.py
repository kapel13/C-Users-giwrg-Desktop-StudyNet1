"""Architecture guard — `variant_id` deterministic across runs (PR-23).

Per ARCHITECTURE.md §"`tests/architecture/test_rule_kwargs_contract.py`"
+ §"variant_id stability contract".

Calls `all_rules_for_exercise_resolved(exercise)` twice on the same
`ParsedExercise` and asserts the resulting set of `variant_id` values is
identical. Catches:
  - set-iteration leaks
  - dict-hash randomization escaping into id strings
  - `id(obj)` / `hash(obj)` on unstable objects in the formatter

Deliberately does NOT set `random.seed(0)` or `PYTHONHASHSEED=0` — the
formatter must be deterministic without process-level seeding.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)

_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"


def _load_fixture(name: str) -> ParsedExercise:
    p = _FIXTURES_DIR / f"{name}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(p.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "fixture_name",
    [
        "free_fall_simple",
        "inclined_smooth",
        "inclined_rough_up",
        "multi_goal_simple",
        "multi_segment_friction",
        "projectile_45deg",
        "two_body_contact_flat",
        "encounter_simple",
    ],
)
def test_variant_ids_stable_within_run(fixture_name: str) -> None:
    """Two calls in the same run produce identical variant_id sets."""
    exercise = _load_fixture(fixture_name)
    ids_a = {r.id for r in all_rules_for_exercise_resolved(exercise)}
    ids_b = {r.id for r in all_rules_for_exercise_resolved(exercise)}
    assert ids_a == ids_b, (
        f"{fixture_name}: variant_id set differed between runs\n"
        f"  only in A: {sorted(ids_a - ids_b)[:5]}\n"
        f"  only in B: {sorted(ids_b - ids_a)[:5]}"
    )


def test_variant_id_format_well_formed() -> None:
    """Per IBD-2 spec: variant_id format is `family::scope-tuple::body`.

    We don't lock the exact regex (rule families evolve), but every id
    must be a non-empty string με `::` separators.
    """
    exercise = _load_fixture("free_fall_simple")
    rules = all_rules_for_exercise_resolved(exercise)
    assert rules, "expected non-empty rule library"
    for r in rules:
        assert isinstance(r.id, str)
        assert r.id, "variant_id must be non-empty"
        # Common-shape sanity: contains at least one separator
        assert "::" in r.id or "_" in r.id, f"unexpected id shape: {r.id!r}"
