"""bootstrap/settings.py — environment / config-level settings (PR-21).

Per ARCHITECTURE.md §RQ-8 + pr-details PR-21 + approved spot-check
2026-05-02-batch-ingestion-strategy.md (caching defaults).

`BootstrapSettings` is a frozen dataclass populated from env vars
(via `from_env()`) or constructed directly in tests.

API key precedence (`from_env`):
  LLM_API_KEY > ANTHROPIC_API_KEY > "" (empty key is allowed at
  construction time; `build_container` raises RuntimeError eagerly
  on empty key when llm_provider == "anthropic" per finding 1.1
  of post-implementation review 2026-05-04).

`llm_api_key` is `field(repr=False)` so `repr(settings)` and any
log/debug dump never accidentally leak the secret (per finding 1.2
of the same review).

`enable_prompt_cache` defaults True per spot-check decision (37% cost
saving on every live-mode call onwards). The flag threads through
`build_container` to `AnthropicAdapter.enable_cache`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# Try python-dotenv at import time; fall back to plain env-var reads.
try:
    from dotenv import load_dotenv

    load_dotenv(override=False)
except ImportError:  # pragma: no cover — optional dependency
    pass


def _truthy(s: str | None, *, default: bool) -> bool:
    if s is None or s == "":
        return default
    return s.lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class BootstrapSettings:
    """Environment-level configuration. Frozen — construct anew on change."""

    llm_api_key: str = field(repr=False)
    llm_provider: str = "anthropic"
    llm_model: str = "claude-opus-4-7"
    debug: bool = False
    enable_prompt_cache: bool = True

    @classmethod
    def from_env(cls) -> BootstrapSettings:
        return cls(
            llm_api_key=os.getenv("LLM_API_KEY") or os.getenv("ANTHROPIC_API_KEY") or "",
            llm_provider=os.getenv("LLM_PROVIDER", "anthropic"),
            llm_model=os.getenv("LLM_MODEL", "claude-opus-4-7"),
            debug=_truthy(os.getenv("LLM_DEBUG"), default=False),
            enable_prompt_cache=_truthy(os.getenv("ENABLE_PROMPT_CACHE"), default=True),
        )


__all__ = ["BootstrapSettings"]
