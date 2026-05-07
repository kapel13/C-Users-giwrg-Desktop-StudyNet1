---
status: design
date: 2026-05-08
author: Claude (Opus 4.7, 1M context)
scope: Sprint 3 execution plan — BFS A′-alone + Rich DAG model. Detailed step-by-step
       implementation guide derived from the unified plan §6 + §14 + the BFS spot-check
       §0.B Phase 0 results.
branch: travel-analysis
HEAD_at_planning: a33d9de
prerequisites:
  - findings/2026-05-04-findings-plus-bfs-implementation-plan.md (master plan, §6 + §14)
  - findings/2026-05-04-post-implementation-review.md (findings 2.1 + 2.2 closed by PR-BFS-1)
  - spot-checks/2026-05-04-bfs-path-explosion-mitigation.md (design + §0.B Phase 0 validation)
  - PR-A3 ✅ (clean implied_keys flow)
  - PR-A4 ✅ (RuleSkipped exception model)
  - PR-A6 ✅ (correct slope-frame physics)
  - Phase 0 BFS spike ✅ (1818× headroom validated)
total_estimated_effort: 9-12 working hours across 2 sessions
findings_closed: 2.1, 2.2 (auto-subsumed by new PathTree shape)
---

# Sprint 3 Execution Plan — BFS A′-alone + Rich DAG model

> **Purpose of this document**: persist the step-by-step execution plan for Sprint 3
> as a standalone reference. The unified plan §6 contains the high-level spec; this
> document contains the **per-step implementation order**, **decision points already
> resolved**, **risk mitigations**, and **validation gates**. Use as the entry point
> when picking up Sprint 3 work in a future session.

---

## §1. Status snapshot at planning time

```
✅ Sprint 0: 4/5 sealed (0.A, 0.B, 0.C-no, 0.D | 0.E pending)
✅ Sprint 1: 6/6 PRs (A1, A2, A3, A4, A5, A6) | findings 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
                                                  3.1 partial, 3.2, 3.3, 8.1, 8.3 closed
✅ Sprint 2: 2/2 (Phase 0 spike + PR-B1) | finding 1.3 closed
⏸️ Sprint 3: 0/2 — DESIGNED, READY TO EXECUTE
⏸️ Sprint 4: cleanup
```

**14 of 22 valid findings closed** (plus 7 §8 docs findings). Sprint 3 closes 2 more
(2.1 + 2.2). Sprint 4 closes the remaining ~13 quality + maintainability + docs items.

**No blockers**: every prerequisite for Sprint 3 has shipped.

---

## §2. Sprint 3 = two PRs in lockstep

**Why lockstep, not separate sprints**: PR-BFS-1's `merge_dags()` consumes the
`RuleNode` / `ActivationContext` shapes defined in PR-DAG-1. Shipping in different
sprints would require a shim or a refactor pass between them. Lockstep means **same
sprint, same branch, two commits**, with PR-DAG-1 first (so PR-BFS-1's new code calls
into already-shipped data shapes).

### PR-DAG-1 — Rich DAG model + Streamlit renderer (~370-470 LOC, 4-6h)

**Goal**: replace the flat `PathDAG.dependencies: Mapping[str, frozenset[str]]` with a
rich `nodes: Mapping[str, RuleNode]` map carrying per-rule semantic context. Backward
compat properties (`rules`, `dependencies`) preserve the legacy interface.

**Spec**: §14 of unified implementation plan (§14.A through §14.F binding spec).

### PR-BFS-1 — A′-alone at-finalization dedup (~340 LOC, 4-6h)

**Goal**: collapse orphan permutation explosion via `frozenset(contributing_rules)`
fingerprint dedup at path finalization. Validated empirically by Phase 0 spike
(1818× headroom at proposed `cap=20_000`).

**Spec**: unified plan §6 PR-BFS-1 + §1.A rationale + §11 (B/F deferred).

---

## §3. Decisions already sealed (do not re-litigate)

