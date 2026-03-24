"""Focused tests for the optional student-side LLM fallback recognizer."""

from __future__ import annotations

from dataclasses import dataclass

import prototype_v2.student_input_parser.engine.parsed_step_builder as parsed_step_builder_module
from prototype_v2.exercise.fixtures.physics_kinematics_1d import (
    find_dx_via_direct_displacement,
)
from prototype_v2.path_discovery.engine.discovery_engine import discover_paths
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.student_input_parser.engine.openai_student_surface_fallback import (
    OpenAIStudentSurfaceFallbackAdapter,
    StudentSurfaceFallbackError,
    get_live_student_surface_fallback_adapter,
)
from prototype_v2.student_input_parser.engine.parsed_step_builder import (
    parse_submission_to_physics_steps,
)
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)
from prototype_v2.subject_modules.physics.domain.skill_rules import (
    kinematics_1d_const_accel_rules,
)


@dataclass
class _FakeResponse:
    output_text: str


class _FakeResponsesClient:
    def __init__(self, response_text: str) -> None:
        self.calls: list[dict[str, object]] = []
        self._response_text = response_text

    def create(self, **kwargs: object) -> _FakeResponse:
        self.calls.append(kwargs)
        return _FakeResponse(output_text=self._response_text)


class _FakeOpenAIClient:
    def __init__(self, response_text: str) -> None:
        self.responses = _FakeResponsesClient(response_text)


class _FakeStudentFallbackAdapter:
    def __init__(self, mapping: dict[str, str]) -> None:
        self.mapping = mapping
        self.calls: list[tuple[str, str, bool]] = []

    def suggest_surface(
        self,
        step_text: str,
        context: ExerciseContext,
        *,
        allow_scalar_vertical_aliases: bool,
    ) -> str:
        self.calls.append((step_text, context.scenario_id, allow_scalar_vertical_aliases))
        return self.mapping.get(step_text, "")


class _FailingStudentFallbackAdapter:
    def suggest_surface(
        self,
        step_text: str,
        context: ExerciseContext,
        *,
        allow_scalar_vertical_aliases: bool,
    ) -> str:
        raise StudentSurfaceFallbackError("provider failure")


def test_student_fallback_adapter_requires_explicit_enable(monkeypatch):
    monkeypatch.setenv("OPENAI_STUDENT_FALLBACK_API_KEY", "student-key")

    adapter = get_live_student_surface_fallback_adapter(enabled=False)

    assert adapter is None


def test_student_fallback_adapter_does_not_reuse_teacher_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "teacher-key")
    monkeypatch.delenv("OPENAI_STUDENT_FALLBACK_API_KEY", raising=False)

    adapter = get_live_student_surface_fallback_adapter(enabled=True)

    assert adapter is None


def test_student_fallback_adapter_uses_responses_api_json_schema_contract():
    client = _FakeOpenAIClient(
        '{"recognized":true,"surface_text":"dx = vx0*t + 0.5*ax*t^2"}'
    )
    adapter = OpenAIStudentSurfaceFallbackAdapter(client=client, model="gpt-5-mini")
    context = ExerciseContext(
        scenario_id="kinematics_1d_const_accel",
        body_count=1,
        phase_count=2,
    )

    surface_text = adapter.suggest_surface(
        "x = v0*t + 0.5*a*t^2",
        context,
        allow_scalar_vertical_aliases=False,
    )

    assert surface_text == "dx = vx0*t + 0.5*ax*t^2"
    assert len(client.responses.calls) == 1
    call = client.responses.calls[0]
    assert call["model"] == "gpt-5-mini"
    assert call["store"] is False
    assert "Current scenario_id: kinematics_1d_const_accel" in str(call["input"])
    text = call["text"]
    assert isinstance(text, dict)
    assert text["format"]["type"] == "json_schema"
    assert text["format"]["name"] == "student_surface_fallback"
    assert text["format"]["strict"] is True


