"""Tests for `bootstrap/container.py` (PR-21).

Per ARCHITECTURE.md §RQ-8 + pr-details PR-21.

Coverage:
  - Container TypedDict has 3 required keys per ARCH:4262-4266.
  - build_container("anthropic") wires AnthropicAdapter with cache flag.
  - build_container("openai") raises NotImplementedError per ARCH:4279.
  - build_container("gemini") raises NotImplementedError.
  - build_container("unknown") raises ValueError.
  - PR-19/PR-20 contract: missing key → KeyError on access.
  - enable_prompt_cache flag from BootstrapSettings → AnthropicAdapter.enable_cache.
"""

from __future__ import annotations

import pytest

from prototype_v3.bootstrap.container import Container, build_container
from prototype_v3.bootstrap.settings import BootstrapSettings
from prototype_v3.llm_core.anthropic_adapter import AnthropicAdapter
from prototype_v3.path_discovery.engines.numerical_bfs.discovery_engine import (
    DiscoveryConfig,
)
from prototype_v3.subject_modules.physics.ingestion.correction_store import (
    PhysicsCorrectionStore,
)


@pytest.fixture
def stub_anthropic(monkeypatch: pytest.MonkeyPatch) -> None:
    """Stub the lazy `anthropic.Anthropic()` import so tests don't need network."""

    class _FakeAnthropic:
        def __init__(self, *, api_key: str) -> None:
            self.api_key = api_key

    monkeypatch.setattr("anthropic.Anthropic", _FakeAnthropic)


class TestBuildContainerAnthropic:
    def test_returns_three_required_keys(self, stub_anthropic: None) -> None:
        s = BootstrapSettings(llm_api_key="k")
        c = build_container(s)
        assert "llm_adapter" in c
        assert "discovery_config" in c
        assert "correction_store" in c

    def test_llm_adapter_is_anthropic(self, stub_anthropic: None) -> None:
        s = BootstrapSettings(llm_api_key="k")
        c = build_container(s)
        assert isinstance(c["llm_adapter"], AnthropicAdapter)

    def test_discovery_config_defaults(self, stub_anthropic: None) -> None:
        s = BootstrapSettings(llm_api_key="k")
        c = build_container(s)
        assert isinstance(c["discovery_config"], DiscoveryConfig)
        # Default v3.0 values per ARCH §"DiscoveryConfig" (post-PR-BFS-1).
        # max_paths counts UNIQUE contributing-cores (post-A′); raised
        # 400 → 20_000 in PR-BFS-1 per §3 sealed plan.
        assert c["discovery_config"].max_paths == 20_000
        assert c["discovery_config"].max_depth == 10

    def test_correction_store_present(self, stub_anthropic: None) -> None:
        s = BootstrapSettings(llm_api_key="k")
        c = build_container(s)
        assert isinstance(c["correction_store"], PhysicsCorrectionStore)

    def test_enable_prompt_cache_threads_to_adapter(self, stub_anthropic: None) -> None:
        s_on = BootstrapSettings(llm_api_key="k", enable_prompt_cache=True)
        c_on = build_container(s_on)
        assert c_on["llm_adapter"].enable_cache is True

        s_off = BootstrapSettings(llm_api_key="k", enable_prompt_cache=False)
        c_off = build_container(s_off)
        assert c_off["llm_adapter"].enable_cache is False


class TestBuildContainerProviderRouting:
    def test_openai_raises_not_implemented(self) -> None:
        s = BootstrapSettings(llm_api_key="k", llm_provider="openai")
        with pytest.raises(NotImplementedError, match=r"openai|OpenAI"):
            build_container(s)

    def test_gemini_raises_not_implemented(self) -> None:
        s = BootstrapSettings(llm_api_key="k", llm_provider="gemini")
        with pytest.raises(NotImplementedError, match=r"gemini|Gemini"):
            build_container(s)

    def test_unknown_provider_raises_value_error(self) -> None:
        s = BootstrapSettings(llm_api_key="k", llm_provider="banana")
        with pytest.raises(ValueError, match="banana"):
            build_container(s)


class TestContainerKeyContract:
    """PR-19/PR-20 callers do `container["llm_adapter"]` etc. Missing key → KeyError."""

    def test_missing_llm_adapter_raises_keyerror(self) -> None:
        c: Container = {  # type: ignore[typeddict-item]
            "discovery_config": DiscoveryConfig(),
        }
        with pytest.raises(KeyError, match="llm_adapter"):
            _ = c["llm_adapter"]

    def test_typeddict_keys_match_arch(self) -> None:
        # Container is a TypedDict — verify its declared keys.
        keys = set(Container.__required_keys__)
        assert keys == {"llm_adapter", "discovery_config", "correction_store"}


class TestEmptyApiKeyEarlyFail:
    """Finding 1.1: empty `llm_api_key` must raise RuntimeError eagerly in
    `build_container` when `llm_provider == "anthropic"`. The previous
    `or "deferred"` shim defeated AnthropicAdapter's own non-empty validator
    and produced an opaque 401 from Anthropic on the first live call.
    """

    def test_empty_api_key_raises_runtime_error_for_anthropic(self) -> None:
        s = BootstrapSettings(llm_api_key="", llm_provider="anthropic")
        with pytest.raises(RuntimeError, match=r"LLM_API_KEY|ANTHROPIC_API_KEY"):
            build_container(s)

    def test_empty_api_key_does_not_raise_for_unknown_provider(self) -> None:
        # The empty-key check lives inside the anthropic branch; an unknown
        # provider should still produce ValueError (not a RuntimeError about
        # the key) so callers see the actual configuration mistake.
        s = BootstrapSettings(llm_api_key="", llm_provider="banana")
        with pytest.raises(ValueError, match="banana"):
            build_container(s)

    def test_empty_api_key_yields_not_implemented_for_openai(self) -> None:
        # Same rationale: openai branch does not consume the key today, so
        # an empty key should not pre-empt the NotImplementedError that
        # explains why openai is deferred to v3.x.
        s = BootstrapSettings(llm_api_key="", llm_provider="openai")
        with pytest.raises(NotImplementedError, match=r"openai|OpenAI"):
            build_container(s)

    def test_non_empty_api_key_builds_anthropic_normally(
        self, stub_anthropic: None
    ) -> None:
        # Sanity counterpart: a real key still builds the container as before.
        s = BootstrapSettings(llm_api_key="sk-ant-test", llm_provider="anthropic")
        c = build_container(s)
        assert isinstance(c["llm_adapter"], AnthropicAdapter)