| Decision | Choice | Sealed in |
|---|---|---|
| A′+B layered fallback vs A′-alone | A′-alone (B drops, runtime savings only) | §1.A unified plan |
| `cap=20_000` cloud-first vs split | Single cap=20_000 everywhere | §6 PR-BFS-1 |
| `RuleNode.alternative_activations` semantic | Disjunction (any-route satisfies) | §14.B + §14.D |
| `_dedupe_routes` invariant | Pairwise incomparable routes only | §14.E |
| `ActivationContext` positional vs relational | Relational (`contributing_layer_min` only as informational hint) | §14.A |
| `consumes_from` quantity-level edges | Yes — per-edge labels | §14.C |
| Phase 0 collapse-factor hypothesis | Validated empirically: min=181×, max=1000× | spot-check §0.B |
| Streamlit Diagnostics panel for `blocking_fields` | Owned by PR-C1 of Sprint 4 (not PR-BFS-1) | unified plan §7 |

---

## §4. PR-DAG-1 — step-by-step

**Estimated**: 4-5 hours wall-time including tests + Streamlit + commit.

### Step 1 — Add `ActivationContext` + `RuleNode` dataclasses (~30 min)

**File**: `prototype_v3/path_discovery/domain/path_dag.py`

Add at top of file (after imports, before existing `PathDAG`):

```python
@dataclass(frozen=True)
class ActivationContext:
    """Conditions required for a rule to fire at the moment it is consumed.

    All four prereq sets are conjunctive; across `RuleNode.activation` and
    `RuleNode.alternative_activations` they are disjunctive (any route
    satisfying its conjunction activates the rule). See §14.A of unified plan.
    """
    contributing_prereqs: frozenset[str]
    orphan_prereqs: frozenset[str]
    explicit_inputs_needed: frozenset[str]
    implied_inputs_needed: frozenset[str]
    contributing_layer_min: int  # informational hint only

@dataclass(frozen=True)
class RuleNode:
    """A single rule firing within a PathDAG, with semantic context.

    See §14.B of unified plan for the binding spec.
    """
    rule_id: str
    family: str
    formula_text: str
    role: Literal["contributing", "orphan"]
    produces: str
    consumes: tuple[str, ...]
    activation: ActivationContext
    alternative_activations: tuple[ActivationContext, ...]
    feeds_into: frozenset[str]

    @property
    def all_routes(self) -> tuple[ActivationContext, ...]:
        return (self.activation,) + self.alternative_activations
```

**Verify**: import + run `pytest prototype_v3/tests/path_discovery/test_path_dag.py -q`
to confirm no breakage from the new dataclasses.

### Step 2 — Augment `PathDAG` with `nodes` + `consumes_from` + backward-compat (~45 min)

**File**: same.

```python
@dataclass(frozen=True)
class PathDAG:
    nodes: Mapping[str, RuleNode]
    contributing_rules: frozenset[str]
    consumes_from: Mapping[str, Mapping[str, str]]  # rule_id → {qty_render: producer_id}
    explicit_inputs: frozenset[str]
    implied_inputs: frozenset[str]

    @property
    def rules(self) -> frozenset[str]:
        """Backward-compat: legacy callers expect `dag.rules` as frozenset of variant_ids."""
        return frozenset(self.nodes.keys())

    @property
    def dependencies(self) -> Mapping[str, frozenset[str]]:
        """Backward-compat: derive flat rule→{rule_ids that feed it} map from
        `consumes_from`. Legacy callers that did `dag.dependencies[rule_id]`
        continue to work.
        """
        return {
            rid: frozenset(self.consumes_from.get(rid, {}).values())
            for rid in self.nodes
        }
```

**Critical**: existing tests calling `dag.rules` and `dag.dependencies` must continue
to pass. Run `tests/path_discovery/` after this step.

### Step 3 — Implement `merge_dags()` + `_dedupe_routes()` helpers (~60 min)

**File**: same.