def test_parsed_step_builder_marks_llm_fallback_recognition_mode(monkeypatch):
    context = ExerciseContext(
        scenario_id="kinematics_1d_const_accel",
        body_count=1,
        phase_count=2,
    )
    adapter = _FakeStudentFallbackAdapter(
        {"x = v0*t + 0.5*a*t^2": "dx = vx0*t + 0.5*ax*t^2"}
    )
    monkeypatch.setattr(
        parsed_step_builder_module,
        "get_live_student_surface_fallback_adapter",
        lambda *, enabled=False: adapter if enabled else None,
    )

    parsed_steps = parse_submission_to_physics_steps(
        "x = v0*t + 0.5*a*t^2",
        context,
        enable_llm_fallback=True,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is True
    assert parsed_steps[0].recognition_mode == "llm_fallback"
    assert parsed_steps[0].interpreted_text == "dx=vx0*t+0.5*ax*t^2"
    assert parsed_steps[0].surface_id == "surface_kin_disp_update_x"
    assert parsed_steps[0].variant_id == "kin_disp_x_solve_dx_p0_p1"
    assert adapter.calls == [("x = v0*t + 0.5*a*t^2", "kinematics_1d_const_accel", False)]


def test_parsed_step_builder_keeps_fallback_disabled_without_explicit_opt_in(monkeypatch):
    context = ExerciseContext(
        scenario_id="kinematics_1d_const_accel",
        body_count=1,
        phase_count=2,
    )
    adapter = _FakeStudentFallbackAdapter(
        {"x = v0*t + 0.5*a*t^2": "dx = vx0*t + 0.5*ax*t^2"}
    )
    monkeypatch.setattr(
        parsed_step_builder_module,
        "get_live_student_surface_fallback_adapter",
        lambda *, enabled=False: adapter if enabled else None,
    )

    parsed_steps = parse_submission_to_physics_steps(
        "x = v0*t + 0.5*a*t^2",
        context,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False
    assert parsed_steps[0].recognition_mode == ""
    assert parsed_steps[0].recognition_issue_code == ""
    assert adapter.calls == []


def test_parsed_step_builder_marks_provider_failures_without_hiding_them(monkeypatch):
    context = ExerciseContext(
        scenario_id="kinematics_1d_const_accel",
        body_count=1,
        phase_count=2,
    )
    monkeypatch.setattr(
        parsed_step_builder_module,
        "get_live_student_surface_fallback_adapter",
        lambda *, enabled=False: _FailingStudentFallbackAdapter() if enabled else None,
    )

    parsed_steps = parse_submission_to_physics_steps(
        "x = v0*t + 0.5*a*t^2",
        context,
        enable_llm_fallback=True,
    )

    assert len(parsed_steps) == 1
    assert parsed_steps[0].recognized is False
    assert parsed_steps[0].recognition_mode == ""
    assert parsed_steps[0].recognition_issue_code == "llm_fallback_provider_failure"


def test_evaluate_submission_exposes_llm_fallback_mode_for_exact_match(monkeypatch):
    path_tree = discover_paths(
        find_dx_via_direct_displacement,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(
        scenario_id="kinematics_1d_const_accel",
        body_count=1,
        phase_count=2,
    )
    adapter = _FakeStudentFallbackAdapter(
        {"x = v0*t + 0.5*a*t^2": "dx = vx0*t + 0.5*ax*t^2"}
    )
    monkeypatch.setattr(
        parsed_step_builder_module,
        "get_live_student_surface_fallback_adapter",
        lambda *, enabled=False: adapter if enabled else None,
    )

    feedback = evaluate_submission(
        "x = v0*t + 0.5*a*t^2",
        context,
        path_tree,
        enable_llm_fallback=True,
    )

    assert feedback.matched is True
    assert feedback.match_kind == "exact"
    assert feedback.outcome_code == "correct_complete"
    assert feedback.line_feedback[0].recognition_mode == "llm_fallback"
    assert feedback.line_feedback[0].recognition_issue_code == ""
    assert feedback.line_feedback[0].interpreted_text == "dx=vx0*t+0.5*ax*t^2"


def test_evaluate_submission_exposes_fallback_provider_failures(monkeypatch):
    path_tree = discover_paths(
        find_dx_via_direct_displacement,
        kinematics_1d_const_accel_rules(),
    )
    context = ExerciseContext(
        scenario_id="kinematics_1d_const_accel",
        body_count=1,
        phase_count=2,
    )
    monkeypatch.setattr(
        parsed_step_builder_module,
        "get_live_student_surface_fallback_adapter",
        lambda *, enabled=False: _FailingStudentFallbackAdapter() if enabled else None,
    )

    feedback = evaluate_submission(
        "x = v0*t + 0.5*a*t^2",
        context,
        path_tree,
        enable_llm_fallback=True,
    )

    assert feedback.matched is False
    assert feedback.match_kind == "unrecognized"
    assert feedback.outcome_code == "contains_unrecognized"
    assert feedback.line_feedback[0].recognition_issue_code == "llm_fallback_provider_failure"
