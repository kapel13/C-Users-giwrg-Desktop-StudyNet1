---
status: complete
date: 2026-05-04
reviewer: Claude (Opus 4.7, 1M context)
scope: full prototype_v3 code review reconciled against ARCHITECTURE.md + implementation/
branch: travel-analysis
HEAD: 24e98a3
test_signal: 1670 passed, 2 skipped, 19 xfailed (8m23s)
execution_plan: 2026-05-04-findings-plus-bfs-implementation-plan.md
  (unified plan that closes all 21 valid findings + 7 §8 docs findings; lives in this same
  `findings/` directory)
revisions:
  - 2026-05-04 — second-pass docs/ deep read added §8 (docs-level findings) + nuance updates to 1.1, 1.7, 2.1, 3.1, 3.4. Verdicts unchanged for all 22 §1–§3 findings (21 valid, 2.3 cosmetic-debatable).
  - 2026-05-05 — `execution_plan` cross-reference added to frontmatter so readers of this diagnostic doc can find the corresponding execution plan without external lookup.
---

# Post-implementation findings — prototype_v3 (2026-05-04)

> Recorded after full read of `prototype_v3/`, `ARCHITECTURE.md`, `implementation/implementation-plan.md`, `pr-details.md`, `migration-and-risks.md`, `testing-and-ci.md`, `reviews/lessons-learned.md` (23 entries), `reviews/plan-deviations.md` (32 entries).
>
> Methodology: 3 parallel sub-agents reviewed `path_discovery+shared_kernel`, `subject_modules/physics`, and `llm_core+bootstrap+interfaces+student-side stubs`. Findings then cross-checked against the spec and deviation log; ~70% of initial flags resolved as documented intentional decisions and removed from this report.
>
> **Authority**: per `implementation-plan.md §"How to use"`, ARCHITECTURE.md wins on disagreement until v3.0 ships. Findings flag where code disagrees with that authority.

---

## Process metadata

| Item | Value |
|---|---|
| Recorded | 2026-05-04, after `4aa6de3` (PR-26 ground-impact harmonization) and `0a31525` (PR-25a families.md gate) |
| Producer-side ship status | Functionally complete — Phases 0–6 all closed |
| Test gate | 1670 passed, 2 skipped, 19 xfailed in 503.02s |
| Architecture guards | 8/8 green |
| Open process gates | M2/M3/Phase-2 retrospective files still `status: pending` (per `plan-deviations.md` "Process drift" entry, deferred-by-approval) |

---

## §1. Critical / serious findings (real bugs, ship-affecting)

### 1.1 — `bootstrap/container.py:55` — `or "deferred"` shim defeats ARCH:4250

**Recorded**: 2026-05-04T19:52
**Revised**: 2026-05-04 (second-pass docs read — reclassified from "silent deviation" to "sanctioned-but-defective")
**Severity**: Critical (security/correctness)
**Spec authority**: `bootstrap/settings.py:11` ("RuntimeError defers to first LLM call per ARCH:4250"); `plan-deviations.md` PR-21-prep
**Code**: `prototype_v3/bootstrap/container.py:55`
```python
adapter: LLMAdapter = AnthropicAdapter(
    api_key=settings.llm_api_key or "deferred",
    ...
)
```
**Issue**: `AnthropicAdapter.__init__` validates the key as non-empty (anthropic_adapter.py:100-101). The `or "deferred"` substitutes a non-empty literal that passes the validation, so an empty `LLM_API_KEY` env produces an opaque 401 from Anthropic on first live call instead of the documented `RuntimeError`/`ValueError` early-fail.
**Fix**: drop the shim — `api_key=settings.llm_api_key` so the adapter raises immediately on empty key. Optionally add an explicit `RuntimeError` in `build_container` if `not settings.llm_api_key`.
**Plan-deviation entry**: `plan-deviations.md:658` (PR-21) — the shim is **documented as a deliberate workaround** to keep the adapter constructor validator happy when an empty key arrives via env. Status reclassified: **sanctioned-but-defective design** (defeats the early-fail semantic the deviation entry was meant to preserve), not a silent deviation. Fix still required; deviation entry should be amended to "replaced by hard early-fail in `build_container`".

---

### 1.2 — `bootstrap/settings.py:42` — `llm_api_key` leaks via default `__repr__`