```python
def merge_dags(existing: PathDAG, incoming: PathDAG) -> PathDAG:
    """Merge two PathDAGs that share the same `frozenset(contributing_rules)`
    fingerprint. Used by PR-BFS-1's at-finalization dedup. See §14.E."""
    merged_nodes: dict[str, RuleNode] = dict(existing.nodes)

    for rule_id, new_node in incoming.nodes.items():
        if rule_id not in merged_nodes:
            # Novel orphan from incoming — copy verbatim
            merged_nodes[rule_id] = new_node
            continue

        old_node = merged_nodes[rule_id]
        combined_routes = old_node.all_routes + new_node.all_routes
        deduped = _dedupe_routes(combined_routes)
        merged_nodes[rule_id] = replace(
            old_node,
            activation=deduped[0],
            alternative_activations=deduped[1:],
        )

    return PathDAG(
        nodes=merged_nodes,
        contributing_rules=existing.contributing_rules,
        consumes_from={**existing.consumes_from, **incoming.consumes_from},
        explicit_inputs=existing.explicit_inputs | incoming.explicit_inputs,
        implied_inputs=existing.implied_inputs | incoming.implied_inputs,
    )

def _dedupe_routes(
    routes: tuple[ActivationContext, ...],
) -> tuple[ActivationContext, ...]:
    """Keep pairwise-incomparable routes only. Drop dominated/duplicate."""
    keep: list[ActivationContext] = []
    for r in routes:
        if any(_is_subset(k, r) for k in keep):
            continue  # r is dominated by something we already kept
        keep = [k for k in keep if not _is_subset(r, k)]  # remove now-dominated
        keep.append(r)
    return tuple(keep)

def _is_subset(a: ActivationContext, b: ActivationContext) -> bool:
    """`a`'s prereqs ⊆ `b`'s prereqs across all 4 fields."""
    return (
        a.contributing_prereqs <= b.contributing_prereqs
        and a.orphan_prereqs <= b.orphan_prereqs
        and a.explicit_inputs_needed <= b.explicit_inputs_needed
        and a.implied_inputs_needed <= b.implied_inputs_needed
    )
```

**Verify**: write a quick smoke test for `_dedupe_routes` with hand-crafted contexts
to confirm dominance pruning works.

### Step 4 — Augment `build_dag()` to produce RuleNode + ActivationContext (~60 min)

**File**: same `path_dag.py`. The existing `build_dag(steps, initial_state, goal)` must
be augmented to populate the new fields.

**Algorithm**:
1. First pass: build `produced_by: dict[QuantityRef, str]` mapping each quantity to
   the rule_id that produced it (within this path).
2. Second pass: for each step, build `RuleNode`:
   - `consumes` = render strings of step's `rule_needs`
   - `consumes_from` entry for this rule = `{need_render: produced_by_or_initial}`
   - `role` = "contributing" if `rule_id in contributing_rules` else "orphan"
   - `activation` = single ActivationContext computed from prereqs:
     - `contributing_prereqs` = producers of needs that are contributing rules
     - `orphan_prereqs` = producers of needs that are orphan rules
     - `explicit_inputs_needed` = needs that come from `explicit_inputs`
     - `implied_inputs_needed` = needs that come from `implied_inputs`
     - `contributing_layer_min` = max layer of contributing prereqs (0 if none)
   - `alternative_activations` = `()` initially (only populated by `merge_dags`)
   - `feeds_into` = rules in this path that consume this rule's `produces`

**Cost**: O(N · max_needs) where N = path length. Same order as existing `build_dag`.

### Step 5 — Update `path_tree_io.py` JSON serialization (~30 min)

**File**: `prototype_v3/path_discovery/domain/path_tree_io.py`

Augment serialization:
- Each `RuleNode` → `{rule_id, family, formula_text, role, produces, consumes, activation: {...}, alternative_activations: [...], feeds_into: [...]}`
- Each `ActivationContext` → `{contributing_prereqs: [...], orphan_prereqs: [...], explicit_inputs_needed: [...], implied_inputs_needed: [...], contributing_layer_min: int}`
- `PathDAG.consumes_from` → nested dict serialization

**Round-trip invariant**: `PathDAG.from_json(dag.to_json()) == dag` (deep equality).

### Step 6 — Run existing tests, ensure backward compat (~15 min)

```
pytest prototype_v3/tests/path_discovery/ -q
pytest prototype_v3/tests/physics/test_acceptance.py -q --tb=line
```

Expected: all pass. Backward-compat properties (`rules`, `dependencies`) keep legacy
callers working. If any test fails, the new data shape isn't bridged correctly —
fix before proceeding.

### Step 7 — Write 8 new tests for Rich DAG (~60 min)

**File**: `prototype_v3/tests/path_discovery/test_path_dag.py` (augment existing).

