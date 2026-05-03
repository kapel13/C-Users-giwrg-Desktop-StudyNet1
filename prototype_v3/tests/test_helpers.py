"""Shared test helpers — currently the stub LLM adapter for retry tests.

`RetryingStubLLMAdapter` is the canonical pattern for ingest_statement
retry-escalation tests (PR-19): a queue of pre-canned responses, popped
in order on each `parse_structured` call. Tests assemble the response
queue to drive the orchestrator down a specific retry path.

Disambiguation Step 1 (CoT) vs Step 2 (extraction):
  - The Protocol signature is `parse_structured(messages, response_format)`
    — no stage tag. The stub distinguishes by the `response_format`
    Pydantic class:
      - `CotReasoningModel` → Step 1 call
      - `ParsedExercise`    → Step 2 call
  - Tests build the response queue knowing the expected order
    (per RQ-16: Step 1 → Step 2 [→ Step 2 retry] [→ Step 1 re-run → Step 2]).

Per pr-details PR-19 §"Acceptance criteria — Stub LLM adapter contract":
  «pick one [introspection or counter] and document in the test_helpers
  docstring». We pick the per-instance call counter via FIFO queue —
  simpler and order-deterministic.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel


class StubLLMExhausted(RuntimeError):
    """The response queue ran out before all expected calls completed."""


class RetryingStubLLMAdapter:
    """Queue-based stub for `LLMAdapter.parse_structured`.

    Each call pops one pre-canned response. The response can be:
      - A Pydantic model instance — returned to the caller.
      - An Exception instance — raised when the call happens (simulates
        Stage 1 unrecoverable failure or provider error).

    The stub records every call's `(messages, response_format)` tuple
    on `self.calls` for inspection. Test assertions iterate `calls` to
    verify message shape (e.g. structural_feedback present on the Step 1
    re-run prompt) and call count.
    """

    def __init__(self, responses: Iterable[BaseModel | Exception]) -> None:
        self._queue: list[BaseModel | Exception] = list(responses)
        self.calls: list[tuple[list[dict[str, str]], type[BaseModel]]] = []

    def parse_structured(
        self,
        messages: list[dict[str, str]],
        response_format: type[BaseModel],
    ) -> BaseModel:
        self.calls.append((messages, response_format))
        if not self._queue:
            raise StubLLMExhausted(
                f"Stub exhausted on call {len(self.calls)} "
                f"(response_format={response_format.__name__}). "
                "Add more responses to the queue."
            )
        next_response = self._queue.pop(0)
        if isinstance(next_response, Exception):
            raise next_response
        return next_response

    @property
    def call_count(self) -> int:
        return len(self.calls)

    def calls_by_format(self, response_format: type[BaseModel]) -> list[Any]:
        """Filter `self.calls` by the response_format class."""
        return [c for c in self.calls if c[1] is response_format]


__all__ = ["RetryingStubLLMAdapter", "StubLLMExhausted"]
