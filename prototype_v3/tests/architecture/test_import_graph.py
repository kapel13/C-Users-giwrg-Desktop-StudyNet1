"""Architecture invariant: import-direction guards.

Per ARCHITECTURE.md §"Architecture invariants enforced by CI" + §"Dependency Graph"
+ §RQ-8 (bootstrap layering note) + pr-details PR-04b.

Three guards, each tested as a separate function for granular failure messages:

  Guard 1: nothing under `prototype_v3.path_discovery.*` imports from
           `prototype_v3.subject_modules.*`. Protects design goal #1
           (multi-subject solver).
  Guard 2: nothing under `prototype_v3.llm_core.*` imports from
           `prototype_v3.subject_modules.*`. Protects llm_core reusability.
  Guard 3: solve-path teacher modules under `physics/domain/` and
           `physics/ingestion/` never import the organizational/student-side
           triplet (`scenario.py`, `rule_selector.py`, `target_resolution.py`).
           Protects the v2→v3 fix from regressing.

Implementation: AST walker — parse every `.py` file under the audited
package and check `ast.Import` / `ast.ImportFrom` nodes against forbidden
prefixes. Catches `if TYPE_CHECKING:` imports too.

`bootstrap/` is NOT scanned by Guards 1/2 because it lives outside
`path_discovery/` and `llm_core/`. The §RQ-8 note about bootstrap's
top-down coupling is about a hypothetical broader Guard; the three
guards here scope themselves naturally.
"""

from __future__ import annotations

import ast
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

import pytest

# ----------------------------------------------------------------------
# Repo-relative paths
# ----------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parents[3]  # C:/.../StudyNet1_alt
_V3_ROOT = _REPO_ROOT / "prototype_v3"

PATH_DISCOVERY_ROOT = _V3_ROOT / "path_discovery"
LLM_CORE_ROOT = _V3_ROOT / "llm_core"
PHYSICS_DOMAIN_ROOT = _V3_ROOT / "subject_modules" / "physics" / "domain"
PHYSICS_INGESTION_ROOT = _V3_ROOT / "subject_modules" / "physics" / "ingestion"
BOOTSTRAP_ROOT = _V3_ROOT / "bootstrap"


# ----------------------------------------------------------------------
# Forbidden prefixes
# ----------------------------------------------------------------------
PHYSICS_FORBIDDEN_PREFIX = "prototype_v3.subject_modules.physics"

# Guard 1 narrowing (PR-18): the «no physics imports under path_discovery/»
# rule scopes to the SUBJECT-AGNOSTIC sub-layers — engines/ (BFS algorithm)
# and domain/ (data types). The application/ layer is the WIRING layer
# that intentionally imports physics types (`ParsedExercise`, the rule
# library, `preload_constants`) to feed the BFS engine with primitives.
# Per ARCHITECTURE.md design goal #1, the critical invariant is that the
# BFS engine + data types stay subject-agnostic — orchestrators are
# necessarily subject-aware. See plan-deviations PR-18 for the full
# rationale and survey ratio (8:1 in favor of this scoping).
GUARD1_PATH_DISCOVERY_EXEMPT_DIRS: frozenset[str] = frozenset(
    {
        "application",  # path_discovery/application/{use_cases, dto.py}
    }
)

# Guard 3: organizational / student-side modules NEVER imported by the
# teacher hot path. Stored as exact dotted paths so ".scenario_extras"
# (hypothetical sibling) isn't accidentally banned.
TEACHER_HOTPATH_FORBIDDEN_EXACT = frozenset(
    {
        "prototype_v3.subject_modules.physics.domain.scenario",
        "prototype_v3.subject_modules.physics.engine.rule_selector",
        "prototype_v3.subject_modules.physics.engine.target_resolution",
    }
)


