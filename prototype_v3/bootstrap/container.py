"""
bootstrap/container.py

Minimal dict-based DI container for v3.

MOVED FROM: prototype_v2/bootstrap/container.py
CHANGES (v2 → v3):
  - Provider-agnostic LLM adapter selection based on BootstrapSettings.llm_provider.
  - DiscoveryConfig constructed with defaults (max_depth=20, max_paths=50,
    max_queue_size=10_000) — override by passing a different config at call site.

build_container(settings: BootstrapSettings) -> dict:
  Selects and instantiates the correct LLMAdapter based on settings.llm_provider:
    "openai"    → OpenAIAdapter(api_key=..., model=...)
    "anthropic" → AnthropicAdapter(...)   [future]
    "gemini"    → GeminiAdapter(...)      [future]
    other       → raises ValueError

  Returns:
    {
      "llm_adapter":      LLMAdapter instance,
      "discovery_config": DiscoveryConfig(),
      "settings":         BootstrapSettings instance,
    }

The physics ingestion layer and solver use the returned dict to access
shared resources. They never import concrete adapter classes directly.

See ARCHITECTURE.md §RQ-8 for full spec and container.py provider-selection
pseudocode.
"""
