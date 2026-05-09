"""llm_core — Subject-agnostic LLM infrastructure.

NEW package in v3. Provides a provider-agnostic LLM Protocol plus the
production adapter (Anthropic Claude — current target).

Files:
  llm_adapter.py        — LLMAdapter Protocol (runtime_checkable)
  anthropic_adapter.py  — AnthropicAdapter implementation (tool-use mechanism)

NOT here:
  - prompt_builder.py / response_parser.py / regime_rule_registry.py /
    scoped_quantity_builder.py / mappers.py
    → subject_modules/physics/ingestion/engine/
  - correction_store.py — DELETED in PR-C2 (Decision 0.D Option b sealed
    2026-05-06). The generic key→pairs store had a single concrete
    consumer (PhysicsCorrectionStore in subject_modules/) that didn't
    actually import the generic — the wrapper was always standalone. The
    abstraction was YAGNI for v3.0; future v3.x subjects (chemistry?)
    can reintroduce a generic if needed.

Design principle:
  llm_core knows HOW to call an LLM.
  Subject modules know WHAT to ask and how to interpret the answer.

Dependency invariant (CI-enforced via tests/architecture/test_import_graph.py
Guard 2, ships in PR-04b): nothing under `llm_core/` imports from
`subject_modules/`.
"""

from prototype_v3.llm_core.anthropic_adapter import AnthropicAdapter
from prototype_v3.llm_core.llm_adapter import LLMAdapter

__all__ = [
    "AnthropicAdapter",
    "LLMAdapter",
]
