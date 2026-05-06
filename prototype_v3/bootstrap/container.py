"""bootstrap/container.py — minimal TypedDict DI container (PR-21).

Per ARCHITECTURE.md §RQ-8 lines 4252-4293 + pr-details PR-21.

`Container` is a `TypedDict` with three required keys:
  - `llm_adapter`: provider-agnostic `LLMAdapter` (Anthropic in v3.0)
  - `discovery_config`: BFS algorithmic params (default DiscoveryConfig())
  - `correction_store`: physics-specific `PhysicsCorrectionStore`

`build_container(settings)` selects the adapter via match-statement on
`settings.llm_provider`. v3.0 ships only AnthropicAdapter:
  "anthropic"      → AnthropicAdapter(enable_cache=settings.enable_prompt_cache)
  "openai"|"gemini"→ NotImplementedError (deferred to v3.x)
  any other        → ValueError

Layering exemption (per ARCH:4293): this file deliberately imports from
`subject_modules/physics/` for `PhysicsCorrectionStore`. The architecture
guard `tests/architecture/test_import_graph.py` exempts `bootstrap/` from
the rule that applies to `path_discovery/`, `llm_core/`, `shared_kernel/`.
"""

from __future__ import annotations

from pathlib import Path
from typing import TypedDict

from prototype_v3.bootstrap.settings import BootstrapSettings
from prototype_v3.llm_core.anthropic_adapter import AnthropicAdapter
from prototype_v3.llm_core.llm_adapter import LLMAdapter
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.ingestion.correction_store import (
    PhysicsCorrectionStore,
)

_DEFAULT_CORRECTIONS_PATH = (
    Path(__file__).resolve().parent.parent / "subject_modules" / "physics" / "ingestion" / "corrections.json"
)


class Container(TypedDict):
    """Static DI schema. Three required keys; mypy strict catches drops."""

    llm_adapter: LLMAdapter
    discovery_config: DiscoveryConfig
    correction_store: PhysicsCorrectionStore


def build_container(settings: BootstrapSettings) -> Container:
    """Select adapter by `settings.llm_provider` and wire the container.

    Raises RuntimeError eagerly when `llm_provider == "anthropic"` and
    `llm_api_key` is empty (per finding 1.1 of post-implementation review
    2026-05-04 — the previous `or "deferred"` shim defeated AnthropicAdapter's
    own non-empty validator and produced an opaque 401 from Anthropic on the
    first live call instead of failing fast at container build).
    """
    match settings.llm_provider:
        case "anthropic":
            if not settings.llm_api_key:
                raise RuntimeError(
                    "LLM_API_KEY (or ANTHROPIC_API_KEY) env var is required "
                    "for the anthropic provider. Set it before calling "
                    "build_container, or pass llm_api_key= directly when "
                    "constructing BootstrapSettings."
                )
            adapter: LLMAdapter = AnthropicAdapter(
                api_key=settings.llm_api_key,
                model=settings.llm_model,
                enable_cache=settings.enable_prompt_cache,
            )
        case "openai":
            raise NotImplementedError("openai adapter deferred to v3.x — only anthropic ships in v3.0")
        case "gemini":
            raise NotImplementedError("gemini adapter deferred to v3.x — only anthropic ships in v3.0")
        case _:
            raise ValueError(f"Unknown llm_provider: {settings.llm_provider!r}")

    return {
        "llm_adapter": adapter,
        "discovery_config": DiscoveryConfig(),
        "correction_store": PhysicsCorrectionStore(_DEFAULT_CORRECTIONS_PATH),
    }


__all__ = ["Container", "build_container"]
