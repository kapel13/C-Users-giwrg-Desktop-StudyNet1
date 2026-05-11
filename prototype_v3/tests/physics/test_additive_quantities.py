"""TDD tests for PR-α — multi-segment composition for path-integral works.

Per `findings/2026-05-10-rule-library-completeness-plan.md` §3.

Pre-flight grep (2026-05-10) confirmed 4 of 7 candidate names actually
exist in the library as emitted segment quantities:
    W_friction, W_gravity, W_net, W_applied
The other 3 from the plan (W_total, W_external, dEk/dU/dEm) were
naming mismatches or non-segment quantities; see plan §3.2.0 + commit body.

These tests must be written BEFORE editing `policies.py::ADDITIVE_SEGMENT_NAMES`.
"""

from __future__ import annotations

from prototype_v3.subject_modules.physics.domain.policies import ADDITIVE_SEGMENT_NAMES
from prototype_v3.subject_modules.physics.domain.structural_laws import (
    structural_segment_composition_rules,
)

# Confirmed by Step 0 pre-flight grep (2026-05-10):
_PR_ALPHA_CONFIRMED_WORK_NAMES = ("W_friction", "W_gravity", "W_net", "W_applied")


class TestAdditiveSegmentNamesExtension:
    def test_kinematic_axes_preserved(self) -> None:
        """Regression: the 4 v2/v3 kinematic axes stay in ADDITIVE_SEGMENT_NAMES."""
        for name in ("dt", "dx", "dy", "ds"):
            assert name in ADDITIVE_SEGMENT_NAMES

    def test_path_integral_work_quantities_added(self) -> None:
        """PR-α: confirmed path-integral work quantities are members of
        ADDITIVE_SEGMENT_NAMES so structural_segment_composition_rules
        emits multi-segment composition for them.
        """
        missing = [n for n in _PR_ALPHA_CONFIRMED_WORK_NAMES if n not in ADDITIVE_SEGMENT_NAMES]
        assert not missing, f"PR-α regression: {missing} missing from ADDITIVE_SEGMENT_NAMES"


class TestWorkMultiSegmentComposition:
    def test_w_friction_three_phase_composition_emitted(self) -> None:
        """Pin: structural_segment_composition_rules emits W_friction|p0|p2
        forward composition rule for a 3-phase chain.
        """
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        forwards = [
            r
            for r in rules
            if r.produces.name == "W_friction"
            and r.produces.phase == "p0"
            and r.produces.end_phase == "p2"
        ]
        assert len(forwards) == 1, "expected exactly one W_friction forward composition for span (p0,p2)"
        assert forwards[0].compute_fn(**{"term_0": -3.0, "term_1": -5.0}) == -8.0

    def test_w_gravity_three_phase_composition_emitted(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        produces_names = {r.produces.name for r in rules}
        assert "W_gravity" in produces_names

    def test_w_net_three_phase_composition_emitted(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        produces_names = {r.produces.name for r in rules}
        assert "W_net" in produces_names

    def test_w_applied_three_phase_composition_emitted(self) -> None:
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        produces_names = {r.produces.name for r in rules}
        assert "W_applied" in produces_names

    def test_w_friction_inverse_solves_first_subsegment(self) -> None:
        """Inverse: W_friction|p0|p1 = W_friction|p0|p2 - W_friction|p1|p2."""
        rules = structural_segment_composition_rules(
            phase_ids=("p0", "p1", "p2"),
            body=1,
            segment_rule_families={("p0", "p1"): set(), ("p1", "p2"): set()},
        )
        inverse = next(
            r
            for r in rules
            if r.produces.name == "W_friction"
            and r.produces.phase == "p0"
            and r.produces.end_phase == "p1"
        )
        result = inverse.compute_fn(**{"whole": -8.0, "term_1": -5.0})
        assert result == -3.0
