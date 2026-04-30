"""Tests for AnthropicAdapter — structured-output via tool-use + retry/backoff.

PR-04 acceptance criteria mapped:
  - Happy path: monkeypatched anthropic client returns parsed Pydantic model
  - Backoff on 429: retry succeeds on second attempt
  - Backoff on 5xx: retry succeeds
  - Final failure after all retries: raises clean APIStatusError
  - Non-retryable error (4xx other than 429): propagates immediately
  - Refusal / missing tool_use: raises ValueError with refusal text

Per ARCHITECTURE.md §"llm_core/" + §RQ-8 + plan-deviations PR-04
(Anthropic-first, Reading B = 4 attempts).

Test-time injection: AnthropicAdapter accepts `client` and `sleep_fn`
constructor params so tests pass mock objects without network calls.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest
from pydantic import BaseModel

from prototype_v3.llm_core import AnthropicAdapter


# ----------------------------------------------------------------------
# Fixtures — synthetic Pydantic model + mock anthropic client
# ----------------------------------------------------------------------
class _Answer(BaseModel):
    body_count: int
    summary: str


@dataclass
class _MockToolUseBlock:
    """Mimics anthropic.types.ToolUseBlock."""

    name: str
    input: dict[str, Any]
    type: str = "tool_use"


@dataclass
class _MockTextBlock:
    """Mimics anthropic.types.TextBlock (used for refusal / non-tool replies)."""

    text: str
    type: str = "text"


@dataclass
class _MockMessage:
    """Mimics anthropic.types.Message."""

    content: list[Any] = field(default_factory=list)
    stop_reason: str = "tool_use"


class _MockAPIStatusError(Exception):
    """Stand-in for anthropic.APIStatusError. The real class is imported
    from `anthropic`; we replicate the surface needed by the adapter:
    a `status_code` attribute. The adapter's retry loop should treat any
    Exception subclass with `status_code` as a candidate (and only retry
    on the configured set)."""

    def __init__(self, status_code: int, message: str = "synthetic api error") -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class _MockClient:
    """Mock for `anthropic.Anthropic` — exposes `.messages.create(...)`."""

    responses: list[Any] = field(default_factory=list)
    """Sequential responses to return. Each entry is either:
       - a _MockMessage (returned)
       - a _MockAPIStatusError instance (raised)
       - any other Exception (raised)"""

    call_log: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Expose the .messages.create attribute path
        self.messages = _MockMessages(parent=self)


@dataclass
class _MockMessages:
    parent: _MockClient

    def create(self, **kwargs: Any) -> _MockMessage:
        self.parent.call_log.append(kwargs)
        if not self.parent.responses:
            raise RuntimeError("mock client exhausted")
        item = self.parent.responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def _make_adapter(
    client: _MockClient,
    *,
    sleep_fn: Callable[[float], None] = lambda _: None,
    model: str = "claude-opus-4-7",
) -> AnthropicAdapter:
    return AnthropicAdapter(
        api_key="test-key",
        model=model,
        client=client,
        sleep_fn=sleep_fn,
    )


# ----------------------------------------------------------------------
# Happy path
# ----------------------------------------------------------------------
class TestHappyPath:
    def test_parse_structured_returns_pydantic_model(self) -> None:
        client = _MockClient(
            responses=[
                _MockMessage(
                    content=[
                        _MockToolUseBlock(name="extract", input={"body_count": 1, "summary": "ok"})
                    ],
                    stop_reason="tool_use",
                )
            ]
        )
        adapter = _make_adapter(client)
        result = adapter.parse_structured(
            messages=[{"role": "user", "content": "test"}],
            response_format=_Answer,
        )
        assert isinstance(result, _Answer)
        assert result.body_count == 1
        assert result.summary == "ok"

    def test_call_passes_messages_and_tool_to_client(self) -> None:
        client = _MockClient(
            responses=[
                _MockMessage(
                    content=[_MockToolUseBlock(name="extract", input={"body_count": 0, "summary": ""})],
                    stop_reason="tool_use",
                )
            ]
        )
        adapter = _make_adapter(client)
        adapter.parse_structured(
            messages=[{"role": "user", "content": "hi"}],
            response_format=_Answer,
        )
        assert len(client.call_log) == 1
        call = client.call_log[0]
        assert call["model"] == "claude-opus-4-7"
        # Messages forwarded
        assert call["messages"] == [{"role": "user", "content": "hi"}]
        # Tool definition derived from Pydantic schema
        assert "tools" in call
        assert len(call["tools"]) == 1
        tool = call["tools"][0]
        assert tool["name"] == "extract"
        # input_schema is the Pydantic JSON schema
        assert tool["input_schema"] == _Answer.model_json_schema()
        # Forces tool use
        assert call["tool_choice"] == {"type": "tool", "name": "extract"}

    def test_model_default_is_opus_4_7(self) -> None:
        # Confirms the constructor default model per RQ-8 update
        client = _MockClient(
            responses=[
                _MockMessage(
                    content=[_MockToolUseBlock(name="extract", input={"body_count": 0, "summary": ""})],
                    stop_reason="tool_use",
                )
            ]
        )
        adapter = AnthropicAdapter(api_key="k", client=client, sleep_fn=lambda _: None)
        adapter.parse_structured(
            messages=[{"role": "user", "content": "x"}],
            response_format=_Answer,
        )
        assert client.call_log[0]["model"] == "claude-opus-4-7"


# ----------------------------------------------------------------------
# Retry / backoff — Reading B: 4 attempts total, backoffs [1.0, 2.0, 4.0]
# ----------------------------------------------------------------------
class TestRetryBackoff:
    def test_retry_on_429_succeeds_on_second_attempt(self) -> None:
        sleep_calls: list[float] = []
        client = _MockClient(
            responses=[
                _MockAPIStatusError(429),
                _MockMessage(
                    content=[_MockToolUseBlock(name="extract", input={"body_count": 1, "summary": "ok"})],
                    stop_reason="tool_use",
                ),
            ]
        )
        adapter = _make_adapter(client, sleep_fn=sleep_calls.append)
        result = adapter.parse_structured(
            messages=[{"role": "user", "content": "x"}],
            response_format=_Answer,
        )
        assert isinstance(result, _Answer)
        assert len(client.call_log) == 2
        # One sleep before retry — first backoff = 1.0s
        assert sleep_calls == [1.0]

    @pytest.mark.parametrize("status", [500, 502, 503, 504])
    def test_retry_on_5xx(self, status: int) -> None:
        client = _MockClient(
            responses=[
                _MockAPIStatusError(status),
                _MockMessage(
                    content=[_MockToolUseBlock(name="extract", input={"body_count": 0, "summary": ""})],
                    stop_reason="tool_use",
                ),
            ]
        )
        adapter = _make_adapter(client)
        result = adapter.parse_structured(
            messages=[{"role": "user", "content": "x"}],
            response_format=_Answer,
        )
        assert isinstance(result, _Answer)

    def test_full_backoff_sequence_on_persistent_failures(self) -> None:
        # 3 failures then success on 4th attempt (final allowed attempt)
        sleep_calls: list[float] = []
        client = _MockClient(
            responses=[
                _MockAPIStatusError(429),
                _MockAPIStatusError(503),
                _MockAPIStatusError(429),
                _MockMessage(
                    content=[_MockToolUseBlock(name="extract", input={"body_count": 0, "summary": ""})],
                    stop_reason="tool_use",
                ),
            ]
        )
        adapter = _make_adapter(client, sleep_fn=sleep_calls.append)
        result = adapter.parse_structured(
            messages=[{"role": "user", "content": "x"}],
            response_format=_Answer,
        )
        assert isinstance(result, _Answer)
        assert len(client.call_log) == 4  # initial + 3 retries
        assert sleep_calls == [1.0, 2.0, 4.0]  # all 3 backoffs used

    def test_all_4_attempts_fail_raises_clean_error(self) -> None:
        client = _MockClient(
            responses=[
                _MockAPIStatusError(503),
                _MockAPIStatusError(503),
                _MockAPIStatusError(503),
                _MockAPIStatusError(503),
            ]
        )
        adapter = _make_adapter(client)
        with pytest.raises(_MockAPIStatusError) as exc_info:
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )
        assert exc_info.value.status_code == 503
        assert len(client.call_log) == 4

    @pytest.mark.parametrize("status", [400, 401, 403, 404, 422, 501])
    def test_non_retryable_propagates_immediately(self, status: int) -> None:
        # Non-retryable status codes (any 4xx except 429, plus 501) propagate
        # without retry. Single attempt only.
        sleep_calls: list[float] = []
        client = _MockClient(responses=[_MockAPIStatusError(status)])
        adapter = _make_adapter(client, sleep_fn=sleep_calls.append)
        with pytest.raises(_MockAPIStatusError):
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )
        assert len(client.call_log) == 1
        assert sleep_calls == []  # no backoff applied

    def test_unrelated_exception_propagates(self) -> None:
        # Exception types without `status_code` propagate without retry
        # — they signal programmer bugs, not transient API failures.
        client = _MockClient(responses=[ValueError("synthetic bug")])
        adapter = _make_adapter(client)
        with pytest.raises(ValueError, match="synthetic bug"):
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )


# ----------------------------------------------------------------------
# Refusal / missing tool_use handling
# ----------------------------------------------------------------------
class TestRefusalHandling:
    def test_refusal_stop_reason_raises_value_error(self) -> None:
        client = _MockClient(
            responses=[
                _MockMessage(
                    content=[_MockTextBlock(text="I cannot comply with that request.")],
                    stop_reason="refusal",
                )
            ]
        )
        adapter = _make_adapter(client)
        with pytest.raises(ValueError, match=r"refused|cannot comply"):
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )

    def test_no_tool_use_block_raises_value_error(self) -> None:
        # Server returned text but no tool_use block — should raise
        client = _MockClient(
            responses=[
                _MockMessage(
                    content=[_MockTextBlock(text="some text but no tool use")],
                    stop_reason="end_turn",
                )
            ]
        )
        adapter = _make_adapter(client)
        with pytest.raises(ValueError, match="tool_use"):
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )

    def test_empty_content_raises_value_error(self) -> None:
        client = _MockClient(
            responses=[_MockMessage(content=[], stop_reason="end_turn")]
        )
        adapter = _make_adapter(client)
        with pytest.raises(ValueError):
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )

    def test_tool_use_block_with_non_dict_input_raises(self) -> None:
        # Defensive: server returns a tool_use block but `input` is not a dict
        # (e.g. None or a string). Adapter must raise a clear ValueError
        # rather than letting Pydantic fail with a confusing schema error.
        client = _MockClient(
            responses=[
                _MockMessage(
                    content=[_MockToolUseBlock(name="extract", input="not a dict")],  # type: ignore[arg-type]
                    stop_reason="tool_use",
                )
            ]
        )
        adapter = _make_adapter(client)
        with pytest.raises(ValueError, match="tool_use block missing 'input' dict"):
            adapter.parse_structured(
                messages=[{"role": "user", "content": "x"}],
                response_format=_Answer,
            )


# ----------------------------------------------------------------------
# API key validation
# ----------------------------------------------------------------------
class TestApiKey:
    def test_empty_api_key_raises(self) -> None:
        with pytest.raises(ValueError, match="api_key"):
            AnthropicAdapter(api_key="", sleep_fn=lambda _: None)

    def test_non_empty_api_key_constructs_with_real_client_path(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # Patch anthropic.Anthropic so we don't make a real client; just confirm
        # the constructor picks up the key when no `client=` injection is given.
        captured: dict[str, str] = {}

        class _FakeAnthropic:
            def __init__(self, *, api_key: str) -> None:
                captured["api_key"] = api_key

        monkeypatch.setattr("anthropic.Anthropic", _FakeAnthropic)
        AnthropicAdapter(api_key="real-key", sleep_fn=lambda _: None)
        assert captured["api_key"] == "real-key"