**Recorded**: 2026-05-04T19:53
**Severity**: Critical (security)
**Spec authority**: silent on field-level secret discipline; this is general defensive hygiene
**Code**: `prototype_v3/bootstrap/settings.py:42`
```python
@dataclass(frozen=True)
class BootstrapSettings:
    llm_api_key: str
    ...
```
**Issue**: `repr(settings)` includes `llm_api_key` plaintext. With `LLM_DEBUG=true` (line 54) any logged settings dump leaks the key.
**Fix**: `from dataclasses import field` then `llm_api_key: str = field(repr=False)`.
**Plan-deviation entry**: none.

---

### 1.3 — `subject_modules/physics/domain/parsed_exercise.py:787-836` — Stage 3 reachability still stubbed

**Recorded**: 2026-05-04T19:54
**Severity**: Critical (gating layer is no-op)
**Spec authority**: `plan-deviations.md` PR-05 §"Stage 3 per-goal reachability is a stub":
> "PR-12 acceptance: replace the stub with the real BFS-frontier walk over `all_rules_for_exercise(exercise)`. Update `per_goal_outcome` to populate 'fallback' when goal unreachable."
**Code**: `parsed_exercise.py:820-822`
```python
for goal in exercise.goals:
    per_goal_outcome[goal.id] = "ready"
    blocking_fields[goal.id] = ()
```
**Issue**: PR-12 (`4836980`) shipped `skill_rules.all_rules_for_exercise_resolved` but did not wire it into Stage 3. Every goal is hard-coded to `"ready"`. The gating layer that should catch under-specified exercises is currently a no-op — `outcome_code` will never produce `"fallback"` from reachability.
**Fix**: implement the BFS-frontier walk per PR-05 deviation entry. Owed by PR-12, currently 14 commits stale.
**Plan-deviation entry**: PR-05 §"Stage 3 stub" — wiring delegated to PR-12, not honoured.

---

### 1.4 — `subject_modules/physics/domain/events.py:50-116` — three dispatcher branches kept as no-ops, contradicting explicit ARCHITECTURE.md instruction

**Recorded**: 2026-05-04T19:55
**Severity**: Critical (silent deviation per `plan-deviations.md` rules)
**Spec authority**: ARCHITECTURE.md lines 597-601:
> "These functions are not kept as no-ops because (a) their entire purpose was emission of facts now preloaded, (b) keeping them would create two sources of truth for the same fact, (c) the test suite is updated in lock-step."
**Code**: `events.py:50-56` (dispatcher routes APEX → `_apex_rules`, SAME_LEVEL → `_same_level_rules`); `events.py:59-69` (`_apex_rules` returns `()` with stale docstring); `events.py:106-116` (`_same_level_rules` returns `()` after a stale `if len(phases) < 2: raise ValueError(...)` that hard-fails on single-phase timelines).
**Issue**: The spec is explicit that these helpers should be DELETED, not kept as no-ops. The `len(phases) < 2` validation is now a trap: a single-phase timeline carrying a stray SAME_LEVEL event crashes the rule generator instead of being a no-op.
**Fix**: delete `_apex_rules` and `_same_level_rules`; collapse `event_constraints` to handle only GROUND_IMPACT (the only event with a remaining BFS rule, the signed-vy fallback). Update the dispatcher's `if`-chain accordingly.
**Plan-deviation entry**: none. This is a silent deviation.

---

### 1.5 — `subject_modules/physics/domain/events.py:7-9` — module docstring stale post-PR-26

**Recorded**: 2026-05-04T19:56
**Severity**: Serious (contract drift)
**Spec authority**: PR-26 ground-impact harmonization (`4aa6de3`); ARCHITECTURE.md §"Smart-givens preloading" lines 503-602
**Code**: `events.py:7-9`
```
APEX          — `vy|phase = 0`
GROUND_IMPACT — `y|phase = 0` (primary) + signed `vy = -sqrt(vm²-vx²)` (fallback)
SAME_LEVEL    — `dy|first→last = 0` (segment over full trajectory)
```
**Issue**: APEX `vy=0`, SAME_LEVEL `dy=0`, and GROUND_IMPACT `y=0` are all preloaded constants now (per `givens_preloader.PHASE_EVENT_CONSTANTS`); only the signed-vy rule remains as an actual emission. Docstring is the document-of-record for the file's contract.
**Fix**: rewrite the docstring to reflect actual emissions (only signed-vy remains; APEX/SAME_LEVEL/GROUND_IMPACT y=0 are preloaded).
**Plan-deviation entry**: none.

