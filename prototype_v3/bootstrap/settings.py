"""
bootstrap/settings.py

BootstrapSettings — environment/config level settings for v3.

MOVED FROM: prototype_v2/bootstrap/settings.py
CHANGES (v2 → v3):
  - Removed max_depth, max_paths from here — they live in DiscoveryConfig
    (in path_discovery/engines/numerical_bfs/discovery_engine.py) with
    sensible defaults. container.py constructs DiscoveryConfig separately.
  - Anthropic-first per plan-deviations PR-04 (OpenAI deferred to v3.x).
    `llm_provider` and `llm_model` exist for forward-compatibility but the
    only adapter shipped in v3.0 is AnthropicAdapter; the container raises
    on any other provider value. See ARCHITECTURE.md §RQ-8 + plan-deviations.md.
  - API key loaded from env var first, .env file as fallback (python-dotenv).
    Missing key raises RuntimeError on first LLM call, not on import.

@dataclass
class BootstrapSettings:
    anthropic_api_key: str               # required; env var: ANTHROPIC_API_KEY
                                         # (or LLM_API_KEY as a generic fallback)
    llm_provider: str = "anthropic"      # v3.0 ships only "anthropic";
                                         # "openai" / "gemini" reserved for v3.x
    llm_model: str = "claude-opus-4-7"   # default per plan-deviations PR-04
    debug: bool = False

Provider switching (forward-compat — not exercised in v3.0):
  llm_provider=anthropic, llm_model=claude-opus-4-7   → AnthropicAdapter (DEFAULT)
  llm_provider=anthropic, llm_model=claude-sonnet-4-6 → AnthropicAdapter (cheaper)
  llm_provider=openai,    llm_model=gpt-4o            → DEFERRED to v3.x
  llm_provider=gemini,    llm_model=gemini-2.0-flash  → DEFERRED to v3.x

See ARCHITECTURE.md §RQ-8 for full spec, plan-deviations.md PR-04 for the
Anthropic-first decision rationale, and container.py for provider selection.
"""
