"""Smoke test for `interfaces/streamlit/app.py` (PR-22).

Per pr-details PR-22 §"Acceptance criteria":
  «app boots, renders the home page, no exceptions when fed
   `multi_goal_simple` fixture.»

Uses Streamlit's official testing API: `streamlit.testing.v1.AppTest`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_APP_PATH = Path(__file__).resolve().parents[2] / "interfaces" / "streamlit" / "app.py"


def _can_import_streamlit_test_api() -> bool:
    try:
        from streamlit.testing.v1 import AppTest  # noqa: F401

        return True
    except Exception:
        return False


@pytest.mark.skipif(
    not _can_import_streamlit_test_api(),
    reason="streamlit.testing.v1.AppTest not available",
)
class TestStreamlitAppSmoke:
    def test_app_boots_without_exception(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(_APP_PATH), default_timeout=30)
        at.run()
        assert not at.exception, f"Streamlit app raised: {at.exception}"

    def test_home_page_has_title(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(_APP_PATH), default_timeout=30)
        at.run()
        # At least one title/header element must be present.
        titles = list(at.title) + list(at.header) + list(at.subheader)
        assert len(titles) > 0, "expected at least one title/header/subheader"

    def test_app_has_two_main_tabs(self) -> None:
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(_APP_PATH), default_timeout=30)
        at.run()
        # PR-22 plan: 2 main tabs (Teacher / LLM Inspector)
        assert len(at.tabs) >= 2, f"expected ≥2 tabs, got {len(at.tabs)}"