```python
class TestRichDAGModel:
    def test_rulenode_role_contributing_vs_orphan(self) -> None:
        # Build a synthetic path where rule A is contributing, rule B is orphan.
        # Assert RuleNode.role classification.
        ...

    def test_activation_context_disjunction_evaluation(self) -> None:
        # Hand-craft a RuleNode with 2 alternative routes; verify that ANY
        # route satisfying its prereqs activates the rule (matcher contract).
        ...

    def test_dedupe_routes_keeps_only_incomparable(self) -> None:
        # Three routes: A ⊂ B; C disjoint from both. Expect dedupe to keep
        # {A, C} (B is dominated by A — wait, A⊂B means A's prereqs are
        # smaller, so A subsumes B's coverage... actually the LARGER set is
        # dominated). Verify final pinned ordering.
        ...

    def test_merge_dags_preserves_contributing_core(self) -> None:
        # Two PathDAGs with same contributing_rules but different orphans.
        # merge_dags(A, B).contributing_rules == A.contributing_rules.
        ...

    def test_merge_dags_unions_orphans(self) -> None:
        # Same as above; verify merged.nodes has nodes from BOTH dags.
        ...

    def test_consumes_from_quantity_level_edges(self) -> None:
        # Build dag with rule R consuming quantity q produced by rule S.
        # Assert dag.consumes_from[R][q.render()] == S.rule_id.
        ...

    def test_path_dag_backward_compat_rules_property(self) -> None:
        # Build a rich PathDAG. Verify dag.rules == frozenset of node keys.
        # Verify dag.dependencies returns {rid: frozenset({producer_ids})}.
        ...

    def test_path_dag_json_roundtrip(self) -> None:
        # PathDAG.from_json(dag.to_json()) == dag
        ...
```

### Step 8 — Update Streamlit `_render_dag.py` for rich rendering (~45 min)

**File**: `prototype_v3/interfaces/streamlit/_render_dag.py`

Currently the renderer shows anonymous edges. Augment to:
- **Color-code nodes** by `role`: contributing = green, orphan = orange
- **Per-edge labels**: use `consumes_from[rule_id][qty_render]` to label the edge with
  the quantity name being passed
- **Per-orphan «activates via» badge**: list each `ActivationContext` route as a
  human-readable string («requires: rule_X, rule_Y, given m|b1»)
- **`contributing_layer_min` hint**: small badge on each node

**Manual visual check**: load a fixture in Streamlit dev inspector, verify rendering
is readable and matches the expected DAG structure.

### Step 9 — Full suite + commit + push (~15 min)

```
pytest prototype_v3/tests/ --tb=line -q
```

Expected: all green. Commit message:
```
PR-DAG-1: Rich DAG model — RuleNode + ActivationContext + Streamlit rich render

Closes Sprint 3 PR-DAG-1 of unified implementation plan §6. Augments PathDAG
with per-rule semantic context (RuleNode.role, activation routes,
consumes_from quantity-level edges) per §14 binding spec. Adds backward-compat
properties (rules, dependencies) for existing callers. Streamlit dev inspector
upgrades to color-coded nodes + per-edge labels + per-orphan activates-via
badges. JSON round-trip preserved.

merge_dags() + _dedupe_routes() helpers ready for PR-BFS-1 to call (next PR
in this sprint).

Tests: existing 1698 passing + 8 new TestRichDAGModel tests.
```

**Push**.

**Status flip in unified plan §6 PR-DAG-1**: «✅ shipped 2026-05-XX»

---

## §5. PR-BFS-1 — step-by-step

**Estimated**: 4-5 hours wall-time including acceptance verification.

### Step 1 — Update `PathTree` with new fields (~15 min)

**File**: `prototype_v3/path_discovery/domain/path_tree.py`

Add fields:
```python
@dataclass(frozen=True)
class PathTree:
    paths: tuple[Path, ...]
    paths_saturated: bool
    unique_cores_count: int = 0  # NEW: distinct frozenset(contributing_rules) count
    total_path_permutations_collapsed: int = 0  # NEW: telemetry counter
    states_saturated: bool = False  # NEW: surfaces max_total_states cap event
```

Defaults preserve backward compat for existing constructions.

### Step 2 — Augment `discover_paths` with at-finalization dedup (~90 min)

**File**: `prototype_v3/path_discovery/engines/numerical_bfs/discovery_engine.py`