# ----------------------------------------------------------------------
# AST walker
# ----------------------------------------------------------------------
def _iter_python_files(root: Path) -> Iterator[Path]:
    """Yield every `*.py` file under `root` (recursive). Skips __pycache__."""
    if not root.exists():
        return
    for path in root.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        yield path


def _iter_guard1_files(root: Path) -> Iterator[Path]:
    """Like `_iter_python_files`, but for Guard 1 specifically: skips the
    `application/` sub-tree under `path_discovery/` per the GUARD1_PATH_
    DISCOVERY_EXEMPT_DIRS narrowing. Use this when scanning path_discovery
    for the «no physics imports» invariant; use the unscoped iterator
    everywhere else.
    """
    for path in _iter_python_files(root):
        try:
            rel = path.relative_to(root)
        except ValueError:
            yield path
            continue
        # If the FIRST path component is in the exempt set, skip.
        if rel.parts and rel.parts[0] in GUARD1_PATH_DISCOVERY_EXEMPT_DIRS:
            continue
        yield path


def _collect_imports(file_path: Path) -> list[tuple[int, str]]:
    """Return `(line_number, module_dotted_path)` tuples for every absolute
    import in the file. Relative imports (`from .x import y`) skipped — they
    resolve within the current package and never reach physics absolutely.
    """
    source = file_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(file_path))
    imports: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append((node.lineno, alias.name))
        # Skip relative imports (level > 0) — they resolve within the current
        # package and never reach physics absolutely.
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module is not None:
            imports.append((node.lineno, node.module))
    return imports


def _violations(
    files: Iterable[Path],
    *,
    forbidden_prefix: str | None = None,
    forbidden_exact: Iterable[str] = (),
) -> list[str]:
    """Return human-readable violation strings for any forbidden imports.

    Either `forbidden_prefix` (used by Guards 1/2) or `forbidden_exact`
    (used by Guard 3) — typically only one supplied per call.
    """
    forbidden_exact_set = frozenset(forbidden_exact)
    out: list[str] = []
    for file_path in files:
        for lineno, module in _collect_imports(file_path):
            hit_prefix = forbidden_prefix is not None and (
                module == forbidden_prefix or module.startswith(forbidden_prefix + ".")
            )
            hit_exact = module in forbidden_exact_set
            if hit_prefix or hit_exact:
                out.append(f"{file_path}:{lineno} imports {module!r}")
    return out


