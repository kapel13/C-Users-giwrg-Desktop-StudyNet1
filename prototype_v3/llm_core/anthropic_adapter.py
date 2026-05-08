"""Anthropic implementation of LLMAdapter.

Per ARCHITECTURE.md §"llm_core/" + §RQ-8 + plan-deviations PR-04
(Anthropic-first; OpenAI deferred to v3.x).

Structured-output mechanism: Anthropic does NOT have a Pydantic-native
`response_format` argument like OpenAI's `client.beta.chat.completions.parse`.
The canonical pattern is **tool-use**: define a synthetic tool whose
`input_schema` is the Pydantic model's JSON schema, force the model to
call it via `tool_choice={"type": "tool", "name": ...}`, then read the
tool's `input` argument from the response and validate it as the Pydantic
model. Round-trip is deterministic and equivalent to OpenAI's parse.

Retry policy (Reading B per plan-deviations):
  4 attempts total (initial + 3 retries) with exponential backoff
  delays [1.0, 2.0, 4.0] seconds applied IN ORDER between attempts.
  Retryable: status_code ∈ {429, 500, 502, 503, 504}.
  Non-retryable (any other status_code, or any exception without
  `status_code`): propagates immediately. Total worst-case wait on
  persistent failure: 1+2+4 = 7 seconds.

Refusal handling: if `stop_reason == "refusal"` or no tool_use block in
the response, raise `ValueError` with the refusal/explanation text.

Test injection: `client` and `sleep_fn` are constructor parameters so
tests can inject mocks/no-ops. Production path uses `anthropic.Anthropic`
and `time.sleep` defaults.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel


@dataclass
class UsageStats:
    """Per-call or cumulative usage stats — observability side-channel.

    Per PR-21 + approved spot-check 2026-05-02: exposed as adapter instance
    attributes (`last_call_usage`, `cumulative_usage`) so Streamlit/CLI can
    show cache hit rate + cost without polluting the application DTO
    contract (ARCH:3226 — no provider internals in DTOs).
    """

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_create_tokens: int = 0

    def add(self, other: UsageStats) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_create_tokens += other.cache_create_tokens

    @property
    def cache_hit_rate(self) -> float:
        """Cache reads / (reads + writes). 0.0 when no cache activity."""
        total = self.cache_read_tokens + self.cache_create_tokens
        if total == 0:
            return 0.0
        return self.cache_read_tokens / total


# Default model per plan-deviations PR-04 (Anthropic-first).
_DEFAULT_MODEL = "claude-opus-4-7"

# Tool name used for the synthetic structured-output tool. The exact
# string is internal — callers don't see it.
_EXTRACT_TOOL_NAME = "extract"

# Retry configuration per plan-deviations PR-04 Reading B.
_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
_BACKOFF_DELAYS = (1.0, 2.0, 4.0)  # seconds; one entry per retry between attempts
_MAX_ATTEMPTS = 1 + len(_BACKOFF_DELAYS)  # initial + N retries = 4 total

# Default max_tokens for the tool-use response. Conservative for the
# `ParsedExercise` extraction (~500-1800 output tokens per §RQ-8 budget).
_DEFAULT_MAX_TOKENS = 4096


class AnthropicAdapter:
    """Anthropic Claude adapter implementing LLMAdapter via tool-use."""

    def __init__(
        self,
        api_key: str,
        model: str = _DEFAULT_MODEL,
        *,
        client: Any = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_tokens: int = _DEFAULT_MAX_TOKENS,
        enable_cache: bool = False,
    ) -> None:
        if not api_key:
            raise ValueError("AnthropicAdapter requires a non-empty api_key")
        self._model = model
        self._sleep = sleep_fn
        self._max_tokens = max_tokens
        self.enable_cache = enable_cache
        self.last_call_usage: UsageStats | None = None
        self.cumulative_usage: UsageStats = UsageStats()
        if client is None:
            # Lazy import so the test path with `client=` injection doesn't
            # require `anthropic` to be installed at test time.
            import anthropic

            client = anthropic.Anthropic(api_key=api_key)
        self._client = client

    def reset_usage(self) -> None:
        """Zero both `last_call_usage` and `cumulative_usage` (e.g., new session)."""
        self.last_call_usage = None
        self.cumulative_usage = UsageStats()

    # ------------------------------------------------------------------
    # Public API — LLMAdapter Protocol
    # ------------------------------------------------------------------
    def parse_structured(
        self,
        messages: list[dict],
        response_format: type[BaseModel],
    ) -> BaseModel:
        """Send messages and return a parsed `response_format` instance."""
        tool = self._build_tool(response_format)
        outgoing = self._mark_system_for_caching(messages) if self.enable_cache else messages
        response = self._call_with_retry(messages=outgoing, tool=tool)
        self._record_usage(response)
        return self._extract_pydantic(response, response_format)

    @staticmethod
    def _mark_system_for_caching(messages: list[dict]) -> list[dict]:
        """Wrap the system message text in a `cache_control={"type":"ephemeral"}` block.

        Anthropic prompt caching: 5-min TTL ephemeral cache on the first
        cache_control marker in a message list. Only the system message is
        wrapped — user/assistant messages stay strings (their content varies
        per call, no cache benefit).
        """
        new_messages: list[dict] = []
        for msg in messages:
            if msg.get("role") == "system" and isinstance(msg.get("content"), str):
                new_messages.append(
                    {
                        "role": "system",
                        "content": [
                            {
                                "type": "text",
                                "text": msg["content"],
                                "cache_control": {"type": "ephemeral"},
                            }
                        ],
                    }
                )
            else:
                new_messages.append(msg)
        return new_messages

    def _record_usage(self, response: Any) -> None:
        """Capture `response.usage` into `last_call_usage` + `cumulative_usage`."""
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        stats = UsageStats(
            input_tokens=getattr(usage, "input_tokens", 0) or 0,
            output_tokens=getattr(usage, "output_tokens", 0) or 0,
            cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
            cache_create_tokens=getattr(usage, "cache_creation_input_tokens", 0) or 0,
        )
        self.last_call_usage = stats
        self.cumulative_usage.add(stats)

    # ------------------------------------------------------------------
    # Tool construction
    # ------------------------------------------------------------------
    @staticmethod
    def _build_tool(response_format: type[BaseModel]) -> dict[str, Any]:
        """Build the synthetic Anthropic tool definition from a Pydantic model."""
        return {
            "name": _EXTRACT_TOOL_NAME,
            "description": (
                f"Extract a structured {response_format.__name__} from the user's request. "
                "Always call this tool with the parsed result."
            ),
            "input_schema": response_format.model_json_schema(),
        }

    # ------------------------------------------------------------------
    # Retry loop
    # ------------------------------------------------------------------
    @staticmethod
    def _split_system(messages: list[dict]) -> tuple[Any, list[dict]]:
        """Anthropic Messages API requires `system` as a TOP-LEVEL parameter,
        not as a `role: system` entry in messages. Extract any leading
        `role: system` entries into the `system=` value and return the
        remaining messages list.

        Returns (system_value, remaining_messages):
          - system_value: str (single block) or list[dict] (cache_control case)
            or `None` if no system message was present.
          - remaining_messages: messages with system entries removed.
        """
        system_msgs = [msg for msg in messages if msg.get("role") == "system"]
        # PR-C1 invariant: callers MUST construct at most one `role: system`
        # entry. Anthropic's API supports a single top-level `system` value
        # (string OR list of blocks for cache_control). Accumulating across
        # multiple `role: system` entries silently mixes shapes (e.g., one
        # str + one list) — the resulting payload is still accepted by the
        # API but the cache-control markers from the second-and-later
        # blocks may collide with the first message's plain text. This
        # assertion catches the prompt-builder bug at construction time.
        if len(system_msgs) > 1:
            raise ValueError(
                f"Multiple `role: system` messages ({len(system_msgs)}) — "
                "Anthropic API expects at most one. Concatenate the system "
                "content into a single message (use list-of-blocks for "
                "cache_control segments) before calling parse_structured."
            )

        system_blocks: list[Any] = []
        remaining: list[dict] = []
        for msg in messages:
            if msg.get("role") == "system":
                content = msg.get("content")
                if isinstance(content, list):
                    system_blocks.extend(content)
                elif isinstance(content, str):
                    system_blocks.append(content)
            else:
                remaining.append(msg)
        if not system_blocks:
            return None, remaining
        # If only one string block, pass as plain string. Otherwise pass as list
        # (preserves cache_control markers that the caller injected).
        if len(system_blocks) == 1 and isinstance(system_blocks[0], str):
            return system_blocks[0], remaining
        return system_blocks, remaining

    def _call_with_retry(self, *, messages: list[dict], tool: dict[str, Any]) -> Any:
        """Call client.messages.create with retry on transient failures."""
        system_value, remaining_messages = self._split_system(messages)
        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": self._max_tokens,
            "messages": remaining_messages,
            "tools": [tool],
            "tool_choice": {"type": "tool", "name": _EXTRACT_TOOL_NAME},
        }
        if system_value is not None:
            kwargs["system"] = system_value
        last_exc: Exception | None = None
        for attempt_idx in range(_MAX_ATTEMPTS):
            try:
                return self._client.messages.create(**kwargs)
            except Exception as exc:
                if not self._is_retryable(exc):
                    raise
                last_exc = exc
                if attempt_idx < _MAX_ATTEMPTS - 1:
                    self._sleep(_BACKOFF_DELAYS[attempt_idx])
        # All attempts exhausted with retryable failures
        assert last_exc is not None  # invariant: loop sets last_exc on every failure
        raise last_exc

    @staticmethod
    def _is_retryable(exc: BaseException) -> bool:
        """Retryable iff exc has `status_code` in the retryable set."""
        status = getattr(exc, "status_code", None)
        return isinstance(status, int) and status in _RETRYABLE_STATUS_CODES

    # ------------------------------------------------------------------
    # Response parsing
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_pydantic(
        response: Any,
        response_format: type[BaseModel],
    ) -> BaseModel:
        """Extract the tool_use input dict and validate it as the Pydantic model."""
        if getattr(response, "stop_reason", None) == "refusal":
            text = AnthropicAdapter._extract_text(response)
            raise ValueError(f"LLM refused the request: {text or '(no text provided)'}")

        content = getattr(response, "content", None) or []
        for block in content:
            if (
                getattr(block, "type", None) == "tool_use"
                and getattr(block, "name", None) == _EXTRACT_TOOL_NAME
            ):
                tool_input = getattr(block, "input", None)
                if not isinstance(tool_input, dict):
                    raise ValueError(f"tool_use block missing 'input' dict (got {type(tool_input).__name__})")
                return response_format.model_validate(tool_input)

        # No tool_use block found — surface the text content if any
        text = AnthropicAdapter._extract_text(response)
        raise ValueError(
            "Anthropic response contained no tool_use block for "
            f"{_EXTRACT_TOOL_NAME!r}; got text: {text or '(empty)'}"
        )

    @staticmethod
    def _extract_text(response: Any) -> str:
        """Concatenate any text-block content from a response (for error messages)."""
        content = getattr(response, "content", None) or []
        parts = [getattr(block, "text", "") for block in content if getattr(block, "type", None) == "text"]
        return " ".join(p for p in parts if p)
