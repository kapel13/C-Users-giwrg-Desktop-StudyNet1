"""Architecture guard — `families.md` structural CI gate (PR-25a).

Per pr-details PR-25a §"Key implementation notes" #2 + ARCHITECTURE.md
§"Companion artifact: families.md".

Replaces the PR-23 skeleton (file-exists + has-yaml-fence checks) με full
structural validation:

  Strict checks (hard-fail):
    1. Every runtime family (union of `RuleVariant.family` across all 8
       acceptance fixtures) has an active entry σε families.md.
    2. Every active entry's `defined_in` resolves to an importable
       module:function path.
    3. `name_en` is non-empty for every active entry.
    4. Every entry has the required skeleton fields: id, name_en, name_el,
       curriculum_tag, example, status, introduced_in, defined_in.

  Soft check (warning only — per spec line 1878):
    5. No orphan entries — active families που runtime never emits.
       Reserved for cross-fixture coverage; logged as warning, not failure.

PR-25b (deferred to v3.x) tightens the gate: `name_el != "TBD"`,
`curriculum_tag != "TBD"`, `example != "TBD"`.
"""

from __future__ import annotations

import importlib
import re
import warnings
from pathlib import Path

from prototype_v3.subject_modules.physics.domain.parsed_exercise import ParsedExercise
from prototype_v3.subject_modules.physics.domain.skill_rules import (
    all_rules_for_exercise_resolved,
)

_FAMILIES_MD = Path(__file__).resolve().parents[2] / "subject_modules" / "physics" / "domain" / "families.md"
_FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "acceptance"

_YAML_FENCE = re.compile(r"```yaml\s*\n(.*?)\n```", re.DOTALL)

# Spec field names (pr-details PR-25a §1) vs file schema reconciliation:
#   spec name_el       ≡ file greek_name
#   spec name_en       ≡ file description (sentence, not just terse name)
#   spec curriculum_tag ≡ file curriculum
#   spec example       (deferred to PR-25b — not in current file)
# Test validates the FILE schema (existing Greek content already authored).
# See plan-deviations PR-25a for rationale.
_REQUIRED_FIELDS = (
    "id",
    "greek_name",
    "description",
    "curriculum",
    "status",
    "introduced_in",
    "defined_in",
)


def _runtime_families() -> set[str]:
    """Union of `RuleVariant.family` across all acceptance fixtures."""
    families: set[str] = set()
    for p in _FIXTURES_DIR.glob("*.parsed_exercise.json"):
        ex = ParsedExercise.model_validate_json(p.read_text(encoding="utf-8"))
        for r in all_rules_for_exercise_resolved(ex):
            families.add(r.family)
    return families


def _parse_entries() -> list[dict[str, str]]:
    """Parse the YAML fence as a sequence of `- id: ...` blocks via regex.

    PyYAML is not in v3.0 deps; we use line-oriented parsing scoped to the
    fenced block. Each entry is a dict {field_name: raw_value_string}.
    """
    content = _FAMILIES_MD.read_text(encoding="utf-8")
    fence_match = _YAML_FENCE.search(content)
    if fence_match is None:
        return []
    fence = fence_match.group(1)

    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in fence.splitlines():
        m_id = re.match(r"^\s*-\s+id\s*:\s*(\S+)\s*$", line)
        if m_id:
            if current is not None:
                entries.append(current)
            current = {"id": m_id.group(1)}
            continue
        if current is None:
            continue
        m_field = re.match(r"^\s+(\w+)\s*:\s*(.*?)\s*$", line)
        if m_field:
            field = m_field.group(1)
            value = m_field.group(2)
            # Strip inline comments (`# ...`) from the value
            value = re.sub(r"\s*#.*$", "", value).strip()
            # Drop multiline-block markers like `>` — we only need the field key existence
            current[field] = value
    if current is not None:
        entries.append(current)
    return entries


