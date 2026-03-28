"""Tests for the live OpenAI-backed teacher statement adapter and flow."""

from __future__ import annotations

from dataclasses import dataclass

from prototype_v2.llm_ingestion.application.use_cases.generate_teacher_paths_from_live_statement import (
    generate_teacher_paths_from_live_statement,
)
from prototype_v2.llm_ingestion.engine.openai_statement_extraction_adapter import (
    OpenAIStatementExtractionAdapter,
)
from prototype_v2.path_discovery.application.dto import TeacherPathGenerationOutcomeCode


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


class _FailingAdapter:
    def extract_payload(self, statement_text: str) -> str:
        raise RuntimeError("provider unavailable")


class _RecordingAdapter:
    def __init__(self, payload: str) -> None:
        self.payload = payload
        self.calls: list[tuple[str, bool]] = []

    def extract_payload_with_options(
        self,
        statement_text: str,
        *,
        restrict_to_registered_scenarios: bool,
    ) -> str:
        self.calls.append((statement_text, restrict_to_registered_scenarios))
        return self.payload


class _SequencedRecordingAdapter:
    def __init__(self, payload_by_restriction: dict[bool, str]) -> None:
        self.payload_by_restriction = payload_by_restriction
        self.calls: list[tuple[str, bool]] = []

    def extract_payload_with_options(
        self,
        statement_text: str,
        *,
        restrict_to_registered_scenarios: bool,
    ) -> str:
        self.calls.append((statement_text, restrict_to_registered_scenarios))
        return self.payload_by_restriction[restrict_to_registered_scenarios]


def test_openai_statement_extraction_adapter_uses_responses_api_json_schema_contract():
    client = _FakeOpenAIClient(
        '{"scenario_id":"horizontal_launch","body_count":1,'
        '"phase_events":[{"phase_id":"p0","event":"launch"},{"phase_id":"p1","event":"impact"}],'
        '"regime_segments":[{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
        '"givens":[{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
        '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
        '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""}}'
    )
    adapter = OpenAIStatementExtractionAdapter(client=client, model="gpt-5-mini")

    payload = adapter.extract_payload("Horizontal launch from 20 m with g = 10 m/s^2.")

    assert '"scenario_id":"horizontal_launch"' in payload
    assert len(client.responses.calls) == 1
    call = client.responses.calls[0]
    assert call["model"] == "gpt-5-mini"
    assert call["store"] is False
    assert "return JSON only" in str(call["input"])
    text = call["text"]
    assert isinstance(text, dict)
    assert text["format"]["type"] == "json_schema"
    assert text["format"]["name"] == "teacher_statement_extraction"
    assert text["format"]["strict"] is True
    given_schema = text["format"]["schema"]["properties"]["givens"]["items"]
    assert given_schema["required"] == [
        "symbol",
        "scope_kind",
        "phase",
        "from_phase",
        "to_phase",
        "body",
        "value",
        "unit",
    ]
    assert given_schema["properties"]["value"]["type"] == ["number", "null"]
    assert given_schema["properties"]["scope_kind"]["type"] == "string"
    assert "interactions" in text["format"]["schema"]["properties"]
    interaction_schema = text["format"]["schema"]["properties"]["interactions"]
    assert interaction_schema["type"] == "array"
    assert interaction_schema["items"]["required"] == ["type", "phase", "bodies", "axes"]


def test_openai_statement_extraction_adapter_can_disable_registered_scenario_limitation():
    client = _FakeOpenAIClient(
        '{"scenario_id":"custom_motion","body_count":1,"phase_events":[],"regime_segments":[],"givens":[],'
        '"goal":{"symbol":"","scope_kind":"","phase":"","from_phase":"","to_phase":"","body":null,"value":null,"unit":""}}'
    )
    adapter = OpenAIStatementExtractionAdapter(client=client, model="gpt-5-mini")

    adapter.extract_payload_with_options(
        "A custom teacher statement.",
        restrict_to_registered_scenarios=False,
    )

    call = client.responses.calls[0]
    assert "Registered scenario ids:" not in str(call["input"])
    assert "short descriptive scenario hint" in str(call["input"])