Pseudocode (current loop body):
```python
while queue and len(finalized) < config.max_paths:
    state, steps = queue.pop()

    # Existing partial-path eager dedup (UNCHANGED)
    partial_fp = derivation_fingerprint(steps)
    if partial_fp in visited_partial:
        continue
    visited_partial.add(partial_fp)

    if state.has(goal):
        # NEW: at-finalization second-level dedup (A′)
        dag = build_dag(steps, initial_state, goal)
        fingerprint = frozenset(dag.contributing_rules)
        if fingerprint in finalized:
            finalized[fingerprint] = merge_dags(finalized[fingerprint], dag)
            permutations_collapsed += 1
        else:
            finalized[fingerprint] = Path(steps=steps, dag=dag, ...)
        continue  # don't enqueue — path is finalized

    # ... rest of expansion unchanged ...

return PathTree(
    paths=tuple(finalized.values()),
    paths_saturated=(len(finalized) == config.max_paths and bool(queue)),
    unique_cores_count=len(finalized),
    total_path_permutations_collapsed=permutations_collapsed,
    states_saturated=(len(visited_partial) >= config.max_total_states),
)
```

**Critical invariant**: `len(finalized) ≤ config.max_paths` always. The cap counts
**unique cores**, not partial-path expansions.

### Step 3 — Update `path_tree_builder.py` for finalized dict integration (~30 min)

**File**: `prototype_v3/path_discovery/engines/numerical_bfs/path_tree_builder.py`

The builder helper that takes `discovered: list[Path]` and returns `PathTree` needs
to either (a) accept the new dict shape, or (b) be deleted in favor of inline tree
construction. Choose whichever is cleaner.

### Step 4 — Update `generate_paths_from_*.py` wiring (~15 min)

**File**: `prototype_v3/subject_modules/physics/ingestion/application/use_cases/generate_paths_from_live_statement.py` and `generate_paths_from_statement.py`

If the orchestrators do anything with `PathTree.paths_saturated`, verify they handle
the new fields gracefully. Likely no changes needed (backward compat via defaults).

### Step 5 — Run path_discovery tests, verify dedup correctness (~30 min)

```
pytest prototype_v3/tests/path_discovery/ -q
```

**Expected behavior change**: tests that asserted exact path counts may fail (if
those counts included orphan permutations). Update the assertions to use
`unique_cores_count` instead.

### Step 6 — Write 6 new tests for at-finalization dedup (~60 min)

**File**: `prototype_v3/tests/path_discovery/test_discover_paths.py`

```python
class TestAtFinalizationDedup:
    def test_orphan_permutations_collapse_to_single_core(self) -> None:
        # Synthetic rule library where 100 paths all share the same
        # contributing core but vary in orphan choices.
        # Expect: unique_cores_count == 1.
        ...

    def test_distinct_cores_dont_merge(self) -> None:
        # Synthetic rule library with 3 genuinely distinct strategy cores.
        # Expect: unique_cores_count == 3.
        ...

    def test_orphan_union_after_merge(self) -> None:
        # Two paths same core, different orphans. Verify final dag.nodes
        # contains orphans from BOTH.
        ...

    def test_unique_cores_count_field_populated(self) -> None: ...
    def test_total_permutations_collapsed_counter(self) -> None: ...
    def test_states_saturated_flag(self) -> None: ...
```

### Step 7 — Run acceptance suite, verify saturating fixtures converge (~30 min)

```
pytest prototype_v3/tests/physics/test_acceptance.py -q --tb=line
```

**Critical validation**: each ex-saturating fixture must show `paths_saturated == False`
and `unique_cores_count` matching the Phase 0 spike measurements:

| Fixture/goal | Expected unique_cores |
|---|---:|
| free_fall_simple/alpha | 2 |
| multi_goal_simple/alpha | 2 |
| multi_goal_simple/beta | 2 |
| multi_goal_simple/gamma | 11 |
| projectile_45deg/alpha | 16 |
| projectile_45deg/beta | 4 |
| projectile_45deg/gamma | 4 |
| two_body_contact_flat/alpha | 1 |
| two_body_contact_flat/beta | 2 |

**Goal numerical values must be bit-identical** to pre-PR-BFS-1 acceptance. Only
path tree structure changes (orphan permutations collapse), not numerical answers.

### Step 8 — Drop `_SATURATION_XFAIL` markers (~15 min)

**File**: `prototype_v3/tests/physics/test_acceptance.py`

