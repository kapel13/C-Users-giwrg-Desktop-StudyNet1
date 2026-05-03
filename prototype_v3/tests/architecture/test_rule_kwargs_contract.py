"""Architecture guard — `RuleVariant.input_names` contract (PR-23).

Per ARCHITECTURE.md §"`tests/architecture/test_rule_kwargs_contract.py`"
(line 3662) + §"compute_fn kwargs convention".

For every RuleVariant in the global library:
  - If `input_names` is non-empty → `len(input_names) == len(needs)`.
  - If `input_names` is empty AND needs is empty → no inputs to name; OK.
  - If `input_names` is empty AND needs is non-empty → the generating
    module must be in the explicit allowlist
    (multi-body generators where flat-keyword naming would collide).

Catches the late-binding closure-capture bug pattern documented in
`interaction_rules.py` before it reaches runtime.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)

_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"

# Files allowed to emit RuleVariants with empty input_names AND non-empty
# needs (multi-body / cross-segment generators where flat-keyword naming
# would collide; see ARCH:3654-3656 + plan-deviations PR-23).
#
# Note: spec line 1706 originally listed only `interaction_rules.py`. Empirical
# audit during PR-23 implementation surfaced two more legitimate cases:
#   - dynamics_laws.py emits `flat.fy_equilibrium::fny_zero::*` (segment-scoped
#     equilibrium where `fny` resolves via render-string lookup of segment-
#     specific quantities — same pattern as multi-body).
#   - inclined_plane_laws.py: same pattern for inclined-segment fy_equilibrium.
EMPTY_INPUT_NAMES_NEEDS_ALLOWLIST: frozenset[str] = frozenset(
    {
        "interaction_rules.py",
        "dynamics_laws.py",
        "inclined_plane_laws.py",
    }
)


def _generator_filename(rule) -> str | None:
    """Best-effort lookup of the file that defines `rule.compute_fn`."""
    fn = rule.compute_fn
    try:
        return Path(inspect.getsourcefile(fn) or "").name or None
    except (TypeError, OSError):
        return None


def _load_fixture(name: str) -> ParsedExercise:
    p = _FIXTURES_DIR / f"{name}.parsed_exercise.json"
    return ParsedExercise.model_validate_json(p.read_text(encoding="utf-8"))


def test_input_names_length_matches_needs_for_named_rules() -> None:
    """Per-body rules must declare input_names matching len(needs) exactly."""
    exercise = _load_fixture("multi_goal_simple")
    rules = all_rules_for_exercise_resolved(exercise)
    offenders: list[tuple[str, int, int]] = []
    for r in rules:
        if r.input_names and len(r.input_names) != len(r.needs):
            offenders.append((r.id, len(r.input_names), len(r.needs)))
    assert not offenders, (
        "Rules with non-empty input_names must have len(input_names) == len(needs):\n"
        + "\n".join(f"  {rid}: input_names={n_in}, needs={n_need}" for rid, n_in, n_need in offenders)
    )


def test_empty_input_names_zero_needs_or_allowlisted() -> None:
    """Empty input_names is OK iff (needs empty) OR (generator allowlisted)."""
    exercise = _load_fixture("two_body_contact_flat")
    rules = all_rules_for_exercise_resolved(exercise)
    offenders: list[tuple[str, str | None, int]] = []
    for r in rules:
        if not r.input_names and r.needs:
            # Has inputs but no naming — must be allowlisted multi-body case.
            fname = _generator_filename(r)
            if fname not in EMPTY_INPUT_NAMES_NEEDS_ALLOWLIST:
                offenders.append((r.id, fname, len(r.needs)))
    assert not offenders, (
        "Rules with empty input_names AND non-empty needs must come from "
        f"{sorted(EMPTY_INPUT_NAMES_NEEDS_ALLOWLIST)}:\n"
        + "\n".join(f"  {rid}: from {fname!r}, needs={n_need}" for rid, fname, n_need in offenders)
    )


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
def test_kwargs_contract_holds_per_fixture(fixture_name: str) -> None:
    """Sweep all 8 acceptance fixtures — every rule must satisfy the contract."""
    exercise = _load_fixture(fixture_name)
    rules = all_rules_for_exercise_resolved(exercise)
    for r in rules:
        if r.input_names:
            assert len(r.input_names) == len(r.needs), (
                f"{fixture_name}: rule {r.id} has input_names={list(r.input_names)} "
                f"but needs has {len(r.needs)} entries"
            )
        elif r.needs:
            fname = _generator_filename(r)
            assert fname in EMPTY_INPUT_NAMES_NEEDS_ALLOWLIST, (
                f"{fixture_name}: rule {r.id} has empty input_names AND "
                f"non-empty needs but is from {fname!r}, not in allowlist "
                f"{sorted(EMPTY_INPUT_NAMES_NEEDS_ALLOWLIST)}"
            )
        # else: empty input_names AND empty needs — no inputs to name, OK.