---

### 1.6 — `shared_kernel/domain/solver_state.py:70-85` — `merge()` does not strip overridden keys from `implied_keys`

**Recorded**: 2026-05-04T19:57
**Severity**: Serious (matcher contract violation)
**Spec authority**: ARCHITECTURE.md §"Smart-givens preloading" + `plan-deviations.md` PR-13e D5 ("PathDAG split: `initial_inputs` is split into `explicit_inputs` and `implied_inputs`. The matcher reads them separately so it can give differentiated feedback — omitting an explicit given is a student error, omitting an implied given is not")
**Code**: `solver_state.py:82-85`
```python
new_qs = dict(self.quantities)
for render_key, value in extras.items():
    new_qs[QuantityRef.from_render(render_key)] = value
return SolverState(quantities=new_qs, implied_keys=self.implied_keys)  # ← preserved verbatim
```
**Issue**: `_build_initial_state` correctly enforces `implied_keys = frozenset(implied.keys() - explicit.keys())` at construction (`generate_path_trees.py:109`). But `merge()` for per-goal overrides preserves `implied_keys` verbatim — if a per-goal `extra_known` overrides a previously-implied key, the new value is misclassified as implied.
**Fix**:
```python
overridden = {QuantityRef.from_render(k) for k in extras}
return SolverState(quantities=new_qs, implied_keys=self.implied_keys - overridden)
```
Plus a unit test that pins the behaviour.
**Plan-deviation entry**: none.

---

### 1.7 — Slope-frame force decomposition formula inconsistent with gravity decomposition (code AND spec defect)

