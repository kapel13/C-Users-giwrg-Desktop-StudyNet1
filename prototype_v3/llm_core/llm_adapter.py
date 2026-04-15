"""
llm_core/llm_adapter.py

Provider-agnostic LLMAdapter Protocol. Every LLM backend (OpenAI, Anthropic,
Gemini, etc.) must implement this interface. No physics knowledge here.

STATUS: NEW in prototype_v3.

Protocol
--------
class LLMAdapter(Protocol):
    def parse_structured(
        self,
        messages: list[dict],
        response_format: type[BaseModel],
    ) -> BaseModel:
        ...

Design decisions (RQ-8):
  - model identifier is passed at construction time, not per-call
  - API key management is the adapter's responsibility
  - caller (prompt_builder, ingest_statement) only sees LLMAdapter — never
    the concrete class
  - container.py selects the concrete adapter based on
    BootstrapSettings.llm_provider ("openai" | "anthropic" | "gemini")

Concrete implementations:
  llm_core/openai_adapter.py    ← OpenAI structured outputs
  (llm_core/anthropic_adapter.py ← future)
  (llm_core/gemini_adapter.py   ← future)

See ARCHITECTURE.md §llm_core/ and §RQ-8 for full spec.
"""
