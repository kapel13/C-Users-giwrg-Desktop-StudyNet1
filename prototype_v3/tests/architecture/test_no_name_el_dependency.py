"""Architecture guard — `interfaces/` does NOT depend on `name_el`.

Per pr-details PR-22 §"Acceptance criteria" (line 1676):
  «regex scan over every `.py` under `prototype_v3/interfaces/`
   asserts no source file contains the string literal `"name_el"`.»

`name_el` is the Greek family display name, intentionally `TBD` in the
v3.0 skeleton (PR-25 split decision). The matcher and student-side UI
(v3.x) will populate it; v3.0 teacher-facing UIs must NOT depend on it.

Pin: if any `interfaces/*.py` ever imports / accesses / hard-codes
`name_el`, this test fails — surfacing the v3.0/v3.x boundary regression
before it lands in main.
"""

from __future__ import annotations

import re
from pathlib import Path

_INTERFACES_DIR = Path(__file__).resolve().parents[2] / "interfaces"


def test_no_name_el_string_in_interfaces() -> None:
    pattern = re.compile(r"\bname_el\b")
    offenders: list[tuple[Path, int, str]] = []
    for py in _INTERFACES_DIR.rglob("*.py"):
        for lineno, line in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            if pattern.search(line):
                offenders.append((py.relative_to(_INTERFACES_DIR), lineno, line.strip()))
    assert not offenders, (
        "interfaces/ must NOT reference `name_el` (v3.0/v3.x boundary). Offenders:\n"
        + "\n".join(f"  {p}:{n}: {line}" for p, n, line in offenders)
    )