**Recorded**: 2026-05-04T19:58
**Revised**: 2026-05-04 (second-pass — confirmed spec self-contradiction, not just code-vs-spec drift)
**Severity**: Serious (latent physics correctness; **spec self-contradiction**)
**Spec authority**: ARCHITECTURE.md line 1626 (which **explicitly asserts false consistency** with line 141 of `inclined_plane_laws.py`'s `gs = g·sin(phi)`); contradicts `inclined_path_geometry_rules` OD-2 convention at ARCHITECTURE.md:1648 ("ds > 0 when body moves down")
**Code**: `subject_modules/physics/domain/inclined_plane_laws.py:687,700`
```python
compute_fn=lambda *, fx, fy, phi: fx * cos_deg(phi) + fy * sin_deg(phi),  # fs forward
compute_fn=lambda *, fx, fy, phi: fx * sin_deg(phi) - fy * cos_deg(phi),  # fn forward
```
**Spec text** (ARCHITECTURE.md:1626):
> `fxi, fyi, phi → fsi   (fsi = fxi·cos(phi) + fyi·sin(phi); slope component, consistent with gs = g·sin(phi))`

**Spec self-contradiction**: the parenthetical "consistent with gs = g·sin(phi)" is mathematically false under OD-2. Substituting gravity (fx=0, fy=−g, with g the positive scalar) into the spec formula gives `fs = −g·sin(phi)`, the negative of `gs`. Either the spec formula is wrong (ARCHITECTURE.md:1626 needs editing) or the asserted consistency is wrong (the parenthetical needs editing); both cannot stand.
**Issue**: Under OD-2 (slope tilts down toward +x; +s = down-slope = `(cos φ, −sin φ)`), gravity (fx=0, fy=−g) projected on +s gives `+g·sin(φ)` ✓ matches `gs`. But the implemented formula `fx·cos(φ) + fy·sin(φ)` for the same gravity input gives `−g·sin(φ)` — i.e. it projects on `(cos φ, +sin φ)`, the **up-slope** direction. So `fs(weight)` and `gs` carry **opposite signs**.

Currently latent: gravity is decomposed via the separate `inclined_gravity_decomposition_rules` family (producing `gs`/`gn`), and arbitrary applied forces via `inclined_frame_force_decomposition_rules` (producing `fsi`/`fni`). They never compute the same physical quantity. But the slope-axis sum `fns = gs ± fs_friction + Σfsi` does combine them — a problem with a horizontal applied force on an incline will produce the wrong slope-axis Newton equation by the sign of the applied force's projection.

The test at `tests/physics/test_inclined_plane_laws.py:547-559` only verifies the formula self-consistently with degenerate angles (φ=0° and φ=90°), so the bug is not caught.
**Fix**: requires architectural decision before code change. Two options:
  (a) Flip the spec formula and implementation to `fs = fx·cos(φ) − fy·sin(φ)` and `fn = −fx·sin(φ) − fy·cos(φ)` (consistent with +s=down-slope, +n=into-surface convention used by gravity).
  (b) Document explicitly that `fs` is up-slope-positive AND reverse the sign at every consumer that mixes `gs` and `fs`.
Option (a) is preferred — it aligns one convention across all slope-frame quantities. Either way, add a non-degenerate test (e.g. φ=30°) that pins gs and fs(weight) to the same sign convention.
**Plan-deviation entry**: none.

---

## §2. Likely / quality findings

### 2.1 — `path_discovery/engines/numerical_bfs/discovery_engine.py:218` — `paths_saturated=True` for `max_paths=0`

**Recorded**: 2026-05-04T19:59
**Revised**: 2026-05-04 (second-pass — fix direction inverted: the **docstring** is wrong, not the code)
**Severity**: Likely (docstring vs code mismatch)
**Code**: docstring lines 55-57 say `False` when `max_paths==0`; line 218 evaluates `len(discovered) == cfg.max_paths and bool(queue)`, which is `0 == 0 and True` → `True`.
**Fix**: **update the docstring** to match the pinned semantic. Per `phase-1-foundation.md:75` the current `True`-on-`max_paths=0` behaviour is **deliberately pinned** ("True iff `len(paths) == max_paths AND queue` — pinned for max_paths=0 (also True), max_paths=N where queue empties first (False)"). The earlier draft proposing a `cfg.max_paths > 0` code guard would break the pinned contract.

### 2.2 — `discovery_engine.py:166-167` — `max_total_states` cap silently truncates without surfacing

**Recorded**: 2026-05-04T19:59
**Severity**: Likely (observability gap)
**Code**: when the visited cap fires, the loop breaks; remaining queue entries are dropped. `paths_saturated` is computed off `max_paths` only, not `max_total_states`.
**Fix**: add `states_saturated` flag or fold into `paths_saturated` semantics. ARCHITECTURE.md §"DiscoveryConfig" calls it "should never trigger in production"; if it does, callers need a signal.

### 2.3 — `subject_modules/physics/domain/energy_laws.py:408` — duplicated `dy_dy::` suffix in rule id

**Recorded**: 2026-05-04T20:00
**Severity**: Likely (cosmetic; ids are dedup keys)
**Code**: lines 380/389/398 use `_dy::{suffix}`; line 408 uses `_dy_dy::{suffix}`.
**Fix**: one-line edit.

### 2.4 — `subject_modules/physics/domain/dynamics_laws.py:198-206` — global `g` produced with per-segment id

**Recorded**: 2026-05-04T20:01
**Severity**: Likely (rule library bloat)
**Issue**: `gravity()` is a global `QuantityRef` but `weight_magnitude::g::start::end::b{body}` uses a segment-scoped id. A multi-segment body emits N copies of the same conceptual rule producing the same `g`. Eager dedup may collapse them by fingerprint, but the rule library size grows linearly with segment count for no reason.
**Fix**: emit once per body with a body-scoped id, or restrict to the first segment.

### 2.5 — `subject_modules/physics/ingestion/engine/prompt_builder.py:562-582` — `get_response_format()` emits OpenAI shape under Anthropic-only build

**Recorded**: 2026-05-04T20:02
**Severity**: Likely (dead code, misleading)
**Spec authority**: `plan-deviations.md` PR-04 (Anthropic-first; tool-use replaces JSON-schema response_format); `lessons-learned.md` 2026-04-30
**Code**: function exported in `__all__` returns OpenAI-style `response_format = {"type": "json_schema", "strict": True, ...}`; live path uses Anthropic tool-use instead.
**Fix**: delete the function or guard with `raise NotImplementedError("OpenAI deferred to v3.x; Anthropic uses tool-use")`.

### 2.6 — `interfaces/streamlit/app.py:41-44` — `@st.cache_resource` shares container + cumulative usage across Streamlit sessions

**Recorded**: 2026-05-04T20:03
**Severity**: Likely (multi-tenant unsafe)
**Code**: `_get_container()` is `@st.cache_resource`, so it persists across all sessions on a server. The cached container holds the API key and a single `cumulative_usage` counter. "Reset session" wipes everyone; key rotation requires server restart.
**Fix**: for single-teacher local Streamlit this is acceptable. Before any wider deploy, split cached client (immutable) from session-scoped usage state via `st.session_state`.

### 2.7 — `interfaces/streamlit/app.py:106-107` — `contextlib.suppress(Exception)` swallows render errors silently

**Recorded**: 2026-05-04T20:04
**Severity**: Likely (debuggability)
**Fix**: narrow the catch or surface via `st.warning`.

### 2.8 — `llm_core/anthropic_adapter.py:213-216` — `_split_system` mixes shapes when multiple system messages are passed

**Recorded**: 2026-05-04T20:05
**Severity**: Likely (edge case)
**Issue**: accumulator builds a `list[Any]` mixing strings and dict blocks. Anthropic's API rejects mixed shapes. No caller passes multiple system messages today; tighten with `assert len(system_msgs) <= 1`.

---

## §3. Quality / maintainability

### 3.1 — Three different zero-guards across modules

**Recorded**: 2026-05-04T20:06
**Revised**: 2026-05-04 (second-pass — added 4th `_ZERO_GUARD` location AND noted the canonical constant **already exists** but is unused)
- `_ZERO_GUARD = 1e-12` shared in `core_laws/dynamics_laws/inclined_plane_laws` **and `events.py:28` (4th occurrence missed in initial pass)**
- raw `1e-12` literal in `energy_laws.py:80,85`
- raw `1e-12` literal in `interaction_rules.py:295,321`
- **canonical `DIVISION_ZERO_GUARD = 1e-12` already exists at `shared_kernel/domain/numeric.py:42`** but no module imports it
**Fix**: import `DIVISION_ZERO_GUARD` from `shared_kernel.domain.numeric` everywhere; delete all 4 `_ZERO_GUARD` module-locals and the 4 raw literals. Earlier draft "promote one canonical constant" is ambiguous — the canonical constant is already promoted; the work is to **adopt** it.

### 3.2 — `numeric.safe_div` raises `ValueError` caught broadly by BFS

**Recorded**: 2026-05-04T20:07
**Code**: `discovery_engine.py:193` catches `ValueError` to skip rules. Any unrelated `ValueError` from a buggy `compute_fn` (typo, KeyError-via-kwargs) is masked as "rule skipped".
**Fix**: introduce `class RuleSkipped(Exception)` in `shared_kernel.exceptions`; raise that from `safe_div` and division-guard paths; catch only `RuleSkipped` in BFS.

### 3.3 — `quantity_ref.py` — `from_render` rejects `|` in input but not in `name` at construction

**Recorded**: 2026-05-04T20:07
**Issue**: a `QuantityRef(name="a|b", ...)` would silently break round-trip.
**Fix**: defensive `__post_init__` checking `"|" not in self.name`.

### 3.4 — `llm_core/correction_store.py` (generic) is dead code

**Recorded**: 2026-05-04T20:08
**Revised**: 2026-05-04 (second-pass — confirmed `migration-and-risks.md` ALSO states the wrapper-delegation lie)
**Issue**: imported nowhere except the `llm_core/__init__.py:30` re-export; physics wrapper (`subject_modules/physics/ingestion/correction_store.py`) does not delegate to it (full reimplementation: `PhysicsCorrectionStore` line 186, `CorrectionStoreFull` line 98). ARCHITECTURE.md §"correction_store.py" presents the generic class as the foundation, but the physics wrapper actually reimplements the entire data layer. **`migration-and-risks.md:79` ALSO states physics correction_store "wraps generic `llm_core.correction_store`"** — a second doc echoing the same false claim.
**Fix**: either wire the delegation per spec, or delete the generic class **and** update both ARCHITECTURE.md §"correction_store.py" AND `migration-and-risks.md:79`. Doc fix is non-trivial — two documents drift, not one.

### 3.5 — `interfaces/cli/generate_path_trees.py` — exit code 3 documented but never produced

**Recorded**: 2026-05-04T20:09
**Code**: line 25 documents exit 3 for orchestration error; uncaught exceptions surface as Python tracebacks instead.
**Fix**: wrap the orchestration call in `try/except` and `sys.exit(3)` on failure.

### 3.6 — 11 `families.md` orphan entries (warning-only by design)

**Recorded**: 2026-05-04T20:09
**Code**: `tests/architecture/test_families_md.py::test_orphan_entries_warning_only` — entries declared in `families.md` but not emitted by any acceptance fixture. Per `pr-details.md` PR-25a, these are reserved/v3.x scope.
**Fix**: tag each individually as `STATUS: reserved-for-v3.x` in `families.md` so the warning becomes a visible inventory of deferred families rather than ambient noise.

### 3.7 — Process drift: M2/M3/Phase-2 milestone files still `status: pending`

**Recorded**: 2026-05-04T20:10
**Spec authority**: `plan-deviations.md` "Process drift — M2 / M3 / Phase-2 retrospective never filled at cutover" — explicitly approved deferral, but with the warning: "Future milestone gates (M4 onward) MUST be walked at cutover — this drift cannot be allowed to compound."
**Note**: M4–M7 are now functionally closed (PR-24/25a/26 shipped). All seven milestone files plus Phase-2 retro should be walked retroactively or the cadence formally amended in a single sweep.

---

## §4. Items previously suspected but RE-CONFIRMED as intentional (withdrawn from defect list)

These were initial flags that the spec read resolved. Recorded here so future reviewers don't re-discover them:

| Initial flag | Why intentional | Spec source |
|---|---|---|
| `_is_retryable` only checks HTTP `status_code`, ignoring `APIConnectionError`/`APITimeoutError` | Explicitly: "Retry uses `anthropic.APIStatusError`. Same retryable set: {429, 500, 502, 503, 504}" | `plan-deviations.md` PR-04 |
| 4 attempts / 3 retries with [1, 2, 4]s backoff | Reading B canonical exponential interpretation | `plan-deviations.md` PR-04 §"Backoff Reading B" |
| Anthropic-first; `claude-opus-4-7`; `llm_api_key` field name | User-approved deviation from §RQ-8 | `plan-deviations.md` PR-04 |
| `enable_prompt_cache=True` default | 37% cost saving spot-check decision | `plan-deviations.md` PR-21 + spot-check 2026-05-02 |
| `openai_adapter.py` is docstring-only | OpenAIAdapter deferred to v3.x | `plan-deviations.md` PR-04 |
| `shared_kernel/contracts/*.py` empty | Student-side contracts deferred | `implementation-plan.md` §7 |
| `scenario.py` empty `SCENARIOS = {}` | Architecture rule #3: teacher hot-path never imports scenario | `implementation-plan.md` §1 |
| `path_discovery/application/dto.py` empty | Ingestion DTOs ship in `physics/ingestion/application/dto.py` (8:1 spec ratio) | `plan-deviations.md` PR-18 |
| `Container` typed as `dict[str, Any]` in PR-19/20 orchestrators | Forward-compat with PR-21 TypedDict | `plan-deviations.md` PR-19, PR-20 |
| `encounter_simple.alpha` permanent xfail | Out-of-scope v3.0 (2-unknown simultaneous) | `plan-deviations.md` PR-13 |
| Live-LLM regression on PR-15b's 6 archetypes deferred to M4 | Chicken-and-egg with PR-19 | `plan-deviations.md` PR-15b |
| Bootstrap stub docstrings (Anthropic-first / `max_paths`) | Already refreshed 2026-05-02 | `plan-deviations.md` PR-21-prep |
| Stage 3 reachability stubbed in PR-05 | Per spec, stub-by-design at PR-05; **but** wiring was owed by PR-12 — see §1.3 above for the residual debt |

---

## §5. Recommended action order

| When | Items | LOC |
|---|---|---|
| **Today (code)** | 1.1, 1.2, 1.4, 1.6 | < 30 |
| **Today (docs)** | 1.5 (events.py docstring), 2.1 (BFS docstring), 8.1 (ARCH:1626 spec self-contradiction), 8.2 (`migration-and-risks.md:79`), 8.3 (`testing-and-ci.md:96`), 1.1 deviation-entry amendment | < 50 lines of prose |
| **This week** | 1.3 (Stage 3 wiring), 1.7 (slope-frame convention — spec edit + non-degenerate test) | ~150 |
| **Backlog** | 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 3.1–3.7, 8.4 (extra `except Exception:` catches), 8.5 (`evaluate_submission.py` import-time raise) | ~400 |

---

## §6. Verdict

The producer-side ship is **functionally complete and structurally sound**. The reconciliation against ARCHITECTURE.md and the deviation log resolved ~70% of initial flags as documented intentional decisions — an unusually high signal-to-noise ratio that reflects the project's discipline (architecture invariants live, deviations logged in chronological order).

The 7 critical findings split as:
- **3 trivial hygiene/security fixes** (1.1, 1.2, 1.5) — ship today. **1.1 reclassified after second-pass docs read** as sanctioned-but-defective (the shim is in `plan-deviations.md:658`); deviation entry needs amendment alongside the code fix.
- **2 deviations** (1.4 silent vs spec, 1.6 silent vs own docstring) — bugs by the deviation log's own rules; ship today.
- **1 genuine work-not-done** (1.3) — Stage 3 reachability owed by PR-12, currently a no-op gating layer.
- **1 latent physics correctness concern** (1.7) — slope-frame convention split. **Second-pass confirmed this is a spec self-contradiction at ARCHITECTURE.md:1626**, not just code-vs-spec drift; the spec edit is on the critical path before the code fix.

**Second-pass docs read added §8 (5 docs-level findings)**, with one upgrade to "today" priority: ARCH:1626 spec self-contradiction (§8.1) is the same defect surface as 1.7 and must be edited in lock-step.

Test suite green at 1670/1670. CI guards green. Architecture warnings (orphan families) are warning-only by design.

**Execution plan**: see `2026-05-04-findings-plus-bfs-implementation-plan.md` (same `findings/`
directory) for the unified 5-phase plan that closes all 28 findings (21 valid §1–§3 + 7 §8 docs;
finding 2.3 explicitly skipped as cosmetic-consistent) along with the BFS path-explosion
mitigation work (Option A′-alone + Rich DAG model). Total budget: 7-9 working days.

---

## §7. Reviewer notes for next pass

- Slope-frame convention (1.7) needs a non-degenerate fixture-driven test before the next M4 live-mode validation. Recommend φ=30° gravity + horizontal applied force as the canonical case. **The spec edit at ARCHITECTURE.md:1626 (§8.1) MUST land in the same PR as the code change** — otherwise the next reviewer will re-flag it.
- After 1.4 ships, the `events.py` test suite (`tests/physics/test_events.py`) needs to drop the corresponding APEX/SAME_LEVEL no-op assertions in the same PR; otherwise the test suite goes red on the function deletion.
- Stage 3 wiring (1.3) is a real PR-sized chunk (rule-frontier walk + per-goal `fallback` outcome + tests). Consider PR-26.1 or a dedicated PR-12.1 follow-up.
- The orphan-families catalogue (3.6) doubles as a v3.x scope inventory — a 30-minute pass tagging each entry pays back during recognizer/matcher cycle planning.
- Second-pass docs sweep (§8) revealed Phase-2 retrospective is empty — that retro is exactly where 1.7 / §8.1 should have been caught. Recommend filling it as part of the §3.7 sweep.

---

## §8. Docs-level findings (second-pass, 2026-05-04 docs/ deep read)

These were uncovered after re-reading `plan-deviations.md`, `lessons-learned.md`, milestone files, retrospectives, spot-checks, `testing-and-ci.md`, `migration-and-risks.md`, and targeted re-reads of `ARCHITECTURE.md`. They are **not duplicates of §1–§3** — they live in documentation, not in the code.

### 8.1 — ARCHITECTURE.md:1626 — spec self-contradiction (slope-frame consistency claim is mathematically false)

**Severity**: Critical (spec defect, not code defect)
**Spec authority**: ARCHITECTURE.md:1626 (the line **is** the authority being challenged); ARCHITECTURE.md:1648 (OD-2: "ds > 0 when body moves down")
**Issue**: ARCHITECTURE.md:1626 asserts:
> `fsi = fxi·cos(phi) + fyi·sin(phi); slope component, consistent with gs = g·sin(phi)`
The parenthetical "consistent with `gs = g·sin(phi)`" is mathematically false under OD-2. Substituting gravity (`fx=0, fy=−g` with `g` the positive scalar) into the spec formula gives `fs = −g·sin(phi)`, the **negative** of `gs`. The two cannot be consistent.
**Fix**: edit ARCHITECTURE.md:1626 in lock-step with the §1.7 code fix. Two options: (a) flip the spec formula to `fsi = fxi·cos(phi) − fyi·sin(phi)` and document +s = down-slope; (b) drop the "consistent with gs" claim and explicitly document that `fs` is up-slope-positive while `gs` is down-slope-positive (worse — perpetuates the convention split).
**Cross-ref**: §1.7. The spec edit MUST land alongside the code change.

### 8.2 — `migration-and-risks.md:79` — false delegation claim about correction_store

**Severity**: Serious (doc drift)
**Issue**: Line 79 states the physics correction_store "wraps generic `llm_core.correction_store`". Reality: full reimplementation in `subject_modules/physics/ingestion/correction_store.py` (cross-ref §3.4). Two docs (this one + ARCHITECTURE.md §"correction_store.py") repeat the same false claim.
**Fix**: edit `migration-and-risks.md:79` in lock-step with §3.4 resolution. Either delete the line (if the generic class is removed) or rewrite to reflect actual delegation (if wired).

### 8.3 — `testing-and-ci.md:96` — Guard 1 description not updated post-PR-18

**Severity**: Quality (doc drift)
**Issue**: Guard 1 description at `testing-and-ci.md:96` still lists `path_discovery/application/use_cases/` as scanned. PR-18 (`plan-deviations.md:499-529`) narrowed Guard 1's scope and the `path_discovery/application/dto.py` shipped empty (subject DTOs ship in physics — confirmed in §4 of this report). The doc was not refreshed.
**Fix**: edit `testing-and-ci.md:96` to match PR-18 narrowed scope.

### 8.4 — Additional bare `except Exception:` catches beyond §2.7

**Severity**: Likely (debuggability)
**Code**: `interfaces/streamlit/_render_dag.py:78` (graphviz fallback — at least logs); `interfaces/streamlit/_render_llm.py:120` (`_render_raw_payload` — silent JSON-decode degradation, no diagnostic).
**Issue**: §2.7 only flagged `app.py:106-107`. The render-helper modules carry the same anti-pattern with worse degradation behaviour in `_render_llm.py:120`.
**Fix**: narrow catches to specific exception types; surface decode errors via `st.warning`. Bundle with §2.7.

### 8.5 — `interfaces/cli/evaluate_submission.py:7` — module-level `raise NotImplementedError`

**Severity**: Likely (production-path stub)
**Issue**: The module raises at import time (line 7), not at invocation. Any auto-discovery (test collection, argparse subcommand registration) crashes on import rather than on the missing command. Compare with `openai_adapter.py` which is **docstring-only** per `plan-deviations.md` PR-04 — that's the correct deferral pattern. `evaluate_submission.py` does not match it.
**Fix**: convert to docstring-only deferral matching `openai_adapter.py`, or move the `raise` inside a `main()` function so import is side-effect-free.

### 8.6 — Phase-2 retrospective file is empty

**Severity**: Process drift (cross-ref §3.7)
**Issue**: `reviews/retrospectives/phase-2-physics-domain.md` is empty (no calibration data, no sign-convention section). Phase 2 is exactly where §1.7 / §8.1 should have been caught — the retrospective would have been the natural surface for it.
**Fix**: fill as part of the §3.7 retro sweep. The slope-frame sign-convention discussion belongs there.

### 8.7 — Milestone files (M2/M3/M4–M7) do not record any of the §1 critical findings as "known defects"

**Severity**: Process observation (not a defect — confirms the findings are real)
**Note**: Re-read of all milestone files confirms none of them list 1.1–1.7 as accepted-with-defect. This rules out "they were known and waived"; they are genuine residue. Strengthens the §6 verdict that 1.4/1.6 are **silent** deviations and 1.7 is genuinely missed by the gating cadence.