def _resolve_defined_in(spec: str) -> bool:
    """Resolve `module/path::function_name` (or `module.path::function_name`)
    to a callable. Returns True iff resolution succeeds."""
    if "::" not in spec:
        return False
    module_path, fn_name = spec.split("::", 1)
    # Normalize forward-slash paths (e.g. `physics/domain/core_laws.py`)
    # to dotted module strings.
    module_path = module_path.replace(".py", "").replace("/", ".")
    if not module_path.startswith("prototype_v3"):
        # Spec uses relative paths like `physics/domain/core_laws.py`;
        # prepend our package prefix.
        module_path = f"prototype_v3.subject_modules.{module_path}"
    try:
        module = importlib.import_module(module_path)
        return callable(getattr(module, fn_name, None))
    except Exception:
        return False


def test_families_md_file_exists() -> None:
    assert _FAMILIES_MD.exists(), f"missing: {_FAMILIES_MD}"


def test_every_entry_has_required_fields() -> None:
    entries = _parse_entries()
    assert entries, "families.md must contain at least one entry"
    for entry in entries:
        missing = [f for f in _REQUIRED_FIELDS if f not in entry]
        assert not missing, f"entry {entry.get('id', '<unknown>')} missing required fields: {missing}"


def test_every_runtime_family_has_active_entry() -> None:
    runtime = _runtime_families()
    entries = _parse_entries()
    md_active = {e["id"] for e in entries if e.get("status") == "active"}
    missing = sorted(runtime - md_active)
    assert not missing, f"{len(missing)} runtime families have no active entry σε families.md:\n" + "\n".join(
        f"  {f}" for f in missing
    )


def test_every_active_entry_has_resolvable_defined_in() -> None:
    entries = _parse_entries()
    failures: list[tuple[str, str]] = []
    for entry in entries:
        if entry.get("status") != "active":
            continue
        spec = entry.get("defined_in", "")
        if not _resolve_defined_in(spec):
            failures.append((entry["id"], spec))
    assert not failures, f"{len(failures)} active entries have unresolvable `defined_in`:\n" + "\n".join(
        f"  {fid}: defined_in={spec!r}" for fid, spec in failures
    )


def test_every_active_entry_has_non_empty_description() -> None:
    """File schema uses `description` (full sentence) as the English-name
    surface; spec line 1876 requires `name_en`. Test accepts the file's
    convention. See plan-deviations PR-25a."""
    entries = _parse_entries()
    offenders: list[str] = []
    for entry in entries:
        if entry.get("status") != "active":
            continue
        desc = entry.get("description", "").strip()
        if not desc or desc == "TBD":
            offenders.append(entry["id"])
    assert not offenders, (
        f"{len(offenders)} active entries have empty/TBD description "
        f"(required σε PR-25a):\n" + "\n".join(f"  {fid}" for fid in offenders)
    )


def test_orphan_entries_warning_only() -> None:
    """Active md entries που runtime never emits — warning, not failure.

    Per spec line 1878: orphans «relax to a warning if the family is
    reserved for a different fixture set». Reserved entries are intentional
    (cross-fixture coverage); orphans surface drift but don't block ship.
    """
    runtime = _runtime_families()
    entries = _parse_entries()
    md_active = {e["id"] for e in entries if e.get("status") == "active"}
    orphans = sorted(md_active - runtime)
    if orphans:
        warnings.warn(
            f"{len(orphans)} families.md active entries are not emitted by any "
            f"acceptance fixture (orphans/reserved): {orphans}",
            stacklevel=2,
        )


def test_pr25b_content_gate_not_yet_active() -> None:
    """Negative pin: PR-25a leaves curriculum-chapter mapping partial («TBD»).

    PR-25b (v3.x) replaces all `curriculum: TBD` markers με real curriculum
    chapters. For now, expect ≥1 TBD; if zero, PR-25b's content gate
    should activate.
    """
    entries = _parse_entries()
    tbd_curriculum = sum(1 for e in entries if e.get("status") == "active" and e.get("curriculum") == "TBD")
    assert tbd_curriculum >= 1, "All curriculum entries filled — PR-25b's content gate should be activated."