# ----------------------------------------------------------------------
# Guard 1 — path_discovery never imports physics
# ----------------------------------------------------------------------
class TestGuard1PathDiscoverySubjectAgnostic:
    def test_no_physics_imports_in_path_discovery(self) -> None:
        # Guard 1 scopes to the subject-agnostic sub-layers
        # (engines/ + domain/), exempting application/ which is the
        # wiring layer between physics ingestion and the BFS engine.
        # See `GUARD1_PATH_DISCOVERY_EXEMPT_DIRS` rationale + plan-
        # deviations PR-18 for why the narrowing is correct (and why
        # the BFS-engine-level invariant is preserved).
        files = list(_iter_guard1_files(PATH_DISCOVERY_ROOT))
        assert files, "path_discovery/ has no .py files — guard cannot run"
        violations = _violations(files, forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert violations == [], (
            "Guard 1 violations (path_discovery/{engines,domain}/* "
            "must not import physics):\n" + "\n".join(f"  • {v} — violates Guard 1" for v in violations)
        )

    def test_application_layer_is_intentionally_exempt(self) -> None:
        # Pin the exemption: this test would FAIL if a future commit
        # accidentally re-broadened Guard 1 to scan application/. The
        # generate_path_trees use case CORRECTLY imports physics types
        # (ParsedExercise, all_rules_for_exercise_resolved, preload_constants).
        unscoped_files = list(_iter_python_files(PATH_DISCOVERY_ROOT))
        guard1_scope = list(_iter_guard1_files(PATH_DISCOVERY_ROOT))
        # The narrowing must skip at least one file (the application
        # layer is non-empty in the current repo).
        skipped = set(unscoped_files) - set(guard1_scope)
        assert skipped, (
            "Guard 1 scoping is supposed to exempt application/ but no files "
            "were skipped — either the directory doesn't exist or the iterator "
            "scoping regressed. Verify GUARD1_PATH_DISCOVERY_EXEMPT_DIRS."
        )
        # Every skipped file must be under one of the exempt dirs.
        for f in skipped:
            rel_first = f.relative_to(PATH_DISCOVERY_ROOT).parts[0]
            assert rel_first in GUARD1_PATH_DISCOVERY_EXEMPT_DIRS


# ----------------------------------------------------------------------
# Guard 2 — llm_core never imports physics
# ----------------------------------------------------------------------
class TestGuard2LlmCoreSubjectAgnostic:
    def test_no_physics_imports_in_llm_core(self) -> None:
        files = list(_iter_python_files(LLM_CORE_ROOT))
        assert files, "llm_core/ has no .py files — guard cannot run"
        violations = _violations(files, forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert violations == [], "Guard 2 violations (llm_core/* must not import physics):\n" + "\n".join(
            f"  • {v} — violates Guard 2" for v in violations
        )


# ----------------------------------------------------------------------
# Guard 3 — teacher hot path never imports the organizational triplet
# ----------------------------------------------------------------------
class TestGuard3TeacherHotpathNoOrganizationalImports:
    def test_teacher_hotpath_clean(self) -> None:
        # Walk both physics/domain and physics/ingestion. Spec lines 3208-3221
        # list 12 specific modules; we scan everything under those two roots
        # for forward-compat (Phase 2/3 modules will populate naturally).
        files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT)) + list(
            _iter_python_files(PHYSICS_INGESTION_ROOT)
        )
        # Exclude the forbidden modules themselves — scanning them against
        # themselves would be incoherent.
        forbidden_paths = {
            PHYSICS_DOMAIN_ROOT / "scenario.py",
            _V3_ROOT / "subject_modules" / "physics" / "engine" / "rule_selector.py",
            _V3_ROOT / "subject_modules" / "physics" / "engine" / "target_resolution.py",
        }
        files = [f for f in files if f not in forbidden_paths]
        violations = _violations(files, forbidden_exact=TEACHER_HOTPATH_FORBIDDEN_EXACT)
        assert violations == [], (
            "Guard 3 violations (teacher hot path must not import "
            "scenario.py / rule_selector.py / target_resolution.py):\n"
            + "\n".join(f"  • {v} — violates Guard 3" for v in violations)
        )


# ----------------------------------------------------------------------
# Bootstrap is NOT scanned by Guards 1/2 (it lives outside path_discovery/llm_core)
# ----------------------------------------------------------------------
class TestBootstrapScopeExclusion:
    def test_bootstrap_not_scanned_by_guards_1_or_2(self) -> None:
        """Confirm bootstrap/ is structurally outside the audited roots.

        Guard 1 scopes to path_discovery/, Guard 2 to llm_core/. bootstrap/
        is a third top-level package; neither guard reaches into it. This
        test pins that scoping by enumerating the audited roots and
        asserting bootstrap/ is not under any of them.
        """
        bootstrap_files = list(_iter_python_files(BOOTSTRAP_ROOT))
        # bootstrap/ has stub __init__.py + container.py + settings.py
        assert bootstrap_files, "bootstrap/ should contain at least __init__.py"
        for bf in bootstrap_files:
            assert not bf.is_relative_to(PATH_DISCOVERY_ROOT)
            assert not bf.is_relative_to(LLM_CORE_ROOT)