def test_generate_teacher_paths_from_live_statement_returns_ready_flow_with_fake_client():
    client = _FakeOpenAIClient(
        '{"scenario_id":"horizontal_launch","body_count":1,'
        '"phase_events":[{"phase_id":"p0","event":"launch"},{"phase_id":"p1","event":"impact"}],'
        '"regime_segments":[{"from_phase":"p0","to_phase":"p1","tags":["free_flight","constant_acceleration"]}],'
        '"givens":[{"symbol":"y0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":20,"unit":"m"},'
        '{"symbol":"g","scope_kind":"global","phase":"","from_phase":"","to_phase":"","body":null,"value":10,"unit":"m/s^2"}],'
        '"goal":{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""}}'
    )

    result = generate_teacher_paths_from_live_statement(
        "Horizontal launch from 20 m with g = 10 m/s^2; find the impact time.",
        client=client,
        model="gpt-5-mini",
    )

    assert result.contract_version == "teacher_statement_path_flow.v1"
    assert result.outcome_code == "ready"
    assert result.path_generation_executed is True
    assert result.is_usable is True
    assert result.requires_review is False
    assert result.ingestion.outcome_code == "usable"
    assert result.ingestion.path_preparation.has_prepared_exercise is True
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.READY
    assert result.teacher_paths.has_paths is True


def test_generate_teacher_paths_from_live_statement_forwards_scenario_limitation_toggle():
    adapter = _RecordingAdapter(
        '{"scenario_id":"mystery_launch","body_count":2,"phase_events":[],"regime_segments":[],"givens":[],'
        '"goal":{"symbol":"","scope_kind":"","phase":"","from_phase":"","to_phase":"","body":null,"value":null,"unit":""}}'
    )

    result = generate_teacher_paths_from_live_statement(
        "A teacher statement outside the current registry.",
        adapter=adapter,
        restrict_to_registered_scenarios=False,
    )

    assert adapter.calls == [("A teacher statement outside the current registry.", False)]
    assert result.outcome_code == "fallback"
    assert result.path_generation_executed is False


def test_generate_teacher_paths_from_live_statement_retries_without_scenario_limitation_after_strict_fallback():
    strict_payload = (
        '{"scenario_id":"mystery_motion","body_count":1,"phase_events":[],"regime_segments":[],'
        '"givens":[{"symbol":"v0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":0,"unit":"m/s"}],'
        '"goal":{"symbol":"dx","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""},'
        '"interactions":[]}'
    )
    relaxed_payload = (
        '{"scenario_id":"","body_count":1,'
        '"phase_events":[{"phase_id":"p0","event":"launch"},{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":[{"from_phase":"p0","to_phase":"p1","tags":["constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"v0","scope_kind":"state","phase":"p0","from_phase":"","to_phase":"","body":1,"value":0,"unit":"m/s"},'
        '{"symbol":"a","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":5,"unit":"m/s^2"},'
        '{"symbol":"dt","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":10,"unit":"s"}],'
        '"goal":{"symbol":"dx","scope_kind":"segment","phase":"","from_phase":"p0","to_phase":"p1","body":1,"value":null,"unit":""},'
        '"interactions":[]}'
    )
    adapter = _SequencedRecordingAdapter({
        True: strict_payload,
        False: relaxed_payload,
    })

    result = generate_teacher_paths_from_live_statement(
        "A body starts from rest and accelerates at 5 m/s^2 for 10 s. Find the displacement.",
        adapter=adapter,
        max_paths=3000,
    )

    assert adapter.calls == [
        ("A body starts from rest and accelerates at 5 m/s^2 for 10 s. Find the displacement.", True),
        ("A body starts from rest and accelerates at 5 m/s^2 for 10 s. Find the displacement.", False),
    ]
    assert result.outcome_code in {"ready", "weak"}
    assert result.path_generation_executed is True
    assert result.ingestion.path_preparation.prepared_exercise is not None


def test_generate_teacher_paths_from_live_statement_returns_guarded_result_on_provider_failure():
    result = generate_teacher_paths_from_live_statement(
        "Any statement.",
        adapter=_FailingAdapter(),
    )

    assert result.outcome_code == "guarded"
    assert result.path_generation_executed is False
    assert result.is_usable is False
    assert result.requires_review is True
    assert result.ingestion.outcome_code == "guarded"
    assert result.teacher_paths.outcome_code is TeacherPathGenerationOutcomeCode.GUARDED
    assert tuple(issue.code for issue in result.ingestion.issues) == ("llm_provider_failure",)
