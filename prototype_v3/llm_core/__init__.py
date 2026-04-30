"""llm_core — Subject-agnostic LLM infrastructure.

NEW package in v3. Provides a provider-agnostic LLM Protocol plus the
production adapter (Anthropic Claude — current target) and a generic
correction-pair store.

Files:
  llm_adapter.py        — LLMAdapter Protocol (runtime_checkable)
  anthropic_adapter.py  — AnthropicAdapter implementation (tool-use mechanism)
  correction_store.py   — Generic key→pairs store (frozenset[str] keys)

NOT here (moved to subject modules):
  prompt_builder.py        → subject_modules/physics/ingestion/engine/
  response_parser.py       → subject_modules/physics/ingestion/engine/
  regime_rule_registry.py  → subject_modules/physics/ingestion/engine/
  scoped_quantity_builder.py → subject_modules/physics/ingestion/engine/
  mappers.py               → subject_modules/physics/ingestion/engine/

Design principle:
  llm_core knows HOW to call an LLM.
  Subject modules know WHAT to ask and how to interpret the answer.

Dependency invariant (CI-enforced via tests/architecture/test_import_graph.py
Guard 2, ships in PR-04b): nothing under `llm_core/` imports from
`subject_modules/`. The store is generic; physics-specific keys are
constructed in PR-17's wrapper.
"""

from prototype_v3.llm_core.anthropic_adapter import AnthropicAdapter
from prototype_v3.llm_core.correction_store import CorrectionStore
from prototype_v3.llm_core.llm_adapter import LLMAdapter

__all__ = [
    "AnthropicAdapter",
    "CorrectionStore",
    "LLMAdapter",
]
