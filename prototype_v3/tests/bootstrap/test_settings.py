"""Tests for `bootstrap/settings.py` (PR-21).

Per ARCHITECTURE.md §RQ-8 + pr-details PR-21.

Coverage:
  - BootstrapSettings field defaults match ARCH:4222-4226.
  - `enable_prompt_cache` defaults True (per approved spot-check 2026-05-02).
  - `BootstrapSettings.from_env()` reads env vars with documented precedence:
      LLM_API_KEY > ANTHROPIC_API_KEY → llm_api_key
      LLM_PROVIDER → llm_provider (default "anthropic")
      LLM_MODEL → llm_model (default "claude-opus-4-7")
      LLM_DEBUG → debug (default False)
      ENABLE_PROMPT_CACHE → enable_prompt_cache (default True)
  - Missing key produces a settings instance with empty key (RuntimeError defers
    to first LLM call per ARCH:4250).
"""

from __future__ import annotations

import pytest

from prototype_v3.bootstrap.settings import BootstrapSettings


class TestDefaults:
    def test_required_field_is_llm_api_key(self) -> None:
        s = BootstrapSettings(llm_api_key="key-123")
        assert s.llm_api_key == "key-123"
        assert s.llm_provider == "anthropic"
        assert s.llm_model == "claude-opus-4-7"
        assert s.debug is False

    def test_enable_prompt_cache_defaults_true(self) -> None:
        s = BootstrapSettings(llm_api_key="k")
        assert s.enable_prompt_cache is True


class TestFromEnv:
    def test_picks_llm_api_key_first(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LLM_API_KEY", "primary-key")
        monkeypatch.setenv("ANTHROPIC_API_KEY", "fallback-key")
        s = BootstrapSettings.from_env()
        assert s.llm_api_key == "primary-key"

    def test_falls_back_to_anthropic_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("LLM_API_KEY", raising=False)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-only")
        s = BootstrapSettings.from_env()
        assert s.llm_api_key == "anthropic-only"

    def test_missing_key_yields_empty_string(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("LLM_API_KEY", raising=False)
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        s = BootstrapSettings.from_env()
        # Empty key is OK at construction; RuntimeError defers to first LLM call.
        assert s.llm_api_key == ""

    def test_provider_and_model_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LLM_API_KEY", "k")
        monkeypatch.setenv("LLM_PROVIDER", "anthropic")
        monkeypatch.setenv("LLM_MODEL", "claude-sonnet-4-6")
        s = BootstrapSettings.from_env()
        assert s.llm_provider == "anthropic"
        assert s.llm_model == "claude-sonnet-4-6"

    def test_enable_prompt_cache_env_override_false(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LLM_API_KEY", "k")
        monkeypatch.setenv("ENABLE_PROMPT_CACHE", "false")
        s = BootstrapSettings.from_env()
        assert s.enable_prompt_cache is False

    def test_enable_prompt_cache_env_override_explicit_true(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LLM_API_KEY", "k")
        monkeypatch.setenv("ENABLE_PROMPT_CACHE", "TRUE")
        s = BootstrapSettings.from_env()
        assert s.enable_prompt_cache is True

    def test_debug_flag_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LLM_API_KEY", "k")
        monkeypatch.setenv("LLM_DEBUG", "1")
        s = BootstrapSettings.from_env()
        assert s.debug is True
