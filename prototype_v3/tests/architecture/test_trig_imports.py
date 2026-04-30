"""Architecture invariant: no direct math.sin/cos/tan/asin/acos/atan/atan2 imports
inside `subject_modules/physics/domain/`.

Per ARCHITECTURE.md §IBD-3 + §"Architecture invariants enforced by CI".

Every angle-using rule must go through `physics/domain/_trig.py`. The
guard scans every `.py` file under `physics/domain/` for direct trig
imports from `math`. `_trig.py` itself is whitelisted.

Forbidden (any of):
  - `from math import sin, cos, tan, asin, acos, atan, atan2`
  - `import math` followed by `math.sin(...)` etc. (this guard catches
    the `from math import sin` family AND bare `import math`-and-use,
    via the second-pass scan).
  - `import math.sin` (rare but possible)

Detection: AST scan over `ast.Import` / `ast.ImportFrom` nodes plus a
secondary pass over `ast.Attribute` nodes with `value.id == "math"` and
`attr in TRIG_ATTRS`.
"""

from __future__ import annotations

import ast
from collections.abc import Iterable, Iterator
from pathlib import Path

# ----------------------------------------------------------------------
# Repo-relative paths
# ----------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parents[3]
_V3_ROOT = _REPO_ROOT / "prototype_v3"
PHYSICS_DOMAIN_ROOT = _V3_ROOT / "subject_modules" / "physics" / "domain"

# Whitelist: _trig.py is the SINGLE place allowed to use math.{trig}
TRIG_FILE_WHITELIST = frozenset({PHYSICS_DOMAIN_ROOT / "_trig.py"})

TRIG_NAMES = frozenset({"sin", "cos", "tan", "asin", "acos", "atan", "atan2"})


def _iter_python_files(root: Path) -> Iterator[Path]:
    if not root.exists():
        return
    for path in root.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        yield path


def _trig_violations(file_path: Path) -> list[tuple[int, str]]:
    """Return (line, description) tuples for every direct math-trig usage."""
    source = file_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(file_path))
    violations: list[tuple[int, str]] = []

    for node in ast.walk(tree):
        # 1. `from math import sin, cos, ...`
        if isinstance(node, ast.ImportFrom) and node.module == "math":
            for alias in node.names:
                if alias.name in TRIG_NAMES:
                    violations.append(
                        (node.lineno, f"from math import {alias.name}")
                    )
        # 2. `import math.sin` (rare)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("math.") and alias.name.split(".", 1)[1] in TRIG_NAMES:
                    violations.append((node.lineno, f"import {alias.name}"))
        # 3. `math.sin(x)` — attribute access on the `math` module
        elif isinstance(node, ast.Attribute):
            value = node.value
            if (
                isinstance(value, ast.Name)
                and value.id == "math"
                and node.attr in TRIG_NAMES
            ):
                violations.append((node.lineno, f"math.{node.attr}"))

    return violations


def _violations(files: Iterable[Path]) -> list[str]:
    out: list[str] = []
    for file_path in files:
        if file_path in TRIG_FILE_WHITELIST:
            continue
        for lineno, desc in _trig_violations(file_path):
            out.append(f"{file_path}:{lineno} uses {desc}")
    return out


# ----------------------------------------------------------------------
# Main guard — Phase 2+ physics/domain stays trig-disciplined
# ----------------------------------------------------------------------
class TestTrigImportsGuard:
    def test_no_direct_math_trig_in_physics_domain(self) -> None:
        files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT))
        assert files, "physics/domain/ has no .py files — guard cannot run"
        violations = _violations(files)
        assert violations == [], (
            "Trig discipline violations (use physics/domain/_trig.py instead):\n"
            + "\n".join(f"  • {v}" for v in violations)
        )


# ----------------------------------------------------------------------
# Whitelist: _trig.py itself is exempt
# ----------------------------------------------------------------------
class TestTrigFileExempt:
    def test_trig_file_is_in_whitelist(self) -> None:
        # Sanity: the whitelisted path actually points at the real _trig.py
        assert (PHYSICS_DOMAIN_ROOT / "_trig.py") in TRIG_FILE_WHITELIST

    def test_trig_file_skipped_even_if_it_uses_math_trig(self) -> None:
        # _trig.py legitimately imports `from math import sin, cos, ...`.
        # Confirm the guard doesn't flag the whitelisted file.
        trig_file = PHYSICS_DOMAIN_ROOT / "_trig.py"
        assert trig_file.exists(), "_trig.py must exist for whitelist test"
        # Direct violation count for the file (NOT going through _violations
        # which would skip it):
        raw_violations = _trig_violations(trig_file)
        # _trig.py SHOULD have direct trig imports (that's its raison d'être)
        assert raw_violations, (
            "_trig.py is expected to import math.sin/cos/... directly "
            "(it's the single allowed user). If this assertion fails, the "
            "whitelist is unnecessary and can be removed."
        )
        # And the guard itself MUST skip it
        guard_result = _violations([trig_file])
        assert guard_result == [], "_trig.py must be skipped by the guard"


# ----------------------------------------------------------------------
# Synthetic regression — guard catches violations, doesn't pass trivially
# ----------------------------------------------------------------------
class TestSyntheticRegressionGuard:
    def test_planted_from_math_import_caught(self) -> None:
        regression_file = PHYSICS_DOMAIN_ROOT / "_REGRESSION_TRIG.py"
        regression_file.write_text(
            "from math import sin\n_ = sin(0)\n", encoding="utf-8"
        )
        try:
            files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT))
            violations = _violations(files)
            matches = [v for v in violations if "_REGRESSION_TRIG.py" in v]
            assert len(matches) >= 1, (
                f"Expected ≥1 violation for the planted file; got: {violations}"
            )
            assert any("from math import sin" in m for m in matches)
        finally:
            regression_file.unlink(missing_ok=True)

    def test_planted_math_dot_sin_attr_access_caught(self) -> None:
        # Variant: `import math` + `math.sin(...)` attribute access
        regression_file = PHYSICS_DOMAIN_ROOT / "_REGRESSION_TRIG_ATTR.py"
        regression_file.write_text(
            "import math\n_ = math.sin(0)\n", encoding="utf-8"
        )
        try:
            files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT))
            violations = _violations(files)
            matches = [
                v
                for v in violations
                if "_REGRESSION_TRIG_ATTR.py" in v and "math.sin" in v
            ]
            assert matches, (
                f"Expected attribute-access violation; got: {violations}"
            )
        finally:
            regression_file.unlink(missing_ok=True)

    def test_unrelated_math_import_not_caught(self) -> None:
        # `from math import isfinite` should NOT trigger — only the trig set is forbidden
        regression_file = PHYSICS_DOMAIN_ROOT / "_REGRESSION_OK.py"
        regression_file.write_text(
            "from math import isfinite\n_ = isfinite(0)\n", encoding="utf-8"
        )
        try:
            files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT))
            violations = _violations(files)
            matches = [v for v in violations if "_REGRESSION_OK.py" in v]
            assert matches == [], (
                f"Non-trig math imports must NOT trigger the guard; got: {matches}"
            )
        finally:
            regression_file.unlink(missing_ok=True)