```python
# BEFORE (existing):
_SATURATION_XFAIL: frozenset[str] = frozenset({
    "free_fall_simple",
    "multi_goal_simple",
    "projectile_45deg",
    "two_body_contact_flat",
})

# AFTER (PR-BFS-1):
_SATURATION_XFAIL: frozenset[str] = frozenset()  # empty — A′ collapses orphan permutations
```

Run `tests/physics/test_acceptance.py::test_fixture_no_saturation` parametrized over
all 8 fixtures. Expected: 8 passed (was 4 passed + 4 xfailed).

### Step 9 — Update unified plan + plan-deviations (~10 min)

**File**: `prototype_v3/docs/implementation/reviews/findings/2026-05-04-findings-plus-bfs-implementation-plan.md`

Flip §8 mapping table:
- 2.1: `✅ shipped 2026-05-XX`
- 2.2: `✅ shipped 2026-05-XX`

Flip §6 PR-BFS-1 status: `✅ SHIPPED 2026-05-XX`

**File**: `prototype_v3/docs/implementation/reviews/plan-deviations.md`

Append new entry: «PR-BFS-1 — A′-alone at-finalization dedup ships». Document:
- Empirical results vs Phase 0 predictions (per-fixture unique_cores actual vs spike)
- Any unexpected behavior observed
- `_SATURATION_XFAIL` set is now empty
- Findings 2.1 + 2.2 closed

### Step 10 — Commit + push (~30 min including doc finalization)

Commit message:
```
PR-BFS-1: A′-alone at-finalization dedup (closes 2.1 + 2.2)

Closes Sprint 3 PR-BFS-1 of unified implementation plan §6. Adds second-level
dedup at path finalization on frozenset(contributing_rules), collapsing orphan
permutations into enriched DAGs via merge_dags() (shipped in PR-DAG-1).
cap=20_000 cloud-first single value.

PathTree gains 3 new fields:
  - unique_cores_count: distinct contributing-cores count
  - total_path_permutations_collapsed: telemetry counter
  - states_saturated: max_total_states cap surface flag

Auto-closes findings 2.1 (paths_saturated semantic redefined) and 2.2
(states_saturated explicit field). _SATURATION_XFAIL set is now empty —
all 4 ex-saturating acceptance fixtures converge:
  - free_fall_simple/alpha:   2000 → 2 cores
  - multi_goal_simple/gamma:  2000 → 11 cores
  - projectile_45deg/beta:    2000 → 4 cores
  - two_body_contact_flat/beta: 622 → 2 cores

Empirical results match Phase 0 spike predictions exactly. Goal values
bit-identical pre/post (only path structure changes, not numerics).

Sprint 3 ✅ COMPLETE. Sprint 4 cleanup unblocked.
```

**Push**. Sprint 3 ✅ done.

---

## §6. Validation gates per PR

### PR-DAG-1 gates

- [ ] All 1698 existing tests passing (backward compat verified via properties)
- [ ] 8 new TestRichDAGModel tests passing
- [ ] `dag.rules` and `dag.dependencies` work for legacy callers (no AttributeError)
- [ ] Streamlit teacher tab renders DAGs without errors (manual visual check on at
      least 2 fixtures: `free_fall_simple` simple case + `multi_goal_simple` complex case)
- [ ] JSON round-trip: `PathDAG.from_json(dag.to_json()) == dag` for at least one
      acceptance fixture's full DAG
- [ ] Architecture guards 8/8 green
- [ ] No new circular imports (mypy strict pass)

### PR-BFS-1 gates

- [ ] All tests from PR-DAG-1 + 6 new TestAtFinalizationDedup tests passing
- [ ] **All 4 ex-saturating acceptance fixtures show `paths_saturated == False`**:
  - free_fall_simple ✓
  - multi_goal_simple ✓ (all 3 goals)
  - projectile_45deg ✓ (all 3 goals)
  - two_body_contact_flat ✓ (both goals)
- [ ] `_SATURATION_XFAIL` set is empty post-PR
- [ ] `unique_cores_count` matches Phase 0 predictions per goal (table in §5 Step 7)
- [ ] **Goal numerical values bit-identical** pre/post (use git diff on
      `expected_paths.json` files — must be unchanged)
- [ ] Live-LLM smoke test green
- [ ] Architecture guards 8/8 green

---