# ----------------------------------------------------------------------
# Synthetic regression — guard catches violations rather than passing trivially
# ----------------------------------------------------------------------
class TestSyntheticRegressionGuard1Catches:
    def test_planted_violation_caught(self) -> None:
        """Plant a temp file in path_discovery/ that imports physics, run
        Guard 1's underlying scan, assert the violation is reported, then
        clean up. Confirms the guard mechanism actually catches violations.
        """
        regression_file = PATH_DISCOVERY_ROOT / "_REGRESSION_TEST.py"
        regression_file.write_text(
            "from prototype_v3.subject_modules.physics.domain.scenario import ScenarioDef\n",
            encoding="utf-8",
        )
        try:
            files = list(_iter_python_files(PATH_DISCOVERY_ROOT))
            assert regression_file in files
            violations = _violations(files, forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
            # The planted file MUST appear in the violations list
            matches = [v for v in violations if "_REGRESSION_TEST.py" in v]
            assert len(matches) == 1, (
                f"Expected 1 violation for the planted file; got {len(matches)}:\n"
                + "\n".join(f"  • {v}" for v in violations)
            )
            # And the message format includes file path, line number, module
            msg = matches[0]
            assert "_REGRESSION_TEST.py" in msg
            assert ":1" in msg  # line 1 of the planted file
            assert "prototype_v3.subject_modules.physics.domain.scenario" in msg
        finally:
            regression_file.unlink(missing_ok=True)


class TestSyntheticRegressionGuard2Catches:
    def test_planted_violation_in_llm_core_caught(self) -> None:
        regression_file = LLM_CORE_ROOT / "_REGRESSION_TEST.py"
        regression_file.write_text(
            "from prototype_v3.subject_modules.physics.domain import core_laws\n",
            encoding="utf-8",
        )
        try:
            files = list(_iter_python_files(LLM_CORE_ROOT))
            violations = _violations(files, forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
            assert any("_REGRESSION_TEST.py" in v for v in violations)
        finally:
            regression_file.unlink(missing_ok=True)


class TestSyntheticRegressionGuard3Catches:
    def test_planted_scenario_import_in_teacher_hotpath_caught(self) -> None:
        # Plant in physics/domain/ (a teacher-hotpath module location)
        regression_file = PHYSICS_DOMAIN_ROOT / "_REGRESSION_TEST.py"
        regression_file.write_text(
            "from prototype_v3.subject_modules.physics.domain.scenario import ScenarioDef\n",
            encoding="utf-8",
        )
        try:
            files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT)) + list(
                _iter_python_files(PHYSICS_INGESTION_ROOT)
            )
            forbidden_paths = {
                PHYSICS_DOMAIN_ROOT / "scenario.py",
                _V3_ROOT / "subject_modules" / "physics" / "engine" / "rule_selector.py",
                _V3_ROOT / "subject_modules" / "physics" / "engine" / "target_resolution.py",
            }
            files = [f for f in files if f not in forbidden_paths]
            violations = _violations(files, forbidden_exact=TEACHER_HOTPATH_FORBIDDEN_EXACT)
            assert any("_REGRESSION_TEST.py" in v for v in violations)
        finally:
            regression_file.unlink(missing_ok=True)


