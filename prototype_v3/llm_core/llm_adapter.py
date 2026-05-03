"""Provider-agnostic LLM adapter Protocol.

Per ARCHITECTURE.md §"llm_core/" + §RQ-8.

Every LLM backend (Anthropic Claude — current production target;
OpenAI / Gemini deferred) implements this Protocol structurally — no
nominal subclassing required. The caller (`prompt_builder`,
`ingest_statement`) only ever sees `LLMAdapter`; the concrete adapter
is wired by `bootstrap/container.py` based on
`BootstrapSettings.llm_provider`.

Contract:
  parse_structured(messages, response_format) -> BaseModel

Inputs:
  messages         — list[dict] in OpenAI-shaped chat format
                     ({"role": ..., "content": ...}). Provider-specific
                     adapters translate this shape internally if their
                     SDK uses a different convention.
  response_format  — Pydantic model class. Adapter ensures the LLM's
                     output is parsed into an instance of this class.

Output:
  BaseModel        — an instance of `response_format`. Validation is
                     the adapter's responsibility (raises if the LLM
                     returns malformed data).

Adapter responsibilities:
  - Model selection (passed at construction, NOT per-call).
  - API key management.
  - Retry/backoff on transient errors (HTTP 429 / 5xx).
  - Structured-output mechanism translation (Anthropic uses tool-use,
    OpenAI uses chat.completions.parse, Gemini uses function calling —
    callers don't care).
  - Refusal handling (raise ValueError with refusal text).

Caller responsibilities:
  - Build a valid `messages` list.
  - Define a Pydantic model for the expected output shape.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel


class LLMProviderError(Exception):
    """Baseline exception for LLM-provider transport failures.

    Per ARCHITECTURE.md §"Application layer — ingestion orchestrators":
    every concrete adapter (Anthropic, OpenAI, Gemini) raises this in
    place of provider-specific exceptions. The live orchestrator
    `generate_paths_from_live_statement` catches `LLMProviderError`,
    `httpx.HTTPError`, and `asyncio.TimeoutError` — programmer errors
    bubble up.
    """


@runtime_checkable
class LLMAdapter(Protocol):
    """Provider-agnostic LLM interface."""

    def parse_structured(
        self,
        messages: list[dict],
        response_format: type[BaseModel],
    ) -> BaseModel:
        """Send messages to the LLM and return a parsed Pydantic model instance."""
        ...  # pragma: no cover — Protocol body is not invoked at runtime