## §7. Risk + mitigation

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| PR-DAG-1 breaks existing callers via API change | Medium | High | Backward-compat `rules` / `dependencies` properties; full test suite gate before push |
| `merge_dags` semantic mismatch with PR-BFS-1 expectations | Low | Medium | Step 7 test `test_merge_dags_unions_orphans` pins the contract; PR-BFS-1 written against this contract |
| Streamlit renderer breaks on edge cases (empty graph, single node) | Low | Low | Manual visual check on 2+ fixtures; degraded inspector is not ship-blocking |
| Acceptance fixture goal value drift | **Very Low** (audited via Phase 0 spike + soundness theorem) | High | If observed: **revert PR-BFS-1**, keep PR-DAG-1, treat as soundness regression to investigate |
| `unique_cores_count` doesn't match Phase 0 predictions | Low | Medium | Phase 0 spike was empirical on the same fixtures with the same physics — divergence indicates an algorithm bug; debug `merge_dags` signature first |
| Performance regression in BFS | Very Low | Low | A′ adds O(1) hash check + occasional merge; net cost should be flat to slightly better (fewer paths in queue late) |
| Architecture guard failure | Very Low | Medium | New code is in `path_discovery/`, no subject imports; guards pass by construction |

---

## §8. Rollback plan

Sprint 3 is two distinct commits. If post-merge issues surface:

**If PR-BFS-1 (the algorithm) is the issue**:
- `git revert <PR-BFS-1 commit>`
- PR-DAG-1 (data model improvement) stays — independent value
- Sprint 3 status: «50% complete»; Sprint 4 unblocked but Sprint 3 deferred to v3.x

**If PR-DAG-1 (the data model) is the issue**:
- Less likely (additive change with backward-compat properties), but if discovered
- `git revert <PR-DAG-1 commit>` and `<PR-BFS-1 commit>` (in reverse order)
- Sprint 3 reset to design phase; revisit `nodes` augmentation strategy

**Rollback impact on findings**:
- 2.1 + 2.2 stay open (not closed)
- All other Sprint 1 + Sprint 2 closures stand

---

## §9. Post-Sprint-3 status

Once both PRs ship:

```
Findings closed: 16 of 22 valid
  Sprint 1: 1.1, 1.2, 1.4, 1.5, 1.6, 1.7
  Sprint 2: 1.3
  Sprint 3: 2.1, 2.2 (this sprint)
  + 3.1 partial, 3.2, 3.3, 8.1, 8.3, 8.6 partial

Findings remaining (6 valid + Sprint 4 docs):
  2.4 (PR-C2), 2.5 (PR-C2), 2.6 (PR-C1), 2.7 (PR-C1), 2.8 (PR-C1),
  3.4 (PR-C2), 3.5 (PR-C2), 3.6 (PR-C3), 3.7 (PR-C3),
  8.2 final (PR-C2), 8.4 (PR-C1), 8.5 (PR-C2), 8.6 complete (PR-C3),
  8.7 (PR-C3)

Plus conditional PR-A7 (model ablation result).
```

**Sprint 4** is then 8-12 hours work spread across PR-C1, PR-C2, PR-C3 (+ optional PR-A7).

---

## §10. Session breakdown options

The 9-12h Sprint 3 budget can split as:

### Option A — single session, 2 commits

Push through PR-DAG-1 → smoke check → PR-BFS-1 → smoke check → done. 9-12h continuous.
Best for momentum but high cognitive fatigue near the end.

### Option B — two sessions (RECOMMENDED)

- **Session 1 (4-5h)**: PR-DAG-1 only. Ship + push. Review.
- **Session 2 (4-5h)**: PR-BFS-1 only. Ship + push. Sprint 3 done.

Best for reviewability and breakable into clean commits.

### Option C — three sessions

- **Session 1 (3h)**: PR-DAG-1 data model + tests
- **Session 2 (1-2h)**: PR-DAG-1 Streamlit + ship
- **Session 3 (4-5h)**: PR-BFS-1 + ship

Best for tight time slots; each session is small.

---

## §11. First action when picking up Sprint 3

**Step 1 of PR-DAG-1**: Add `ActivationContext` + `RuleNode` dataclasses at the top of
`path_discovery/domain/path_dag.py`. ~30 min. The §4 Step 1 of this document gives
the exact code to paste.

After that, every step has its own §4 entry with file path, expected LOC, and
verification action.

---

*End of Sprint 3 execution plan.*
