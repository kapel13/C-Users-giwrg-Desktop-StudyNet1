"""Architecture guard — `families.md` skeleton present + minimally valid (PR-23).

Per pr-details PR-23 §3: «asserts subject_modules/physics/domain/families.md
exists and contains at least one valid YAML block».

PR-25a will add structural validation (every runtime family has a markdown
entry; every active markdown entry has a `defined_in` resolving to an
importable function; `name_en` non-empty).

PR-25b (deferred to v3.x) will add the content gate (`name_el != "TBD"`,
`curriculum_tag != "TBD"`, `example != "TBD"`).

NOTE: families.md uses YAML stream format inside a ```yaml ...``` fenced
block, with list entries separated by `---`. The skeleton test parses
the fenced block with regex (PyYAML not in v3.0 deps).
"""

from __future__ import annotations

import re
from pathlib import Path

_FAMILIES_MD = Path(__file__).resolve().parents[2] / "subject_modules" / "physics" / "domain" / "families.md"

# Match the ```yaml ... ``` fenced block (DOTALL to span newlines).
_YAML_FENCE = re.compile(r"```yaml\s*\n(.*?)\n```", re.DOTALL)

# Match list entries `- id: <value>` (the canonical entry shape per
# the families.md docstring).
_ENTRY_ID = re.compile(r"^\s*-\s+id\s*:\s*\S+", re.MULTILINE)


def test_families_md_file_exists() -> None:
    assert _FAMILIES_MD.exists(), f"missing: {_FAMILIES_MD}"


def test_families_md_has_yaml_fenced_block() -> None:
    content = _FAMILIES_MD.read_text(encoding="utf-8")
    blocks = _YAML_FENCE.findall(content)
    assert blocks, "families.md must contain at least one ```yaml ... ``` fenced block"


def test_families_md_has_list_entries_with_ids() -> None:
    """Skeleton-level: at least one `- id: <value>` entry must exist.

    Stricter validation (defined_in import-resolvable, name_en non-empty,
    one entry per active runtime family) lands in PR-25a.
    """
    content = _FAMILIES_MD.read_text(encoding="utf-8")
    entries = _ENTRY_ID.findall(content)
    assert entries, (
        "families.md must contain at least one `- id: <value>` list entry "
        "(canonical YAML stream format per the file's docstring)"
    )
