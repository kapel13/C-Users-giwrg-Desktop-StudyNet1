"""
bootstrap/container.py

Minimal dict-based DI container for v3.

MOVED FROM: prototype_v2/bootstrap/container.py
CHANGES (v2 → v3):
  - Anthropic-first adapter selection per plan-deviations PR-04 (OpenAI/Gemini
    deferred to v3.x). v3.0 ships only AnthropicAdapter; any other
    `settings.llm_provider` value raises ValueError.
  - DiscoveryConfig constructed with v3.0 defaults from path_discovery
    (max_depth=10, max_paths=400, max_total_states=1_000_000). The legacy
    `max_queue_size` was dropped in PR-13c (eager BFS dedup made the bound
    redundant). `max_paths` was raised from the v2 default of 200 to 400 in
    PR-13b after multi-body-contact saturation surfaced.

build_container(settings: BootstrapSettings) -> dict:
  Selects and instantiates the LLMAdapter based on settings.llm_provider:
    "anthropic" → AnthropicAdapter(api_key=..., model=...)   [v3.0 default]
    "openai"    → raises ValueError (DEFERRED to v3.x)
    "gemini"    → raises ValueError (DEFERRED to v3.x)
    other       → raises ValueError

  Returns:
    {
      "llm_adapter":      LLMAdapter instance (AnthropicAdapter in v3.0),
      "discovery_config": DiscoveryConfig(),   # max_depth=10, max_paths=400,
                                               # max_total_states=1_000_000
      "settings":         BootstrapSettings instance,
    }

The physics ingestion layer and solver use the returned dict to access
shared resources. They never import concrete adapter classes directly.

See ARCHITECTURE.md §RQ-8 for the container spec, plan-deviations.md PR-04
for the Anthropic-first rationale, and PR-13b/13c for the DiscoveryConfig
defaults change.
"""
