"""Regression guard: `_PLACEHOLDER_REGIME_TAGS` symbol must not appear
anywhere in `physics/domain/`.

Per pr-details PR-13 §"Placeholder cleanup (drift guard for PR-05)":
PR-05 introduced `_PLACEHOLDER_REGIME_TAGS` as a temporary tag whitelist
in `physics/domain/parsed_exercise.py` because the canonical
`KNOWN_REGIME_TAGS` lived in PR-13's registry which didn't exist yet.
PR-13 ships the registry and removes the placeholder. This AST scan
prevents accidental re-introduction.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PHYSICS_DOMAIN_ROOT = _REPO_ROOT / "prototype_v3" / "subject_modules" / "physics" / "domain"

_FORBIDDEN_SYMBOL = "_PLACEHOLDER_REGIME_TAGS"


def _iter_python_files(root: Path) -> Iterator[Path]:
    for path in root.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        yield path


def _file_references_forbidden(path: Path) -> list[int]:
    """Return line numbers in `path` where the forbidden symbol appears."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    hits: list[int] = []
    for node in ast.walk(tree):
        # Variable assignments like `_PLACEHOLDER_REGIME_TAGS = ...`
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == _FORBIDDEN_SYMBOL:
                    hits.append(node.lineno)
        # Annotated assignments
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id == _FORBIDDEN_SYMBOL:
                hits.append(node.lineno)
        # Name references (reads)
        elif isinstance(node, ast.Name) and node.id == _FORBIDDEN_SYMBOL:
            hits.append(node.lineno)
        # Imports `from x import _PLACEHOLDER_REGIME_TAGS`
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == _FORBIDDEN_SYMBOL:
                    hits.append(node.lineno)
    return hits


class TestNoPlaceholderRegimeTags:
    def test_symbol_absent_from_physics_domain(self) -> None:
        violations: list[str] = []
        for file_path in _iter_python_files(_PHYSICS_DOMAIN_ROOT):
            hits = _file_references_forbidden(file_path)
            for lineno in hits:
                violations.append(f"{file_path}:{lineno} references {_FORBIDDEN_SYMBOL}")
        assert violations == [], (
            f"{_FORBIDDEN_SYMBOL} must be removed from physics/domain/. "
            "PR-13 replaced it with KNOWN_REGIME_TAGS from regime_rule_registry. "
            f"Found:\n  " + "\n  ".join(violations)
        )

    def test_guard_actually_detects_violations(self) -> None:
        """Synthetic regression: if a file with the symbol is added,
        the guard catches it."""
        regression_file = _PHYSICS_DOMAIN_ROOT / "_REGRESSION_PLACEHOLDER.py"
        regression_file.write_text(f"{_FORBIDDEN_SYMBOL} = frozenset()\n", encoding="utf-8")
        try:
            hits = _file_references_forbidden(regression_file)
            assert hits, "guard should detect the planted symbol"
        finally:
            regression_file.unlink(missing_ok=True)
