"""
llm_core/openai_adapter.py

OpenAI implementation of LLMAdapter (see llm_core/llm_adapter.py).

MOVED FROM: prototype_v2/llm_ingestion/engine/openai_statement_extraction_adapter.py
CHANGES (v2 → v3):
  - Implements LLMAdapter Protocol (provider-agnostic interface).
  - model is a constructor argument, not hardcoded.
  - Public API: parse_structured(messages, response_format) → BaseModel.
    Accepts a structured messages list (not a raw prompt string) and a
    Pydantic model class as response_format. Returns the parsed instance.
  - Prompt is built externally (by the subject's ingestion layer) and passed
    in as a messages list — adapter is fully decoupled from prompt logic.

Class: OpenAIAdapter
  __init__(api_key: str, model: str = "gpt-4o")
  parse_structured(messages: list[dict], response_format: type[BaseModel]) -> BaseModel

model string follows OpenAI format: "gpt-4o", "gpt-4o-mini", "o3-mini", etc.
To switch to another provider, swap this adapter in container.py — no other
code changes needed.

See ARCHITECTURE.md §llm_core/ and §RQ-8 for the full provider-selection pattern.
"""
