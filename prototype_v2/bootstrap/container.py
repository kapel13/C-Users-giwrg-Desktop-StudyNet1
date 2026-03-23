"""Minimal dependency container for prototype_v2."""

from __future__ import annotations

from prototype_v2.bootstrap.settings import BootstrapSettings


def build_container() -> dict[str, object]:
    """Return a tiny dependency map for local CLI/tests."""

    return {"settings": BootstrapSettings()}
