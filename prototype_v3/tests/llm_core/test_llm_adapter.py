"""Tests for LLMAdapter Protocol — structural typing only.

PR-04 acceptance criterion (implicit): any class with a matching
`parse_structured(messages, response_format) -> BaseModel` method
satisfies LLMAdapter without nominal subclassing.

Per ARCHITECTURE.md §"llm_core/" — adapter must be provider-agnostic;
the Protocol is the contract every backend implements without inheritance.
"""

from __future__ import annotations

from pydantic import BaseModel

from prototype_v3.llm_core import LLMAdapter


class _DummyModel(BaseModel):
    answer: str


class _MinimalConformingAdapter:
    """A class that structurally satisfies LLMAdapter without inheriting it."""

    def parse_structured(
        self,
        messages: list[dict],
        response_format: type[BaseModel],
    ) -> BaseModel:
        return response_format(answer="42")


class _NonConformingAdapter:
    """A class that does NOT satisfy LLMAdapter (wrong method name)."""

    def parse_unstructured(self, prompt: str) -> str:
        return "not what the protocol expects"


class TestLLMAdapterProtocol:
    def test_minimal_conforming_adapter_passes_isinstance(self) -> None:
        adapter = _MinimalConformingAdapter()
        # Protocol with @runtime_checkable supports isinstance
        assert isinstance(adapter, LLMAdapter)

    def test_non_conforming_adapter_fails_isinstance(self) -> None:
        adapter = _NonConformingAdapter()
        assert not isinstance(adapter, LLMAdapter)

    def test_protocol_method_callable_on_conforming_class(self) -> None:
        adapter: LLMAdapter = _MinimalConformingAdapter()
        result = adapter.parse_structured(
            messages=[{"role": "user", "content": "hi"}],
            response_format=_DummyModel,
        )
        assert isinstance(result, _DummyModel)
        assert result.answer == "42"
