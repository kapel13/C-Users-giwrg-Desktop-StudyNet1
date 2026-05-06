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
        # Empty key is OK at BootstrapSettings construction; RuntimeError raises
        # in build_container per finding 1.1 of post-implementation review 2026-05-04.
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


class TestApiKeySecretDiscipline:
    """`llm_api_key` must NOT appear in `repr(settings)` — finding 1.2."""

    def test_repr_does_not_leak_api_key(self) -> None:
        secret = "sk-ant-very-secret-key-do-not-leak"
        s = BootstrapSettings(llm_api_key=secret)
        rendered = repr(s)
        assert secret not in rendered, (
            f"BootstrapSettings repr leaked the API key. "
            f"`llm_api_key` must use `field(repr=False)`. Got: {rendered}"
        )

    def test_repr_still_shows_other_fields(self) -> None:
        s = BootstrapSettings(
            llm_api_key="secret-token",
            llm_provider="anthropic",
            llm_model="claude-opus-4-7",
            debug=True,
            enable_prompt_cache=False,
        )
        rendered = repr(s)
        # Sanity: the non-secret fields are still visible (only the key is hidden).
        assert "anthropic" in rendered
        assert "claude-opus-4-7" in rendered
        assert "debug=True" in rendered
        assert "enable_prompt_cache=False" in rendered

    def test_str_does_not_leak_api_key(self) -> None:
        # `str(dataclass_instance)` uses `__repr__` by default; assert the
        # secret discipline holds via str() too (defensive — log handlers
        # often call str() rather than repr() directly).
        secret = "sk-ant-leakage-canary-12345"
        s = BootstrapSettings(llm_api_key=secret)
        assert secret not in str(s)
