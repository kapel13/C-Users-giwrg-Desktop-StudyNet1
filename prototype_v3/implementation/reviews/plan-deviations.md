# Plan deviations log

> Permanent record of every place where the implementation deviates from
> `pr-details.md` / `implementation-plan.md` / `ARCHITECTURE.md`.
>
> Each entry: PR number, what was changed, why, what (if anything) the spec
> says about implementer discretion, and any follow-up implication.
>
> **Rule**: a deviation here is OK only if (a) the spec explicitly leaves
> the choice to the implementer, OR (b) it is approved by the user via
> chat-level review. Silent deviations not recorded here are bugs.

---

## Format

```
## PR-NN — <one-line title>

**Spec source**: `pr-details.md` PR-NN §<note number>, or `ARCHITECTURE.md §X`
**What the spec says**: <quote or paraphrase>
**What we did**: <description>
**Why**: <rationale>
**Spec sanction**: explicit / implicit / approved-by-user
**Implications / follow-up**: <any downstream PR or doc that needs to know>
```

Categories:
- **explicit**: spec says "implementer's call" or "pick one, document the choice"
- **implicit**: spec is silent; we made a defensible choice
- **approved-by-user**: deviation discussed and approved in chat-level review

---

## Entries

<!-- Append new entries at the bottom. Oldest at top. -->

## PR-03 — Delete `goal_reaching.py` instead of keeping a one-line shim

**Spec source**: `pr-details.md` PR-03 §3 — «`goal_reaching.py` becomes a one-liner or is collapsed — implementer's call. Document in the file header.»
**What the spec says**: Implementer's call between (a) one-line shim wrapping `state.has(goal)` or (b) collapsing the file entirely.
**What we did**: Deleted the file. The BFS calls `state.has(goal)` inline.
**Why**: One of the four explicit RQ-2 changes is "Goal check is now `state.has(goal)`, not `goal_reached(state, exercise.goal)`." A 1-line shim that re-wraps a primitive method adds an indirection without value. Deletion makes the v2→v3 contract change visible at the import-graph level.
**Spec sanction**: explicit (spec offers both options as implementer's call)
**Implications / follow-up**: Documented in `path_discovery/engines/numerical_bfs/__init__.py` docstring.

## PR-03 — `numeric.py` ships in PR-03, not as a separate sub-PR or back-port to PR-01

**Spec source**: `pr-details.md` PR-03 §6 — «3-line addition to PR-01 (or a minimal follow-up file in this PR — implementer's call, document in PR description).»
**What the spec says**: Implementer's call between (a) back-porting to PR-01 or (b) shipping in PR-03.
**What we did**: Shipped in PR-03 as `shared_kernel/domain/numeric.py`. PR-01 stayed closed.
**Why**: PR-01 is already merged on the branch; reopening it would either break the «one PR per concern» rule (§4.1) or require force-pushing a merged commit. Shipping `numeric.py` alongside the BFS keeps both consumers (BFS engine + future matcher per §IBD-4) in one reviewable diff.
**Spec sanction**: explicit
**Implications / follow-up**: `numeric.py` exports `is_finite_number`, `quantities_equal`, `QUANTITY_REL_TOL`, `QUANTITY_ABS_TOL`. PR-24 uses `quantities_equal()` for fixture assertions per §IBD-4.

## PR-03 — `derivation_fingerprint` exposed as public function (no leading underscore)

**Spec source**: `ARCHITECTURE.md` §"Cycle detection — derivation fingerprint, not state signature" shows it as `_derivation_fingerprint` in v2.
**What the spec says**: Carried over from v2 verbatim. v2 named it with leading underscore (`_derivation_fingerprint`) suggesting module-private use.
**What we did**: Exposed as `derivation_fingerprint` (no underscore) and re-exported from the package `__init__.py`.
**Why**: The function is conceptually part of the BFS engine's stable contract — future tests (e.g. PR-04b architecture guard, future matcher) may want to assert fingerprint equivalence directly. Making it public via the package signals intentional reuse; keeping the leading underscore would force callers to import from the deep module path. v2's `_` was a habit, not a contract.
**Spec sanction**: implicit (spec is silent on naming convention)
**Implications / follow-up**: None expected. If a future PR finds it needs a private variant for some optimization, that's a local change.
