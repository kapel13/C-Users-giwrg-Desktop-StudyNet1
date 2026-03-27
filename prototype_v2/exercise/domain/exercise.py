"""Exercise definition model for prototype_v2."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.shared_kernel.domain.exceptions import InvariantViolation
from prototype_v2.subject_modules.physics.domain.quantity_ref import QuantityRef
from prototype_v2.subject_modules.physics.domain.relation_spec import RelationSpec
from prototype_v2.subject_modules.physics.domain.scenario import ScenarioDef, resolve_scenario
from prototype_v2.subject_modules.physics.domain.state import State


@dataclass(frozen=True)
class ExerciseDefinition:
    """Minimal exercise model for deterministic path discovery."""

    id: str
    title: str
    scenario_id: str
    givens: dict[QuantityRef, float]
    goal: QuantityRef
    expected_value: float | None = None
    allowed_rule_families: tuple[str, ...] = field(default_factory=tuple)
    segment_rule_families: dict[str, tuple[str, ...]] = field(default_factory=dict)
    scenario_override: ScenarioDef | None = None
    relations: tuple[RelationSpec, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        scenario = self.scenario
        allowed_by_scenario = set(scenario.allowed_rule_families)
        disallowed = sorted(set(self.allowed_rule_families) - allowed_by_scenario)
        if disallowed:
            raise InvariantViolation(
                f"Exercise {self.id} enables rule families outside scenario {scenario.id}: {disallowed}"
            )

        for segment_key, families in self.segment_rule_families.items():
            try:
                start_phase, end_phase = segment_key.split(":", 1)
            except ValueError as exc:
                raise InvariantViolation(
                    f"Exercise {self.id} uses invalid segment key '{segment_key}'"
                ) from exc
            if start_phase not in scenario.phase_ids or end_phase not in scenario.phase_ids:
                raise InvariantViolation(
                    f"Exercise {self.id} uses unknown segment {segment_key} for scenario {scenario.id}"
                )
            disallowed_segment_families = sorted(set(families) - allowed_by_scenario)
            if disallowed_segment_families:
                raise InvariantViolation(
                    f"Exercise {self.id} enables segment-local rule families outside scenario "
                    f"{scenario.id} on {segment_key}: {disallowed_segment_families}"
                )

        refs_to_check = tuple(self.givens.keys()) + (self.goal,)
        for ref in refs_to_check:
            if ref.body is not None and ref.body > scenario.body_count:
                raise InvariantViolation(
                    f"Exercise {self.id} uses body {ref.body} outside scenario body_count={scenario.body_count}"
                )
            if ref.phase is not None and ref.phase not in scenario.phase_ids:
                raise InvariantViolation(
                    f"Exercise {self.id} uses unknown phase {ref.phase} for scenario {scenario.id}"
                )
            if ref.end_phase is not None and ref.end_phase not in scenario.phase_ids:
                raise InvariantViolation(
                    f"Exercise {self.id} uses unknown end phase {ref.end_phase} for scenario {scenario.id}"
                )

        for rel in self.relations:
            max_body = max(rel.body_a, rel.body_b)
            if max_body > scenario.body_count:
                raise InvariantViolation(
                    f"Exercise {self.id} uses relation body {max_body} "
                    f"outside scenario body_count={scenario.body_count}"
                )

    @property
    def scenario(self) -> ScenarioDef:
        if self.scenario_override is not None:
            return self.scenario_override
        return resolve_scenario(self.scenario_id)

    @property
    def active_rule_families(self) -> tuple[str, ...]:
        base = (
            self.allowed_rule_families
            if self.allowed_rule_families
            else self.scenario.allowed_rule_families
        )
        if not self.relations:
            return base
        encounter_families = {f"encounter.{rel.kind}" for rel in self.relations}
        return tuple(sorted(set(base) | encounter_families))

    def rule_families_for_segment(
        self,
        start_phase: str,
        end_phase: str,
    ) -> tuple[str, ...]:
        """Return the exercise-local active families for one concrete segment."""

        return self.segment_rule_families.get(f"{start_phase}:{end_phase}", tuple())

    def initial_state(self) -> State:
        """Build the initial scoped state from exercise givens."""

        return State(quantities=dict(self.givens))
