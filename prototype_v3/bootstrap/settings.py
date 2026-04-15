"""
bootstrap/settings.py

BootstrapSettings — environment/config level settings for v3.

MOVED FROM: prototype_v2/bootstrap/settings.py
CHANGES (v2 → v3):
  - Removed max_depth, max_paths from here — they live in DiscoveryConfig
    (in path_discovery/engines/numerical_bfs/discovery_engine.py) with
    sensible defaults. container.py constructs DiscoveryConfig separately.
  - Added llm_provider, llm_model for provider-agnostic LLM selection.
  - API key loaded from env var first, .env file as fallback (python-dotenv).
    Missing key raises RuntimeError on first LLM call, not on import.

@dataclass
class BootstrapSettings:
    openai_api_key: str            # required; env var: OPENAI_API_KEY or LLM_API_KEY
    llm_provider: str = "openai"   # "openai" | "anthropic" | "gemini"
    llm_model: str = "gpt-4o"      # model id in the chosen provider's format
    debug: bool = False

Switching providers requires only env var changes — no code changes:
  llm_provider=openai,    llm_model=gpt-4o           → OpenAIAdapter
  llm_provider=openai,    llm_model=gpt-4o-mini      → OpenAIAdapter (cheaper)
  llm_provider=anthropic, llm_model=claude-opus-4-6  → AnthropicAdapter (future)
  llm_provider=gemini,    llm_model=gemini-2.0-flash  → GeminiAdapter (future)

See ARCHITECTURE.md §RQ-8 for full spec and container.py for provider selection.
"""
