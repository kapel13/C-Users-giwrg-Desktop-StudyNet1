"""Tests for `physics/domain/events.py` — PhysicsEvent enum + event_constraints.

Per ARCHITECTURE.md §"events.py — PhysicsEvent enum and constraints"
+ §OQ-1 (signed vy fallback for GROUND_IMPACT).
"""

from __future__ import annotations

import math

import pytest

from prototype_v3.subject_modules.physics.domain.events import (
    PhysicsEvent,
    event_constraints,
)


# ----------------------------------------------------------------------
# PhysicsEvent enum — exactly 3 values, no v2 leftovers
# ----------------------------------------------------------------------
class TestPhysicsEventEnum:
    def test_three_values_only(self) -> None:
        assert {e.value for e in PhysicsEvent} == {"apex", "ground_impact", "same_level"}

    def test_no_horiz_launch(self) -> None:
        # v2 had HORIZ_LAUNCH; v3 removed it (initial conditions go in `known`)
        assert "horiz_launch" not in {e.value for e in PhysicsEvent}

    def test_no_free_fall_drop(self) -> None:
        assert "free_fall_drop" not in {e.value for e in PhysicsEvent}

    def test_str_subclass(self) -> None:
        assert PhysicsEvent.APEX == "apex"


# ----------------------------------------------------------------------
# APEX event — vy = 0 at the apex phase
# ----------------------------------------------------------------------
class TestApexEvent:
    def test_apex_emits_no_rules_post_pr_13e(self) -> None:
        # PR-13e: APEX's `vy = 0` constraint is now preloaded as an implied
        # given by `givens_preloader`, not emitted as a zero-arg rule. The
        # event_constraints function still exists for dispatcher-API stability
        # but returns an empty tuple for APEX.
        rules = event_constraints(PhysicsEvent.APEX, "apex_1", 1, ["launch_0", "apex_1", "impact_2"])
        assert rules == ()


# ----------------------------------------------------------------------
# GROUND_IMPACT event — primary y=0 + signed vy fallback
# ----------------------------------------------------------------------
class TestGroundImpactEvent:
    def _rules(self) -> tuple:
        return event_constraints(PhysicsEvent.GROUND_IMPACT, "impact_1", 1, ["drop_0", "impact_1"])

    def test_one_rule_emitted_signed_vy_only(self) -> None:
        # PR — ground_impact harmonization: the `y = 0` rule was moved to
        # implied given (preloaded via PHASE_EVENT_CONSTANTS). Only the
        # signed-vy derivation fallback remains ως BFS rule.
        rules = self._rules()
        assert len(rules) == 1

    def test_fallback_rule_is_signed_vy(self) -> None:
        rules = self._rules()
        (fallback,) = rules
        assert fallback.produces.name == "vy"
        assert fallback.family == "events.ground_impact"
        # Needs (vm, vx) at the impact phase
        needs_names = {ref.name for ref in fallback.needs}
        assert needs_names == {"vm", "vx"}
        # Compute returns NEGATIVE sqrt
        result = fallback.compute_fn(vm=10.0, vx=6.0)
        # |vy| = sqrt(100 - 36) = 8; signed = -8
        assert result == pytest.approx(-8.0)

    def test_fallback_signed_value_for_free_fall_pattern(self) -> None:
        # vm=24.495 (free-fall impact at 30m), vx=0 → vy = -24.495
        rules = self._rules()
        (fallback,) = rules
        assert fallback.produces.name == "vy"
        result = fallback.compute_fn(vm=math.sqrt(2 * 9.81 * 30), vx=0.0)
        assert result == pytest.approx(-math.sqrt(2 * 9.81 * 30))
        assert result < 0  # always descending


# ----------------------------------------------------------------------
# SAME_LEVEL event — dy = 0 over full trajectory (first phase → last phase)
# ----------------------------------------------------------------------
class TestSameLevelEvent:
    def test_same_level_emits_no_rules_post_pr_13e(self) -> None:
        # PR-13e: SAME_LEVEL's `dy|first→last = 0` constraint is now preloaded
        # as an implied given by `givens_preloader`, not emitted as a zero-arg
        # rule. The event_constraints function still exists for dispatcher-API
        # stability but returns an empty tuple for SAME_LEVEL.
        phases = ["launch_0", "apex_1", "impact_2"]
        rules = event_constraints(PhysicsEvent.SAME_LEVEL, "impact_2", 1, phases)
        assert rules == ()


# ----------------------------------------------------------------------
# Family naming — every rule prefixed with `events.`
# ----------------------------------------------------------------------
class TestFamilyNaming:
    def test_all_rules_have_events_prefix(self) -> None:
        all_rules = (
            event_constraints(PhysicsEvent.APEX, "apex_1", 1, ["p0", "apex_1", "p2"])
            + event_constraints(PhysicsEvent.GROUND_IMPACT, "impact_1", 1, ["p0", "impact_1"])
            + event_constraints(PhysicsEvent.SAME_LEVEL, "p2", 1, ["p0", "p1", "p2"])
        )
        for r in all_rules:
            assert r.family.startswith("events."), f"{r.family} should start with 'events.'"


# ----------------------------------------------------------------------
# Determinism — same args produce same variant_ids
# ----------------------------------------------------------------------
class TestErrorPaths:
    def test_unknown_event_raises(self) -> None:
        # Bypass the enum by passing a string that doesn't match any value
        # via a fake enum member would still go through the isinstance/is checks.
        # Direct test: passing a non-PhysicsEvent value to the function.
        with pytest.raises(ValueError, match=r"Unknown PhysicsEvent"):
            event_constraints("not_a_real_event", "p1", 1, ["p0", "p1"])  # type: ignore[arg-type]

    def test_same_level_single_phase_returns_empty_tuple(self) -> None:
        # Per PR-A2 (closes finding 1.4): SAME_LEVEL's `dy=0` preloading
        # works regardless of phase count. The previous trap raising
        # «SAME_LEVEL requires at least 2 phases» (in the now-deleted
        # `_same_level_rules` helper) was a stale defensive check that
        # would have crashed the rule generator on a single-phase timeline
        # carrying a stray SAME_LEVEL event. Per ARCHITECTURE.md:597-601
        # the helper was deleted; the dispatcher returns `()` directly.
        rules = event_constraints(PhysicsEvent.SAME_LEVEL, "p0", 1, ["p0"])
        assert rules == ()

    def test_ground_impact_signed_vy_negative_discriminant_raises(self) -> None:
        # vm² < vx² is physically impossible but we still want a clean error.
        # Post PR-A4 (closes finding 3.2): the rule raises `RuleSkipped`
        # which inherits from `ValueError` for backward compat.
        rules = event_constraints(PhysicsEvent.GROUND_IMPACT, "impact_1", 1, ["p0", "impact_1"])
        fallback = next(r for r in rules if r.produces.name == "vy")
        with pytest.raises(ValueError, match="vm²"):
            fallback.compute_fn(vm=3.0, vx=10.0)


class TestDeterminism:
    def test_apex_variant_ids_stable(self) -> None:
        a = event_constraints(PhysicsEvent.APEX, "apex_1", 1, ["p0", "apex_1"])
        b = event_constraints(PhysicsEvent.APEX, "apex_1", 1, ["p0", "apex_1"])
        assert tuple(r.id for r in a) == tuple(r.id for r in b)