# ----------------------------------------------------------------------
# Forbidden-prefix matching semantics
# ----------------------------------------------------------------------
class TestForbiddenPrefixMatching:
    def test_exact_match_caught(self, tmp_path: Path) -> None:
        f = tmp_path / "a.py"
        f.write_text("import prototype_v3.subject_modules.physics\n", encoding="utf-8")
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert len(violations) == 1

    def test_subpackage_match_caught(self, tmp_path: Path) -> None:
        f = tmp_path / "a.py"
        f.write_text(
            "from prototype_v3.subject_modules.physics.domain import scenario\n",
            encoding="utf-8",
        )
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert len(violations) == 1

    def test_unrelated_import_not_caught(self, tmp_path: Path) -> None:
        f = tmp_path / "a.py"
        f.write_text(
            "from prototype_v3.shared_kernel.domain import QuantityRef\n"
            "import math\n"
            "from collections import deque\n",
            encoding="utf-8",
        )
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert violations == []

    def test_relative_imports_ignored(self, tmp_path: Path) -> None:
        f = tmp_path / "a.py"
        f.write_text("from .x import y\nfrom ..z import w\n", encoding="utf-8")
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert violations == []

    def test_lookalike_prefix_not_caught(self, tmp_path: Path) -> None:
        # `prototype_v3.subject_modules.physics_other` should NOT match the
        # `prototype_v3.subject_modules.physics` prefix — must require a
        # `.` boundary.
        f = tmp_path / "a.py"
        f.write_text(
            "from prototype_v3.subject_modules.physics_other import x\n",
            encoding="utf-8",
        )
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert violations == []

    def test_type_checking_import_caught(self, tmp_path: Path) -> None:
        # AST-based scan must catch imports inside `if TYPE_CHECKING:` too —
        # they're still violations of the design contract.
        f = tmp_path / "a.py"
        f.write_text(
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from prototype_v3.subject_modules.physics.domain import scenario\n",
            encoding="utf-8",
        )
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert len(violations) == 1


# ----------------------------------------------------------------------
# Performance — guard runs in under 2s on the full repo
# ----------------------------------------------------------------------
class TestPerformance:
    def test_full_guard_run_under_2_seconds(self) -> None:
        start = time.perf_counter()
        # Run all 3 guards back-to-back
        pd_files = list(_iter_python_files(PATH_DISCOVERY_ROOT))
        _violations(pd_files, forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        llm_files = list(_iter_python_files(LLM_CORE_ROOT))
        _violations(llm_files, forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        physics_files = list(_iter_python_files(PHYSICS_DOMAIN_ROOT)) + list(
            _iter_python_files(PHYSICS_INGESTION_ROOT)
        )
        _violations(physics_files, forbidden_exact=TEACHER_HOTPATH_FORBIDDEN_EXACT)
        elapsed = time.perf_counter() - start
        assert elapsed < 2.0, f"Guard run took {elapsed:.2f}s — exceeds 2.0s budget"


# ----------------------------------------------------------------------
# Failure-message format pin
# ----------------------------------------------------------------------
class TestFailureMessageFormat:
    def test_format_includes_file_line_and_module(self, tmp_path: Path) -> None:
        f = tmp_path / "offender.py"
        f.write_text(
            "# header\nimport math\nfrom prototype_v3.subject_modules.physics import x\n",
            encoding="utf-8",
        )
        violations = _violations([f], forbidden_prefix=PHYSICS_FORBIDDEN_PREFIX)
        assert len(violations) == 1
        msg = violations[0]
        assert str(f) in msg
        assert ":3" in msg  # Line 3 of the file (after `# header` and `import math`)
        assert "prototype_v3.subject_modules.physics" in msg


# ----------------------------------------------------------------------
# Sanity: ensure ZERO violations on the ACTUAL Phase 1 codebase
# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("root_name", "root", "forbidden_prefix"),
    [
        ("path_discovery", PATH_DISCOVERY_ROOT, PHYSICS_FORBIDDEN_PREFIX),
        ("llm_core", LLM_CORE_ROOT, PHYSICS_FORBIDDEN_PREFIX),
    ],
)
def test_phase_1_codebase_clean(
    root_name: str,
    root: Path,
    forbidden_prefix: str,
) -> None:
    """Top-level smoke: the ACTUAL repo state passes Guards 1 and 2 cleanly."""
    # Guard 1 (path_discovery) uses the narrowed scope; Guard 2 (llm_core)
    # has no exempt sub-dir, so use the unscoped iterator there.
    if root_name == "path_discovery":
        files = list(_iter_guard1_files(root))
    else:
        files = list(_iter_python_files(root))
    violations = _violations(files, forbidden_prefix=forbidden_prefix)
    assert violations == [], "\n".join(violations)
