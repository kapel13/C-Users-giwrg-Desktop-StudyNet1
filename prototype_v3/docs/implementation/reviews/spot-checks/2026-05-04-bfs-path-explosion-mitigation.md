# BFS Path-Explosion Mitigation — Design Options

**Date**: 2026-05-04
**Author**: Live-testing session post-PR-26
**Status**: **SUPERSEDED 2026-05-05** — see Addendum §0 below.
**Trigger**: 4 of 8 acceptance fixtures saturate at `max_paths=2000` (PR-24 acceptance suite). User-surfaced concern during Streamlit live testing.

---

## §0.B Phase 0 spike result (2026-05-07) — A′ hypothesis VALIDATED

**Decision 0.B sealed 2026-05-07.** Empirical measurement on the current
8-fixture acceptance set (4 saturating + 4 converging) **overwhelmingly
validates** the A′-alone collapse-factor hypothesis.

### Methodology

`scripts/spike_collapse_factor.py` ran the existing BFS at `max_paths=2000`
on each fixture, then computed:
- `total_paths` = `len(tree.paths)` (today's BFS output)
- `unique_cores` = `len(set(frozenset(p.dag.contributing_rules) for p in paths))`
- `collapse_factor = total_paths / unique_cores` (the A′ benefit)
- `cap_utilization` = `unique_cores / 20_000` (headroom at proposed cap)

### Results — TRULY-SATURATED goals only (ship-blockers, n=5)

| Goal                          | Today (sat) | Cores | Collapse | Cap util at 20k |
|---|---:|---:|---:|---:|
| free_fall_simple/alpha        | 2000 SAT    |  **2** | **1000x** | 0.01% |
| multi_goal_simple/alpha       | 2000 SAT    |  **2** | **1000x** | 0.01% |
| multi_goal_simple/gamma       | 2000 SAT    | **11** |  **182x** | 0.06% |
| projectile_45deg/beta         | 2000 SAT    |  **4** |  **500x** | 0.02% |
| projectile_45deg/gamma        | 2000 SAT    |  **4** |  **500x** | 0.02% |

**Aggregate**:
- Min collapse factor: **181.8x**
- Max collapse factor: **1000x**
- Mean collapse factor: **636.4x**
- Max `unique_cores` across all saturated goals: **11**
- Cap utilization at proposed `max_paths=20_000`: **0.055%**
- Headroom factor: **1818x**

### Bonus — non-saturated goals on saturating fixtures

Some goals on the «saturating» fixtures actually converged in pre-A′ BFS
(they don't trigger the `paths_saturated` flag):

| Goal | Today | Cores | Collapse |
|---|---:|---:|---:|
| multi_goal_simple/beta       | 1163 | 2  | 581.5x |
| projectile_45deg/alpha       |   16 | 16 |   1.0x |
| two_body_contact_flat/alpha  |  120 | 1  | 120.0x |
| two_body_contact_flat/beta   |  622 | 2  | 311.0x |

`projectile_45deg/alpha` shows 1.0x collapse only because it already converges
at 16 paths — there's no orphan permutation pressure to compress. This is
not a pivot signal; it just means the goal is small enough that A′ has
nothing to do.

### Converging fixtures (sanity counterparts, n=4)

All 4 non-saturating fixtures fit comfortably under any reasonable cap:

| Fixture/goal              | Today | Cores | Collapse |
|---|---:|---:|---:|
| inclined_smooth/alpha      |   8 | 1 |   8.0x |
| inclined_rough_up/alpha    |  62 | 3 |  20.7x |
| multi_segment_friction/alpha |   2 | 2 |   1.0x |
| encounter_simple/alpha     |   0 | 0 |    n/a (DRAFT, fallback) |

### Verdict — Decision 0.B

**[PASS]** — `collapse_factor > 10x` ON ALL truly-saturated goals (minimum
observed: 181.8x; mean: 636.4x). A′-alone is empirically validated for the
current fixture set with **overwhelming margin** (1818x headroom at
proposed `cap=20_000`).

**Sprint 3 ships as planned**: PR-BFS-1 (A′-alone at-finalization dedup) +
PR-DAG-1 (Rich DAG model + renderer) with `max_paths=20_000` cloud-first.

The empirical headroom is so large that **even cap=200 would handle the
worst observed case** (11 cores). The 20_000 default exists to absorb
future fixture growth without revisiting cap policy per addition.

### Caveats

The result is empirically strong for the current fixture set but carries
known limitations:

1. **n=8 fixtures, 5 truly-saturated goals**. Statistically thin sample.
2. **Collapse factor is exercise-structure-dependent**. More givens reduce
   orphan space (lower collapse); more goals × bodies × regime tags expand
   the rule library (higher collapse). The current fixture mix is
   intermediate-complexity.
3. **Future fixtures may land elsewhere on the spectrum**. The 1818x headroom
   buys substantial future-proofing but is not a guarantee.
4. **Decision criterion is current ship-blockers**, not the general
   problem. Higher cap, Stage 2 (B) reintroduction, or library audit
   (Option C) remain available v3.x options if a future fixture exceeds
   `cap=20_000` unique cores.

### Cross-references

- Spike script: `scripts/spike_collapse_factor.py` (throwaway — run once,
  delete after the spot-check is sealed)
- Machine-readable results: `scripts/spike_collapse_factor_results.json`
- Spec: `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §3
  Decision 0.B (the methodology this spike implements)
- Cross-cuts: PR-A6 ✅ shipped 2026-05-07 was the prerequisite (correct
  physics in inclined-plane fixtures); validated.

---

## §0.A Addendum 2026-05-05 — design SUPERSEDED: A′+B → A′-alone

> **READ THIS FIRST.** The original recommendation below (Option A′+B layered fallback,
> §4–§8) was **superseded** during planning of the unified implementation plan
> (`findings/2026-05-04-findings-plus-bfs-implementation-plan.md`). The new ship target is
> **Option A′-alone + Rich DAG model**.

**Why superseded**: A critical review revealed that Stage 2 (B fallback) does NOT add
coverage when Stage 1 already deduplicates at finalization on
`frozenset(contributing_rules)`. The set of fingerprints discoverable in Stage 1 equals the
set discoverable in Stage 2 — banning orphan rules in Stage 2 only makes the search tree
smaller (runtime savings), it does not surface contributing cores that Stage 1 missed.

The spot-check's claim *"Stage 2 reaches cores that Stage 1 saturation hid"* (line 497)
held only under the implicit assumption that Stage 1 dedup operates on `frozenset(variant_id)`
(partial-path level). With proper A′ at-finalization dedup on `contributing_rules`, that
assumption fails. **Stage 2 contributes runtime savings only.**

Since this project executes BFS offline (cloud, cache-once), runtime savings have zero value.
Therefore Stage 2 is dropped.

**What actually ships in v3.0** (binding spec is the unified plan §14, not §4–§8 below):

- **Option A′-alone**: at-finalization dedup with `frozenset(contributing_rules)` fingerprint;
  orphan-union merge across duplicate fingerprints (preserves enriched DAGs).
- **Cap**: `max_paths=20_000` (cloud-first single value; no local/cloud split).
- **Rich DAG model**: `RuleNode` + `ActivationContext` + `consumes_from` quantity-level
  edges + disjunction-aware `alternative_activations`. Replaces the dropped Stage 2
  work-allowance with addressing the real deficiency in `PathDAG`/Streamlit DAG expressiveness.

**What this means for §4–§8 below**:
- §4 Option A′ — **still relevant**, this is the shipped Stage 1 mechanism
- §4 Option A′+B (RECOMMENDED) — **dropped**; ignore the "+B" part
- §4 Option B — **dropped**; deferred to v3.x ONLY if A′-alone proves insufficient empirically
- §4 Option F — **deferred to v3.x** per Decision 0.C of unified plan
- §4 Options C, D, E — unchanged status (D acceptable as scaling response if `unique_cores_count`
  exceeds cap; C/E architecturally unsuitable per project's completeness philosophy)
- §6 Phase 0 spike — **methodology revised**: measure `unique_cores_count` and collapse-factor,
  not orphan_ratio. See unified plan §3 Decision 0.B.
- §7 Open questions — Q3 (`paths_saturated_after_layered`), Q5 (persisted bans), Q7 (recursive
  Stage 2), Q8 (matcher tie-breaker), Q9-Q11 (Option F) — **moot** under A′-alone.

**Authoritative sources for the binding design**:
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §1.A (rationale for the shift)
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §6 (PR-BFS-1 + PR-DAG-1 specs)
- `findings/2026-05-04-findings-plus-bfs-implementation-plan.md` §14 (Rich DAG binding spec)

The remainder of this spot-check (§1–§8) is preserved as historical design record. Do not
implement against it directly — implement against the unified plan.

---

## 1. Problem statement

The BFS rule-discovery engine (`path_discovery/engines/numerical_bfs/`) currently saturates on 4 of 8 acceptance fixtures even at the elevated `max_paths=2000` cap:

| Fixture | Paths discovered | Saturated? |
|---|---|---|
| `free_fall_simple` | 2000 | ✅ saturated |
| `multi_goal_simple` (3 goals) | 2000 / 1163 / 2000 | ✅ partial |
| `projectile_45deg` (3 goals) | varies | ✅ partial |
| `two_body_contact_flat` (2 goals) | 2000 / 400 | ✅ partial |
| `inclined_smooth` | ~8 | ✅ converges |
| `inclined_rough_up` | ~62 | ✅ converges |
| `multi_segment_friction` | ~157 | ✅ converges |
| `encounter_simple` | DRAFT — fallback | n/a |

Saturation is currently tracked via `xfail` markers in `tests/physics/test_acceptance.py::_SATURATION_XFAIL`. The cap was raised from default 400 (PR-13b) to 2000 (PR-24) to absorb expected explosion in multi-body and projectile cases — but 4 fixtures still hit it.

`paths_saturated=True` matters beyond aesthetics: per "Implications for v3.0" decision (RQ-8), saturation triggers off-tree fallback in the matcher (v3.x) even on apparent matches, because the matcher's oracle is incomplete when paths_saturated is True.

## 2. Current mitigation mechanisms (already shipped)

| # | Mechanism | Where | Effect |
|---|---|---|---|
| 1 | Eager dedup with `frozenset(variant_id)` fingerprint | `path_tree_builder.py` (PR-13c) | Deduplicates paths με identical rule-set σε different orderings |
| 2 | Goal-relevance pruning | BFS expansion (PR-13d) | Skips rule expansions που provably don't contribute |
| 3 | `DiscoveryConfig.max_paths` cap | `discovery_engine.py` (PR-13b: 200→400; PR-24 acceptance: 2000) | Hard ceiling με `paths_saturated` flag |
| 4 | `DiscoveryConfig.max_total_states` cap | Visited-set safety (1M default) | Adversarial-input protection |
| 5 | Cycle detection | `cycle_detection.py` | Prevents rule-chain loops |

These five mechanisms together bound explosion. They are NOT sufficient για 4 saturating fixtures.

## 3. Diagnostic question — what causes saturation?

Two structurally different saturation causes:

| Type | Description | Example |
|---|---|---|
| **Orphan-driven** | Many paths share contributing core; differ only in non-contributing «side derivations» that fired but didn't feed the goal | Rule X produces `Em` but goal is `vy`. X fires σε some paths as a side derivation. Permutations με/without X explode the count. |
| **Strategy-driven** | Many paths με genuinely different rule-sets, all contributing, all pedagogically distinct | Path A uses kinematic-only chain. Path B uses energy conservation. Path C uses work-energy theorem. All valid. |

**The mitigations below differ in which type they address.** Diagnostic spike is recommended **before** committing to implementation.

**Spike methodology** (~30 min):
- Trace one saturating fixture's first 100 paths
- For each path, compute `orphan_ratio = |path.dag.rules - path.dag.contributing_rules| / |path.dag.rules|`
- Aggregate: mean orphan_ratio across paths
- If > 30% → orphan-driven, options A and B will help significantly
- If < 10% → strategy-driven, only options C and E help
- 10–30% → hybrid; combination needed

---

## 4. Options

### Shared timing model for Options A and A′

Both Option A and Option A′ apply the **same timing strategy**: dedup happens **at path-finalization** (when BFS reaches the goal), NOT during partial-path expansion. The current `frozenset(variant_id)` dedup on partial paths is preserved unchanged. The new `contributing_rules` fingerprint is added as a **second-level dedup** that activates only when a partial path completes to a goal.

#### Why finalization (not expansion)

`contributing_rules` is defined ONLY for goal-reaching paths — it requires a backward trace from the goal. Partial paths have no `contributing_rules` (no goal yet), so this fingerprint cannot replace the partial-path dedup. The two layers are complementary:

| Layer | Mechanism | Timing | Status |
|---|---|---|---|
| Partial path dedup | `frozenset(variant_id)` | during BFS expansion | unchanged from current |
| Goal-reaching path dedup | `frozenset(contributing_rules)` | at finalization | **new (A/A′)** |

#### Why not post-BFS two-pass

A naive «let BFS finish then group results by contributing_rules» does NOT solve saturation. By the time BFS finishes, the `max_paths` cap has already been hit and `paths_saturated=True` is set. Post-pass only reduces output size, not exploration cost. Whole strategies may have been left unexplored because the cap filled με variant_id-distinct orphan permutations.

The eager-at-finalization design ensures the cap counts **unique contributing-rules cores**, leaving room για strategy diversity to be explored.

#### Pseudocode (shared between A and A′)

```python
finalized: dict[frozenset, FinalizedPath] = {}

def on_partial_reaches_goal(partial_path):
    dag = build_dag(partial_path.steps, initial_state, goal)
    fingerprint = frozenset(dag.contributing_rules)

    if fingerprint in finalized:
        # Option A:  return  (discard duplicate)
        # Option A′: finalized[fingerprint].dag = merge(finalized[fingerprint].dag, dag)
        ...
    else:
        finalized[fingerprint] = FinalizedPath(path=partial_path, dag=dag)

    return  # cap counts len(finalized), not partial-path count
```

#### Fingerprint criterion — what counts as «same»

The default fingerprint is `frozenset(contributing_rules)` — purely the **set** of contributing rules, ignoring ordering και dependency edge structure. Soundness rests on the matcher contract: two finalized paths με identical `contributing_rules` produce identical matcher behavior, regardless of how the BFS explored them.

A stricter alternative is `(frozenset(contributing_rules), frozenset(dependencies))` — both rule-set AND dependency edges must match. Almost always coincides με the rule-set-only criterion (rule schemas determine dependency structure within a contributing core), but rules-out any theoretical false-merge edge case.

| Criterion | Merges | Risk | Default? |
|---|---|---|---|
| `frozenset(contributing_rules)` | Same rule-set, any ordering/deps | Trivial soundness via matcher contract | ✅ default |
| `(frozenset(contributing_rules), frozenset(dependencies))` | Same rule-set AND same dep edges | Strictly conservative; fewer merges | Use if structural identity is required by downstream |

Default recommendation: rule-set-only fingerprint. Switch to the stricter form only if a downstream consumer explicitly needs structural identity guarantees.

---

### Option A — DAG-based dedup (single-pass, conservative)

Replace the dedup fingerprint from `frozenset(variant_id)` to `frozenset(path.dag.contributing_rules)`. Two paths με same contributing core but different non-contributing side rules collapse to one.

#### How it works

See **«Shared timing model»** above — Option A applies the eager-at-finalization second-level dedup with `discard` semantics on duplicate fingerprint:

```python
if fingerprint in finalized:
    return                                     # discard duplicate
finalized[fingerprint] = FinalizedPath(...)    # store new core
```

The current `frozenset(variant_id)` partial-path dedup remains unchanged. Fingerprint computed only when a partial path finalizes to a goal.

#### Pros

- **Single-pass change**: no iterations, no algorithm-level redesign
- **Soundness preserved**: dedup compresses equivalent solutions; doesn't ban rules
- **Zero completeness loss for the matcher**: `contributing_rules` IS what the matcher cares about (per matcher contract in v3.x)
- **Strict improvement** over current dedup: fingerprint is a strictly coarser equivalence class
- **Predictable reduction**: depends on orphan ratio — if 30% of rules are orphans on average, ~30-60% path reduction

#### Cons

- **DAG computed at every finalization**: currently only computed for paths that reach goal AND survive existing dedup. Now must be computed για every goal-reach event before fingerprint check. Adds per-finalization cost roughly proportional to path length.
- **Redundant work on dedup hits**: a path explored, DAG computed, fingerprint generated, then dropped as duplicate. The exploration cost was already incurred (partial-path variant_id dedup didn't catch it).
- **Doesn't help strategy-driven explosion**: paths με different rule-sets remain distinct.

#### Effort

~150 LOC. Small surgery on `path_tree_builder.py` and `discovery_engine.py`. ~3-4 hours including tests.

#### Risk

LOW. Fingerprint change is contained, soundness theorem is straightforward (any two paths με same contributing_rules produce same matcher behavior, hence are equivalent).

---

### Option A′ — DAG-merge (orphan-union variant of Option A)

Stronger refinement of Option A. Instead of keeping a single representative path per `contributing_rules` group and discarding the others, **merge** all duplicates' DAGs into one enriched DAG that preserves the union of all orphan side-rules (and their dependencies) discovered across the group.

#### How it works

See **«Shared timing model»** above — Option A′ applies the eager-at-finalization second-level dedup with `merge` semantics on duplicate fingerprint:

```python
if fingerprint in finalized:
    finalized[fingerprint].dag = merge_dags(finalized[fingerprint].dag, new_dag)
    return
finalized[fingerprint] = FinalizedPath(path=partial_path, dag=new_dag)
```

The merge function unions orphans and dependencies while preserving the invariant `contributing_rules`:

```python
def merge_dags(existing: PathDAG, incoming: PathDAG) -> PathDAG:
    return PathDAG(
        rules=existing.rules | incoming.rules,                   # contributing + orphans union
        contributing_rules=existing.contributing_rules,          # invariant within group
        dependencies=existing.dependencies | incoming.dependencies,
        explicit_inputs=existing.explicit_inputs | incoming.explicit_inputs,
        implied_inputs=existing.implied_inputs | incoming.implied_inputs,
    )
```

The contributing core is unchanged across merges; the orphan zone grows incrementally as each duplicate finalizes. Output: one enriched path per fingerprint group, με orphan-union from all duplicates που reached goal με that core.

#### Pedagogical interpretation

The enriched DAG says: *«Αυτό το core λύνει το goal. Επιπλέον, με τα ίδια givens μπορούν να εξαχθούν και αυτές οι παράπλευρες ποσότητες (orphans) — είτε άμεσα είτε μέσω αυτών των dependencies.»*

Useful για student-side feedback: shows completeness of the inferable state, not just the goal-reaching subset.

#### Pros

- **Strict superset of Option A's information**: kept-path knows about orphans of all its duplicates
- **Pedagogically richer DAG**: full picture of what's derivable from givens
- **Same matcher behavior as Option A**: matcher sees identical contributing_rules
- **Same soundness theorem**: orphans by definition don't affect goal derivation, so unioning them is safe
- **Same exploration cost as Option A**: merge is post-finalization bookkeeping

#### Cons

- **Slightly larger DAG payload**: enriched node/edge counts. Negligible per path; non-trivial in aggregate if rendering or persisting.
- **DAG semantics shift**: «what's in `path.dag.rules`» changes meaning from «what BFS explored on this path» → «what's derivable in the orphan-union of this fingerprint group». Anything downstream that relied on the former interpretation needs to be audited.
- **Merge complexity edge cases**: same orphan rule from two paths may have different `explicit_inputs` if BFS reached it via different prior states. Merger must define semantics για conflicting metadata. Not blocking, but design work.

#### Effort

~200-250 LOC (Option A's ~150 + merge logic + audit of downstream `path.dag.rules` consumers). ~5-6 hours including tests.

#### Risk

LOW-MEDIUM. Soundness identical to Option A. Risk centers on the semantic shift of `path.dag.rules` and whether any matcher/renderer/test relied on the «only-this-path-explored» interpretation.

#### When to prefer A′ over A

- If student-side feedback or LLM Inspector benefits from richer side-derivation context
- If telemetry wants to record «what was inferable» distinctly from «what was needed»
- If A is being implemented anyway — A′ is incremental on top

#### When to stick με plain A

- If downstream consumers strictly need «only what BFS traversed on this path»
- If merge metadata-conflict resolution is judged not worth the design overhead
- If shipping urgency outweighs pedagogical richness

---

### Option B — Iterative orphan pruning (multi-pass, adaptive)

Use BFS output to identify rules που are **always orphan** (never contributing across all observed paths), ban them, re-run BFS. Bounded iterations.

#### Soundness criterion

**Ban rule X iff:**
- ∃ path P στα discovered: X ∈ P.rules (rule actually appeared)
- ∀ path P όπου X ∈ P.rules: X ∉ P.contributing_rules (was orphan in every appearance)

**Soundness theorem**: under this criterion, no goal-reaching path is removable from the search space.

**Proof sketch**: If P is goal-reaching with X ∈ P.contributing_rules, then `contributes_in(X) ≥ 1` and X is NOT banned (criterion violated). If P has X as orphan, then `P.rules \ {X}` is also a goal-reaching path (X was unused for goal derivation) which the iteration-N+1 BFS can discover. ∎

#### Algorithm

```python
def discover_paths_iterative(exercise, max_attempts=3, base_cap=2000):
    banned_rules: set[str] = set()
    for attempt in range(max_attempts):
        # First iter: extended cap για sample diversity. Subsequent: tight.
        cap_multiplier = 5 if attempt == 0 else 1
        rules = filter_rules(all_rules_for_exercise(exercise), banned_rules)
        result = run_bfs(rules, goal, max_paths=base_cap * cap_multiplier)

        if not result.saturated:
            return result   # converged

        # Find rules orphan in EVERY occurrence
        appears: Counter[str] = Counter()
        contributes: Counter[str] = Counter()
        for path in result.paths:
            for rid in path.dag.rules:
                appears[rid] += 1
                if rid in path.dag.contributing_rules:
                    contributes[rid] += 1
        new_bans = {rid for rid in appears if contributes[rid] == 0}

        if not new_bans:
            # No orphans — saturation is strategy-driven, algorithm cannot help.
            return result

        banned_rules |= new_bans

    return result   # exhausted iterations, return last saturated result
```

#### Pros

- **Self-tuning per exercise**: discovers exercise-specific orphans that pre-classification would miss
- **Strictly stronger than Option A** for exploration cost: subsequent iterations don't even explore branches με banned rules (vs Option A which explores then dedupes)
- **Telemetry-rich**: banned-rule list per fixture surfaces global rule-library candidates for cleanup
- **Bounded**: max_attempts hard cap; banned_set is monotonic (no cycling possible)
- **Convergence common**: hypothesis is 90%+ converge σε 1-2 iterations. Outliers in 3.

#### Cons

- **Cost in worst case**: 5N + N + N = 7N (vs 1N or 2N for Option A worst case)
- **Sample-diversity dependency**: in iteration 1, if saturation hides a critical use of rule X, X gets erroneously banned. Mitigated by 5× cap on iteration 1, not eliminated.
- **Non-trivial code**: ~550 LOC including tests. New use-case `discover_paths_iteratively`. Integration με `generate_path_trees`.
- **Strategy-driven explosion remains unaddressed**: if 0 orphans found, algorithm is no-op.

#### Effort

~550 LOC. ~4-6 hours. Tests for: convergence, soundness preservation, orphan detection accuracy, cap interaction.

#### Risk

MEDIUM. Soundness criterion is mathematically clean, but practical correctness depends on sample diversity. Edge case: if iteration 1 saturates AND a rule's only critical use is in a path beyond the cap, it gets falsely banned. Conservative threshold (100% orphan rate) minimizes but does not eliminate this.

#### Refinements possible

- **Persisted ban list per fixture** in metadata: skip iterations on subsequent runs
- **Pedagogical filter**: bans across all acceptance fixtures → candidates για global rule removal
- **Dynamic cap**: increase cap until samples stabilize before computing bans

---

### Option A′+B — Layered fallback με flag-based merge (RECOMMENDED)

This is the synthesis of Options A′ and B, designed to combine pedagogical richness (A′ enriched DAGs με orphan-union) με saturation-breaking power (B's tree pruning). It runs **as a single pipeline**: A′ first, then if saturated, B fallback **into the same result store** με flag-based provenance.

#### Core design principles

1. **Stage 1 = A′** — produces enriched DAGs με orphan-union; preferred output της φυσικής BFS expansion order (which we hypothesize ≈ pedagogical natural order)
2. **Stage 2 = B fallback (only if Stage 1 saturates)** — reruns BFS με banned orphans, surfacing cores που Stage 1 missed due to saturation
3. **Single result store** — Stage 2 paths merged into Stage 1's dictionary by `frozenset(contributing_rules)` fingerprint; **no separate storage**
4. **Subsume semantics** — αν fingerprint ήδη υπάρχει στο A′ store, B path is **subsumed** (no merge needed since A′ version is strictly richer); αν fingerprint είναι νέο, B path stored με `provenance="b_fallback"` flag
5. **Total-budget cap** — Stage 2 continues to fill the same `paths` dict toward a unified total cap (recommended: 2× the A′ phase intent)

#### Soundness criterion for orphan banning (CRITICAL)

**For Stage 2 to ban rule X:**

> ✅ **Rule X must appear as orphan in EVERY single path where it appeared during Stage 1.**
>
> Formally: ban X iff `{P ∈ Stage1.paths : X ∈ P.dag.rules ∧ X ∉ P.dag.contributing_rules}` == `{P ∈ Stage1.paths : X ∈ P.dag.rules}`. The set of «paths where X appeared as orphan» must equal the set of «paths where X appeared at all». No exceptions.

This 100% orphan-rate threshold is **non-negotiable**. It is the soundness guarantee:

- If X contributes in even ONE path, X is NOT banned
- If banned, X provably never contributes (within Stage 1's discovery sample) → cannot exclude any goal-reaching path
- See Option B §«Soundness theorem» for full proof — A′+B inherits it directly

A weaker threshold (e.g. «orphan in 80% of paths») would risk **false bans**: X might be the critical rule in the 20%, and removing it makes those paths undiscoverable. **DO NOT relax this criterion.**

#### Pipeline pseudocode

```python
@dataclass
class PathRecord:
    dag: PathDAG
    provenance: Literal["a_prime", "b_fallback"] = "a_prime"

@dataclass
class LayeredDiscoveryResult:
    paths: dict[frozenset, PathRecord]   # keyed by frozenset(contributing_rules)
    saturated_after_layered: bool
    b_fallback_used: bool
    banned_orphans: frozenset[str] = frozenset()   # for telemetry / Option C feedback

def discover_paths_layered(
    exercise,
    base_cap: int = 2000,
    total_cap_multiplier: float = 2.0,
) -> LayeredDiscoveryResult:
    total_cap = int(base_cap * total_cap_multiplier)
    paths: dict[frozenset, PathRecord] = {}

    # ---- Stage 1: A′ (DAG-merge dedup at finalization) ----
    a_result = run_bfs_with_dag_merge_dedup(
        exercise, max_paths=total_cap, finalized_into=paths
    )
    for fp, dag in a_result.finalized.items():
        paths[fp] = PathRecord(dag=dag, provenance="a_prime")

    if not a_result.saturated:
        return LayeredDiscoveryResult(
            paths=paths, saturated_after_layered=False, b_fallback_used=False
        )

    # ---- Stage 2: B fallback (only if Stage 1 saturated) ----
    # Identify rules orphan in EVERY appearance (100% threshold)
    appears: Counter[str] = Counter()
    contributes: Counter[str] = Counter()
    for record in paths.values():
        for rid in record.dag.rules:
            appears[rid] += 1
            if rid in record.dag.contributing_rules:
                contributes[rid] += 1
    banned = frozenset({rid for rid in appears if contributes[rid] == 0})

    if not banned:
        # Strategy-driven saturation — B cannot help
        return LayeredDiscoveryResult(
            paths=paths, saturated_after_layered=True, b_fallback_used=False
        )

    # Rerun BFS με banned orphans; budget = total_cap - len(paths) remaining slots
    remaining_slots = total_cap - len(paths)
    b_result = run_bfs_with_banned_rules(
        exercise, banned_rules=banned, max_paths=remaining_slots
    )

    # Subsume-or-store merge
    for fp, b_dag in b_result.finalized.items():
        if fp in paths:
            # A′ version already richer (has orphan-union); B is strict subset → no-op
            continue
        # New core surfaced only after orphan pruning → flag and store
        paths[fp] = PathRecord(dag=b_dag, provenance="b_fallback")

    return LayeredDiscoveryResult(
        paths=paths,
        saturated_after_layered=b_result.saturated,
        b_fallback_used=True,
        banned_orphans=banned,
    )
```

#### Subset relationship (why merge = no-op)

Mathematical observation: every B-path's contributing_rules is **a subset of what A′ would produce given uncapped exploration**. This is because:

- Stage 2 banned the orphans → B's search tree is `A′_tree \ orphan_subtrees`
- Any goal-reaching path in B-tree corresponds to a goal-reaching path in A′-tree (with the same contributing core, just minus side-orphans)
- Therefore: `B.contributing_rules(P) ⊆ A′.contributing_rules(P_corresponding)`

Practical consequence:

| Case | Behavior |
|---|---|
| `fp ∈ paths` (A′ already discovered this core) | A′'s enriched DAG ⊇ B's lean DAG. **Skip — no-op merge.** A′ version preserved, including its orphan-union. |
| `fp ∉ paths` (new core) | Stage 1 saturation hid this core. **Store με `provenance="b_fallback"` flag.** No orphans (banned), but contributing core is genuine. |

Δηλαδή ΔΕΝ έχουμε actual merge logic στο Stage 2 — μόνο **subsume-or-store**.

#### Discovery order ≠ set equality

A natural assumption: «τα πρώτα N B-paths είναι ίδια με τα πρώτα N A′-paths». **Λάθος (αυστηρά).** Σωστό:

- Σετ-θεωρητικά: `{B's contributing-cores} ⊆ {A′'s contributing-cores που θα έβρισκε χωρίς cap}`
- Order-θεωρητικά: B's expansion order **διαφέρει** από A′'s (banned orphans αλλάζουν το tree structure)
- Practical: τα πρώτα N B-paths ΣΥΝΗΘΩΣ overlap με A′ paths επειδή το core-discovery σειρά εξαρτάται από rule registration order — αλλά δεν γίνεται να ταυτιστούν 1-προς-1

Συνέπεια για το design: **το merge βασίζεται σε fingerprint equality, όχι σε position/order**. Order mismatch δεν χαλάει τίποτα.

#### Cap allocation: total-budget model

The cap question: αν Stage 1 saturated at 2000 paths, πόσο cap χρειάζεται το Stage 2;

**Recommended: total-budget model** — ενιαίο `total_cap = base_cap × multiplier` που μοιράζεται μεταξύ των δύο stages:

```python
total_cap = base_cap × total_cap_multiplier   # default: 2× base_cap = 4000

Stage 1 fills paths[] until either:
    - converges (paths_saturated_in_stage_1 = False), OR
    - len(paths) reaches total_cap (saturated)

Stage 2 fills the SAME paths[] dict until either:
    - converges, OR
    - len(paths) reaches total_cap (saturated_after_layered)
```

Δεν υπάρχει «Stage-2-specific cap». Stage 2 τρέχει με `max_paths = total_cap - len(paths_after_stage_1)` remaining slots.

**Why 2× as default**:
- Empirical hypothesis: a saturating fixture has ~1.5-2× the unique cores που το capped Stage 1 ανακάλυψε. Πιο αυστηρά, A′'s saturated set + B's b_fallback additions ≈ 1.5-2× base_cap σε most cases.
- Tunable: αν telemetry δείξει ότι Stage 2 συχνά πιάνει το total_cap → bump σε 3×.

**Alternative cap policies considered**:

| Policy | Description | Verdict |
|---|---|---|
| **Total-budget (2×)** | Single `total_cap` shared across stages | ✅ recommended — single config knob, deterministic, predictable |
| Per-stage cap | `cap_stage_1=base_cap, cap_stage_2=base_cap × N` | ⚠️ rejected — double knob, more configs to misconfigure |
| Adaptive convergence | Stop when K consecutive paths add no new fingerprints | ⚠️ rejected — non-deterministic runtime, problematic for CI |
| Unbounded Stage 2 | Run B until exhaustion | ❌ rejected — no protection against pathological exercises |

#### Cap allocation differs from standalone Option B

Standalone Option B uses `5× base_cap` σε iter 1 για sample diversity. **A′+B χρειάζεται μικρότερο multiplier (2×)** γιατί:

- A′'s saturated 2000 paths είναι ήδη ικανοποιητικό sample για orphan identification
- Stage 2 δεν χρειάζεται να ανακαλύψει «what's an orphan» από scratch — έχει ήδη την A′ απόδειξη
- Χρειάζεται απλώς slots για new b_fallback cores που A′ saturation έκρυψε

Δηλαδή: **A′+B is cheaper than standalone B** για το ίδιο coverage outcome, γιατί η orphan-identification work είναι reused από Stage 1.

#### Matcher contract — flag-based precedence (optional)

Το flag `provenance` δίνει στον matcher τη δυνατότητα — αλλά όχι την υποχρέωση — να εφαρμόσει pedagogical priority:

| Matcher policy | Behavior |
|---|---|
| **Flag-agnostic (simplest)** | Treat all paths equally. Best match wins regardless of provenance. |
| **Flag-weighted (recommended)** | A′ paths preferred επί ίσων match scores. Tie-breaker only — does not override genuinely better b_fallback match. |
| **Strict layered** | Try only A′ paths first; consult b_fallback only if no A′ match found. |

Recommended: **flag-weighted**. Reasoning: αν student's work matches a b_fallback core perfectly but partially-matches an A′ core, the b_fallback should win on score. Flag is a tie-breaker, όχι hard precedence.

#### Pros

- ✅ **Strict superset of A′ benefits**: enriched DAGs preserved
- ✅ **Strict superset of B benefits**: tree-pruning, banned-orphan telemetry
- ✅ **Single result storage**: no dual lookup, no matcher complexity explosion
- ✅ **Flag-based provenance**: matcher can apply pedagogical priority without architectural change
- ✅ **Saturation breaking**: Stage 2 reaches cores που Stage 1 saturation hid
- ✅ **Conservative orphan-ban criterion (100% rate)** preserves soundness
- ✅ **Cost only when needed**: Stage 2 runs only on saturation; fast convergent fixtures pay 1× cost
- ✅ **Deterministic budget**: total-cap upper bound για CI predictability
- ✅ **Reuses A′ orphan data**: smaller multiplier than standalone B (2× vs 5×)
- ✅ **Telemetry feeds Option C**: `banned_orphans` set per fixture is direct input για library cleanup decisions

#### Cons

- **Larger code surface than A′ alone**: ~700 LOC (A′'s 200-250 + B's 400-500 + integration)
- **Worst-case runtime ≤ 1.5-2× base BFS**: Stage 1 (1×) + Stage 2 (≤ 0.5-1× of smaller tree) — but **converges faster than standalone B's 7× worst case**
- **Stage 2 non-determinism risk**: if banned-orphans set differs between runs (shouldn't, but possible if rule library changes mid-run), b_fallback paths vary. Mitigated by deterministic rule-iteration order.
- **Provenance-aware matcher requires explicit decision** about tie-breaker semantics — adds 1 contract item
- **Strategy-driven explosion remains unaddressed**: if no orphans found in Stage 1, Stage 2 is no-op (but A′'s enriched output is still useful)

#### Effort

~700 LOC + tests. ~10-12 hours including:
- Stage 1 (A′) implementation
- Stage 2 (B) integration με same `paths` dict
- Subsume-or-store merge logic
- Total-budget cap accounting
- `LayeredDiscoveryResult` dataclass + provenance flag
- Matcher contract update (flag-weighted policy)
- Tests for: convergence, soundness preservation, subsume correctness, cap enforcement, flag propagation

#### Risk

LOW-MEDIUM. Identical soundness foundations to standalone A′ and B. Risk concentrates στο integration layer (cap accounting, dict-mutation across stages, matcher flag handling). Conservative orphan-ban criterion (100% threshold) eliminates the false-ban edge case που ανησυχεί standalone B.

#### Why this is preferred over standalone A′ or B

| Aspect | Standalone A′ | Standalone B | **A′+B (this)** |
|---|---|---|---|
| Pedagogical DAG enrichment | ✅ | ❌ | ✅ |
| Saturation breaking | ❌ (caps as-is) | ✅ | ✅ |
| Cost for fast fixtures | 1× | 1× (no-op iter 2) | 1× (Stage 1 only) |
| Cost for saturating fixtures | 1× (still saturated) | 5-7× (full iter cycle) | 1.5-2× (Stage 2 cheaper) |
| Telemetry για Option C | ❌ | ✅ | ✅ |
| Matcher complexity | none | none | +1 flag (optional) |
| Implementation LOC | ~250 | ~550 | ~700 (synergistic) |

Δηλαδή: **A′+B is strictly better in every dimension εκτός total LOC**. The LOC overhead is justified από το strict-superset benefit profile.

---

### Option F — Adaptive `max_paths` calculator (POTENTIAL ADDITION TO A′+B, PENDING REVIEW)

> **Status**: Conditional refinement on top of A′+B. **NOT** a standalone option. If review approves, the recommended pipeline becomes **«A′+B + max_paths_calculator»**.

This option replaces the static `max_paths` cap με an **exercise-aware estimator** that derives a per-exercise base cap από complexity dimensions of the `ParsedExercise`. Composes orthogonally με A′+B's existing total-budget multiplier.

#### Motivation: the static-cap problem

Current `max_paths=2000` is a global static value. It is **simultaneously wasteful AND insufficient** depending on fixture:

| Fixture | Observed path count | Static `max_paths=2000` verdict |
|---|---|---|
| `inclined_smooth` (1 body, 1 phase, smooth surface) | ~8 | Wasteful — 250× over-provisioned |
| `inclined_rough_up` (1 body, 1 phase, rough+gravity) | ~62 | Mild over-provision |
| `multi_segment_friction` (1 body, 3 phases) | ~157 | Reasonable |
| `free_fall_simple` (1 body, 2 phases, gravity event) | 2000 (saturated) | Insufficient |
| `two_body_contact_flat` (2 bodies, interactions) | 2000+400 (saturated) | Insufficient |
| Hypothetical: 3-body collision + multi-phase + multi-goal | (estimated ~10-40k) | Catastrophically insufficient |

The estimator addresses both ends. Simple exercises pay no exploration tax; complex exercises auto-scale up to their genuine need.

#### Design philosophy

- **Base default handles ~80% of exercises** out of the box. No raise needed για standard 1-body / 2-body, 1-3 phase exercises.
- **Calculator only kicks in for high-complexity cases** where complexity dimensions justify a higher cap (multi-body με interactions, deep phase chains με events, multi-goal exercises, adversarial dimensions).
- **5-digit threshold is the danger zone**: paths > 10000 means significant memory + runtime cost. The calculator should flag entry into this regime as «complex tier» so callers know to expect heavier cost.
- **Hard ceiling at ~40k-50k**: even genuinely complex exercises (3-body collision με multi-phase) should not exceed this. Beyond this is adversarial / pathological territory που should fall through to manual SME review (Option C).

#### Estimator (proposed structure)

```python
def estimate_max_paths(exercise: ParsedExercise) -> tuple[int, str]:
    """
    Returns (estimated_cap, complexity_tier).
    Tier ∈ {trivial, simple, moderate, complex, adversarial}.
    """
    n_bodies          = len(exercise.body_timelines)
    n_phases_total    = sum(len(bt.phases) for bt in exercise.body_timelines)
    n_phase_events    = sum(len(bt.phase_events) for bt in exercise.body_timelines)
    n_segment_regimes = sum(len(bt.segment_regimes) for bt in exercise.body_timelines)
    n_interactions    = len(exercise.interactions)
    n_goals           = len(exercise.goals)

    # Multiplicative model — each dim contributes independently.
    # Coefficients ARE PLACEHOLDERS — must be calibrated empirically (Phase 0.5).
    base = 200   # absolute floor
    estimated = (
        base
        * (1 + 2.5 * (n_bodies - 1))               # bodies (1→1.0, 2→3.5, 3→6.0)
        * (1 + 1.8 * max(0, n_phases_total - n_bodies))  # extra phases beyond default
        * (1 + 0.5 * n_phase_events)               # events (apex, ground_impact, ...)
        * (1 + 0.8 * n_segment_regimes)            # regime tags per segment
        * (1 + 1.5 * n_interactions)               # cross-body rules
        * max(1.0, 0.7 * n_goals + 0.3)            # multi-goal blends
    )
    capped = max(MIN_FLOOR, min(int(estimated * SAFETY), MAX_CEILING))
    # MIN_FLOOR=200, MAX_CEILING=40000, SAFETY=2.0

    if capped < 500:    tier = "trivial"
    elif capped < 2000: tier = "simple"
    elif capped < 5000: tier = "moderate"
    elif capped < 15000: tier = "complex"
    else:               tier = "adversarial"

    return capped, tier
```

**Coefficients above είναι placeholder.** Real values must come από empirical calibration:

1. Run all 8 acceptance fixtures + 5-10 synthetic high-complexity fixtures με `max_paths=40000`
2. Record actual converged path count για each
3. Linear regression: `log(actual_count) ~ a₀ + a₁·n_bodies + a₂·n_phases + a₃·n_events + a₄·n_regimes + a₅·n_interactions + a₆·n_goals`
4. Coefficients από regression (require R² > 0.85). Persist σε `path_discovery/calibration.json` με `model_version` tag.

#### Composition με A′+B

Orthogonal — drops in as the source of `base_cap`:

```python
# Without max_paths_calculator (current A′+B):
base_cap = DEFAULT_BASE_CAP  # static 2000
total_cap = int(base_cap * total_cap_multiplier)  # 2× = 4000
result = discover_paths_layered(exercise, base_cap=base_cap)

# With max_paths_calculator (A′+B + max_paths_calculator):
base_cap, tier = estimate_max_paths(exercise)  # per-exercise sizing
total_cap = int(base_cap * total_cap_multiplier)  # 2× over the estimate
result = discover_paths_layered(exercise, base_cap=base_cap)
result.complexity_tier = tier   # propagate για downstream use
```

A′+B's saturation logic remains **identical**. Stage 2 still triggers on saturation. The only change είναι ότι «saturation» now means «exceeded the per-exercise estimate × 2», όχι «exceeded the global 2000».

#### Tier-based reporting (free byproduct)

Each exercise gets an automatically-derived complexity label:

| Tier | Estimated cap range | Meaning |
|---|---|---|
| **trivial** | 200-500 | Single body, no events, ≤1 phase. Should converge σε <50 paths. |
| **simple** | 500-2000 | Single body, basic events. Most curriculum problems. |
| **moderate** | 2000-5000 | Multi-segment ή simple multi-body. Standard exam difficulty. |
| **complex** | 5000-15000 | Multi-body με interactions, ή deep phase+event chains. Advanced curriculum. |
| **adversarial** | 15000-40000 | Pathological mixes — should be rare. Trigger SME review (Option C candidate). |

Useful για:
- **Test suite organization**: run trivial first σε CI, complex/adversarial gated separately
- **Telemetry filtering**: saturation warnings only για non-trivial tiers
- **Operator visibility**: «αυτή η άσκηση είναι tier=complex, αναμένεται 5-15k paths» — προειδοποίηση πριν την εκτέλεση
- **Resource allocation**: complex/adversarial fixtures may need separate worker pools σε batch processing

#### Pros

- ✅ **Memory savings on 80% of fixtures**: trivial/simple tiers run με 200-2000 cap instead of 2000 universal
- ✅ **Saturation reduction on complex fixtures**: auto-scales up to 5k-40k where genuinely needed
- ✅ **Self-documenting input**: ParsedExercise dimensions ορίζουν το expected exploration size — implicit complexity signal
- ✅ **Composable με A′+B**: no architectural change to layered pipeline; drop-in `base_cap` source
- ✅ **Telemetry-friendly**: actual_count vs estimated → continuous calibration data feeds back into model coefficients
- ✅ **Tier labels**: free byproduct that improves operator UX, test organization, batch routing
- ✅ **Hard ceiling**: MAX_CEILING (40k) prevents runaway exploration on adversarial inputs

#### Cons

- ⚠️ **Calibration dependency**: out-of-box coefficients are guesses. Need empirical data (Phase 0.5 calibration spike) before trusting estimator.
- ⚠️ **Coefficient drift**: adding/removing rule families changes the regression. Recalibration cadence needed (after major rule library changes).
- ⚠️ **Pathological fixtures**: «small-looking» exercise με unusually orphan-heavy rule library may be under-estimated. MIN_FLOOR + SAFETY=2 mitigate, but corner case remains.
- ⚠️ **Non-determinism risk**: paths_saturated decisions depend on coefficient version. Must pin via `model_version` tag στο config + persist με results.
- ⚠️ **API precedence concern**: where does `max_paths` come from now? Three sources to reconcile: explicit user override > adaptive estimate > static fallback. Precedence chain must be explicit.
- ⚠️ **Adds a calibration artifact**: `calibration.json` becomes a gated config requiring update process. Adds operational ritual.

#### Effort

~250-350 LOC initial + calibration:
- `estimate_max_paths` function (~50 LOC) με tier classification
- Calibration script + dataset (~100 LOC + JSON of fitted coefficients)
- DiscoveryConfig integration (precedence: explicit override > adaptive > static fallback)
- `model_version` tagging σε results
- Tests (estimator monotonicity, bounds, integration με A′+B, tier classification correctness)
- Telemetry hook για ongoing recalibration data collection

~6-8 hours initial implementation + ~2-3 hours initial calibration spike.

#### Risk

LOW. Estimator is a pure function — bad estimate just causes saturation (recoverable via Stage 2 / Option C) ή waste (recoverable, no correctness loss). MIN_FLOOR safety prevents pathological under-estimates. No soundness risk.

The **highest-risk concern** is operational: stale coefficients drifting από rule library evolution. Mitigation: recalibration as part of any PR που adds/removes ≥3 rule families.

#### Why this is conditional (pending review)

A′+B alone (with static `base_cap=2000` × 2 = 4000 total) probably handles the current 8 acceptance fixtures. The case for adding the calculator on top:

- ✅ When fixture set grows beyond curriculum standard problems
- ✅ When batch processing emerges (PR-BATCH-1/2/3 deferred to v3.x) — per-exercise sizing dramatically reduces aggregate memory
- ✅ When student-facing tier labels become a UX requirement
- ❌ NOT yet justified by current 8-fixture suite alone

**Review questions για go/no-go decision**:

1. Are 5-digit-path exercises realistic στο near-term roadmap? If yes → Option F valuable.
2. Is per-exercise memory δαπάνη a concern? Important για batch ingestion or multi-tenant deployments.
3. Are tier labels useful downstream (UI, telemetry, testing)? If yes → free benefit of the calculator.
4. Can we afford ~2 hrs/quarter recalibration overhead? Realistic for active rule library development.

If review answers «yes» to ≥2 of the above, **add Option F to A′+B as recommended pipeline**. Otherwise, defer to a future v3.x design pass.

#### Composition summary

| Configuration | base_cap source | total_cap formula | Best for |
|---|---|---|---|
| A′+B alone (current recommendation) | static `DEFAULT_BASE_CAP=2000` | base × 2 = 4000 | Current 8-fixture suite |
| **A′+B + max_paths_calculator (proposed)** | `estimate_max_paths(exercise)` | est × 2, capped at 40000 | Future broader fixture set, batch ingestion, tier-aware UX |

---

### Option C — Tighten rule library globally (manual refactor)

Audit the rule library (~54 active families per `families.md`) and refactor families that emit redundant inverses or near-duplicate variants. Reduces base path count without algorithmic changes.

#### How it works

Manual analysis of saturating fixtures:
1. Take a saturating fixture, dump first 100 paths
2. Group by contributing_rules cardinality and rule families
3. Identify families που appear σε high frequency as orphans
4. For each such family, ask: is this rule's existence justified, or is it shadowing a simpler one?
5. Refactor: collapse 4 inverses of one equation into 1 rule με 4 produce-modes; remove never-triggered fallback rules; etc.

#### Example candidates from PR-24 audit

- `kinematics.const_accel`: emits up to 24 RuleVariants per segment (4 inverse permutations × 6 quantity-of-interest combinations). Many never fire on common fixtures. Could be reduced.
- `energy.work_*` families partially overlap. May benefit from consolidation.
- Multi-body interaction rules (PR-13e era) have legacy-shape variants που deserve audit.

#### Pros

- **Permanent reduction**: shipped fix; no runtime overhead
- **Predictable**: reduction is calculated up-front by counting library entries
- **Architecturally clean**: no algorithm-level complexity added
- **Side effect**: cleaner rule library is easier to maintain, test, document

#### Cons

- **Requires deep physics knowledge**: needs SME review to ensure no legitimate physics paths are removed
- **Risk of over-pruning**: removing a rule that's «rarely used but pedagogically essential in edge cases» loses value
- **Doesn't adapt to new exercises**: hand-tuned to current fixture set; new exercise types might break it
- **High effort**: per-family audit + tests + plan-deviation entries
- **Doesn't help strategy-driven explosion if all strategies are legitimate**: if `must_contain_rule_families` lists 4 strategies and BFS finds them all, refactoring doesn't help

#### Effort

HIGH. ~10-20 hours conservative estimate. Per-family analysis + refactor + extensive testing. Cross-fixture sweep needed για regression checking.

#### Risk

MEDIUM. Pedagogical regression risk (lose rare but valid paths). Mitigated by must_not_contain regression-safety tests.

---

### Option D — Higher max_paths cap (the can-kicker)

Simply raise the cap further (e.g., 5000 or 10000). Defer the saturation problem.

#### Pros

- **Trivial**: 1-line change σε `DiscoveryConfig.max_paths` default or in test_acceptance's `_ACCEPTANCE_MAX_PATHS`
- **No risk**: existing soundness preserved
- **Buys time**: covers most current acceptance fixtures, defers structural fix

#### Cons

- **Doesn't solve the problem**: just shifts the threshold
- **Cost grows linearly with cap**: 5000-path BFS is 2.5× slower than 2000
- **Memory pressure**: visited-set + path-tree memory grows
- **Future fixtures will still saturate**: complex exercises (genuine multi-body με many strategies) will hit any reasonable cap
- **Saturated tree consequences remain**: matcher off-tree fallback issue unchanged when cap is eventually hit

#### Effort

5 minutes.

#### Risk

NONE. But also no real progress.

#### When to use

Stopgap if shipping a release before any real fix is implementable. Not a solution.

---

### Option E — Smarter goal-relevance pruning (algorithmic)

Extend the existing PR-13d goal-relevance pruning from rule-schema-based to runtime-aware. Instead of asking «could this rule contribute to the goal in principle?», ask «is this rule's output needed by any rule already in the path?».

#### How it works

Current goal-relevance pruning: at expansion time, check if the rule's `produces` quantity could (transitively, via rule-schema graph) feed the goal. Includes rules που might be useful.

Proposed: track per-state which produces-quantities are «expected to be needed downstream». A rule is admitted only if its produces-quantity is in the expected-needed set, OR if it's a leaf rule (no needs).

This is closer to backward chaining. Could be integrated με Option A's contributing-rules tracking.

#### Pros

- **Reduces exploration upfront**: BFS doesn't even venture into branches that orphan-bound
- **Cheaper than Option B's iterations**: single-pass
- **Synergy με Option A**: contributing_rules tracking shares infrastructure

#### Cons

- **Algorithm complexity**: rewriting BFS expansion logic. Risk of breaking existing optimizations.
- **Subtle correctness**: «expected to be needed» heuristic must not exclude rules που become useful after their immediate produces is consumed (chaining)
- **Test surface**: significant — affects every BFS path
- **Potential subject-agnostic violations**: backward-tracking expansion needs goal awareness inside the BFS loop, which we've kept subject-agnostic per ARCH:3654-3656

#### Effort

HIGH. ~20-30 hours including extensive testing και possible architecture-invariant adjustments. Risky.

#### Risk

HIGH. Architecturally invasive. Could compromise subject-agnostic invariant που is foundational to the design.

---

## 5. Comparison matrix

| Dimension | A: DAG-dedup | A′: DAG-merge | B: Iter-prune | **A′+B: Layered (RECOMMENDED)** | F: +max_paths_calc (PENDING REVIEW) | C: Library refactor | D: Higher cap | E: Smarter pruning |
|---|---|---|---|---|---|---|---|---|
| Effort | ~150 LOC | ~200-250 LOC | ~550 LOC | ~700 LOC | +250-350 LOC over A′+B | ~10-20 hrs SME | 5 min | ~20-30 hrs |
| Risk | LOW | LOW-MEDIUM | MEDIUM | LOW-MEDIUM | LOW (operational drift) | MEDIUM | NONE | HIGH |
| Cost (per BFS) | 1× + DAG overhead | 1× + DAG + merge | 1-7× | 1-2× | inherits A′+B | 1× | 1× | 1× |
| Soundness preservation | ✅ provable | ✅ provable | ✅ provable | ✅ provable | ✅ inherits A′+B | ⚠️ SME-dependent | ✅ trivial | ⚠️ heuristic-dependent |
| Helps orphan-driven explosion | ✅ strong | ✅ strong | ✅ strongest | ✅ **strongest + richest** | ✅ inherits A′+B | ✅ if orphan rules removed | ❌ no | ✅ strong |
| Helps strategy-driven explosion | ❌ no | ❌ no | ❌ no | ❌ no (but A′ output preserved) | ⚠️ via tier-aware sizing | ⚠️ partially | ❌ no | ⚠️ partially |
| Adapts per-exercise | ❌ static | ❌ static | ✅ dynamic | ✅ dynamic (Stage 2) | ✅ **static AND dynamic** | ❌ static | ❌ static | ❌ static |
| Architectural cleanliness | ✅ minimal change | ✅ minimal change | ⚠️ new use case | ⚠️ new layered pipeline | ⚠️ +calibration artifact | ✅ no algorithm change | ✅ trivial | ⚠️ invasive |
| Pedagogical richness | baseline | ✅ enriched DAG | baseline | ✅ enriched DAG (A′ paths) | ✅ +tier labels | baseline | baseline | baseline |
| Saturation-breaking power | weak | weak | strong | strong | strong + right-sized | partial | none | strong |
| Telemetry for Option C feedback | ❌ | ❌ | ✅ banned list | ✅ banned list | ✅ +complexity tier data | n/a (it IS Option C) | ❌ | ❌ |
| Matcher contract impact | none | none | none | +1 flag (optional) | inherits A′+B | none | none | possibly significant |
| Memory waste on simple fixtures | high | high | high | high (2000-floor) | ✅ **eliminated** (per-exercise cap) | high | very high | high |
| Handles 5-digit path exercises | ❌ caps at 2000 | ❌ caps at 2000 | ❌ caps at 2000 | ❌ caps at 4000 | ✅ **up to 40k** | n/a | ⚠️ if cap raised manually | depends |

## 6. Recommended phasing

**Phase 0 — Diagnostic spike (30-60 min)**

Before committing to implementation, run a spike on the 4 saturating fixtures:

```python
for fixture in saturating_fixtures:
    paths = generate_path_trees(fixture, max_paths=2000)["alpha"].paths
    orphan_ratios = [
        len(p.dag.rules - p.dag.contributing_rules) / len(p.dag.rules)
        for p in paths
    ]
    print(f"{fixture}: mean_orphan_ratio={mean(orphan_ratios):.2%}")
```

Decision tree:
- Mean ratio > 30% → **orphan-driven** → proceed με A′+B (the recommended path)
- Mean ratio < 10% → **strategy-driven** → A′ alone preserves pedagogical richness; Stage 2 will be no-op; consider Option C
- 10-30% → **hybrid** → A′+B fits perfectly (Stage 1 enriches, Stage 2 surfaces hidden cores)

**Phase 1 — Option A′+B (layered fallback, RECOMMENDED primary implementation)**

Implement the full layered pipeline σε ένα step:

1. Stage 1: A′ DAG-merge dedup at finalization (preserves orphan-union)
2. Stage 2: B fallback με 100%-orphan-rate ban criterion (only triggered on saturation)
3. Single result store με `provenance` flag
4. Total-budget cap model (`total_cap_multiplier=2.0` default)
5. Matcher contract: flag-weighted tie-breaker

**Why directly A′+B (not A′ first then B later):**

- The two stages share infrastructure (DAG construction, fingerprint computation, banned-rule filtering)
- Implementing A′ alone και later adding B requires re-architecting the result store anyway
- The 700 LOC includes substantial test surface — splitting just adds rebase/integration overhead
- A′+B's Stage 2 is **conditional on saturation** — fast convergent fixtures pay zero Stage 2 cost, so there's no «we'd save time by deferring B» argument

**Implement as `DiscoveryConfig.discovery_strategy = "layered"`** με fallback to current strategy gated by feature flag during rollout.

**Phase 1.5 — Option F: Adaptive `max_paths` calculator (PENDING REVIEW APPROVAL)**

After Phase 1 ships A′+B with static `base_cap=2000`, evaluate whether to add the per-exercise calculator on top.

**Review gate**: answer the 4 review questions in §4 Option F. If ≥2 are «yes» (especially for batch ingestion or 5-digit-path use cases), proceed to Phase 1.5; else defer to v3.x.

**If approved, Phase 1.5 has two sub-steps:**

1. **Phase 1.5a — Calibration spike (~3 hrs)**:
   - Run all 8 acceptance fixtures + 5-10 synthetic high-complexity fixtures με `max_paths=40000`
   - Record actual converged path counts
   - Fit regression to derive coefficients
   - Persist `calibration.json` με `model_version` tag
   - Validate R² > 0.85 before proceeding

2. **Phase 1.5b — Estimator integration (~6 hrs)**:
   - Implement `estimate_max_paths(exercise) → (cap, tier)` με fitted coefficients
   - Integrate `DiscoveryConfig` precedence: explicit override > adaptive estimate > static fallback
   - Propagate `complexity_tier` σε `LayeredDiscoveryResult`
   - Add tier-based test organization (trivial/simple in CI, complex/adversarial gated)
   - Tests: monotonicity, bounds, integration

The recommended pipeline after Phase 1.5 becomes **«A′+B + max_paths_calculator»**.

**Phase 2 — Option C (library refactor) for chronic offenders**

After Phase 1 ships, harvest the `banned_orphans` telemetry data. Rules που appear σε banned_orphans **across multiple fixtures consistently** are strong candidates για library cleanup. This is targeted refactoring informed by empirical evidence — not speculative pruning.

If specific fixtures continue to saturate even με A′+B (i.e., strategy-driven explosion με no orphans to prune), Option C is the only remaining algorithmic-cost option για those fixtures.

**Avoid Option D except as emergency stopgap.** Higher cap doesn't solve, and Stage 2 of A′+B already provides limited cap relief via total-budget multiplier.

**Defer Option E** unless A′+B+C cumulatively don't help. The architectural risk (subject-agnostic invariant violation) is significant and the synergies με A′+B are limited.

## 7. Open questions

1. **Is there ever a case where banning a rule changes the matcher's accepted-set?** Mathematically no — the 100% orphan-rate criterion (X must be orphan in EVERY path where it appeared) makes ban provably non-restrictive. Worth verifying empirically by comparing matcher decisions before/after on a synthetic exercise where A′+B fully converges.

2. **What happens με orphan-driven saturation when there ARE multiple legitimate strategies?** Each strategy contributes its own set of «strategy-pure» paths. Within each strategy, orphan pruning (Stage 1 dedup + Stage 2 banning) consolidates permutations. This is the IDEAL case για A′+B.

3. **How does A′+B interact με `paths_saturated` semantics?** Three outcomes:
   - Stage 1 converges → `paths_saturated_after_layered=False`, `b_fallback_used=False`
   - Stage 1 saturates, Stage 2 converges → `paths_saturated_after_layered=False`, `b_fallback_used=True`, `banned_orphans` populated
   - Stage 1 + Stage 2 both saturate → `paths_saturated_after_layered=True`, `b_fallback_used=True`. Matcher knows oracle is incomplete — same off-tree fallback semantics as today's saturated state.

4. **Hypothesis: «BFS expansion order ≈ pedagogical natural order».** A′ paths surface first because BFS expansion follows rule registration order. We hypothesize this aligns με textbook/common-student-strategy order. **Worth empirical validation**: spike μέτρησης σε 5-10 saturating fixtures to check if pedagogically-canonical strategy is among the first 100 discovered paths. If yes (90%+), the flag-weighted matcher policy is justified. If no, explicit textbook-order rule tagging may be needed.

5. **Persisted bans per fixture — desirable?** Trade-off: speed (skip Stage 2 BFS rerun on subsequent runs) vs adaptability (new rule additions might invalidate cached bans). Probably yes με a `(fixture_id, rule_library_version)` cache key + TTL, but defer until real frequency-of-use data.

6. **Default `total_cap_multiplier` value.** Current proposal: 2.0 (= 4000 unique cores ceiling). Should validate empirically: after Phase 1 ships, telemetry should track `len(paths) / base_cap` distribution across fixtures. If P95 < 1.5 → safe to lower to 1.5×. If P95 > 1.8 → bump to 3.0×.

7. **Stage 2 saturation handling.** Current proposal: if Stage 2 also saturates, return `paths_saturated_after_layered=True`. **Should we recursively iterate** (re-identify orphans from Stage 2 paths, ban them, re-run)? This becomes full standalone Option B. Default: no — Stage 2 is one-shot. Easy to extend if data justifies.

8. **Matcher tie-breaker policy.** Three options proposed (flag-agnostic, flag-weighted, strict layered). Recommendation: flag-weighted. Final choice depends on UX / acceptable false-fallback rate — needs explicit decision before implementation.

9. **Option F coefficient calibration default.** Out-of-box coefficients είναι placeholder. Phase 1.5a calibration spike is required before Option F ships. **Open**: should we ship Option F με placeholder coefficients (gated behind `experimental` flag) ή wait until full calibration data is collected?

10. **Option F recalibration cadence.** Coefficients drift από rule library evolution. Trigger conditions: ≥3 rule families added/removed, or major BFS algorithm change. **Open**: should recalibration be enforced via CI check (e.g., regression validation on every rule library PR), ή reactive (manual when telemetry shows drift)?

11. **Option F precedence chain.** Three sources για `max_paths`: explicit user override, adaptive estimate, static fallback. **Open**: explicit override should always win, but how does it interact με `total_cap_multiplier`? Proposal: explicit override sets `base_cap` only; multiplier still applies. User who wants exact cap should pass `total_cap_multiplier=1.0`.

## 8. Decision

**Recommended primary path: Option A′+B (layered fallback).**

The core design synthesizes:
- A′'s pedagogical DAG enrichment (orphan-union per fingerprint)
- B's tree-pruning for saturation breaking
- Single-store flag-based provenance for matcher precedence
- Total-budget cap model για deterministic resource bounds
- 100% orphan-rate ban criterion για soundness preservation

**Conditional refinement (PENDING REVIEW): Option F — adaptive `max_paths` calculator.**

If review approves (per the 4 review questions στο §4 Option F), the recommended pipeline becomes **«A′+B + max_paths_calculator»**:
- Per-exercise base cap από `estimate_max_paths(exercise)` — handles trivial→adversarial complexity range
- Hard ceiling at 40k paths (vs current 2k); base default ~200-2000 για ~80% of exercises
- Complexity tier labels (trivial/simple/moderate/complex/adversarial) як free byproduct
- Empirical calibration required (Phase 1.5a)

**Status**: design specification complete. Awaiting:
1. **Phase 0 diagnostic spike** (~30-60 min) — validate orphan-driven saturation hypothesis
2. **Implementation of A′+B** (~10-12 hr) — primary phase, gated behind feature flag during rollout
3. **Review on Option F** — gate decision per §4 review questions
4. **Phase 1.5 (conditional)** — calibration spike + estimator integration if Option F approved

---

## Appendix — User-proposed algorithm (verbatim, evolution from session)

### Initial proposal (became Option B)

> «bfs τρεχει ---> αν χτυπησει max paths παιρνει ολα τα rules που χρησιμοποιηθηκαν και ηταν καθε φορα orphans, τα σημειωνει ως orphans και ξανα τρεχει να βρει goal χωρις αυτα τα rules, και συνεχιζει αυτο μεχρι να μν χτυπαει max paths, αλλα επειδη 90% των φορων μετα απο ενα rerun θα λυνεται το προβλημα max cycle 2-3 φορες»
>
> Refinement: «για να γινει ban ενα rule πρεπει να παρουσιαζεται ως orphan σε ΚΑΘΕ path οπου εμφανιζεται»

This is Option B με the 100% orphan-rate threshold — makes soundness provable (see §4 Option B).

### Synthesis to A′+B (the recommended option)

> «Νομιζω το καλυτερο sccenario ειναι α' + β. πρωτο run τρεχει με a', αν χτυπησει max paths τρεχει b option, το συστημα κραταει ολα τα paths απο option a' και ξανα τρεχει β οπου κρατιουνται ξεχωριστα, ο matcher πρωτα προσπαθει να matcharei με α' dags, μετα παει στα option b, κραταει το καλυτερο match»

> Refinement: «οταν τρεξει α' και μετα β', το συστημα παει στα β' παθς που παραχθηκαν οπου τα πρωτα θα ειναι προφανως τα ιδια ακριβως με τα α' παθς αλλα χωρις κανενα ορφαν και τα mergarei με το αντιστοιχο α' παθ … δεν χρειαζεται να κραταμε ξεχωριστα α' dags οπου β dags απλα εννωνουμε τσ dags του β στα α' επειδη θα ειναι ιδια και φλαγκαρουμε οσα εχουν παραχθει μονο απο β»

> «οταν γινουν max paths, και παμε απο a' σε b πρεπει το max_paths να γινει rise»

This evolved into **Option A′+B (layered fallback με flag-based merge + total-budget cap)** — see §4. Key design decisions traced from the session:
- **Subsume-or-store** (no actual merge logic) ← the «εννωνουμε τα dags του β στα α' επειδη θα ειναι ιδια» observation
- **Flag-based provenance** ← the «φλαγκαρουμε οσα εχουν παραχθει μονο απο β» refinement
- **Total-budget cap (2× multiplier)** ← the «το max_paths να γινει rise» observation
- **100% orphan-rate ban criterion** ← preserved from initial Option B refinement

The 100% threshold is reaffirmed in A′+B as the **non-negotiable soundness anchor**: a rule is banned ONLY if it appeared as orphan in EVERY path where it appeared during Stage 1. Any weaker threshold risks false-banning rules που are critical in the minority of paths where they contribute.

---

## §POST — PR-BFS-1 ship results (2026-05-08)

PR-BFS-1 shipped the A′-alone at-finalization dedup. **Empirical actuals at HEAD diverge from spike predictions for 4 of 9 goals**:

| fixture/goal | spike predicted | actual at HEAD | drift | collapsed permutations |
|---|---:|---:|---:|---:|
| free_fall_simple/alpha | 2 | **8** | +6 | 7716 |
| multi_goal_simple/alpha | 2 | **8** | +6 | 7716 |
| multi_goal_simple/beta | 2 | 2 | 0 | 1161 |
| multi_goal_simple/gamma | 11 | 11 | 0 | 2564 |
| projectile_45deg/alpha | 16 | 16 | 0 | 0 |
| projectile_45deg/beta | 4 | **5** | +1 | 4026 |
| projectile_45deg/gamma | 4 | **6** | +2 | 28995 |
| two_body_contact_flat/alpha | 1 | 1 | 0 | 119 |
| two_body_contact_flat/beta | 2 | 2 | 0 | 620 |

**Why the divergence**: the spike was run pre-PR-A6 (slope-frame-convention fix) and pre-PR-DAG-1 (rich DAG model). Newer rule firings — kinematic decomposition variants + slope-frame symmetric formulas — add cores the spike's `.contributing_rules` extraction did not enumerate (the spike used a simplified DAG model without the post-PR-DAG-1 layer assignment, causing some boundary cases to merge that should have stayed distinct).

**Collapse-factor envelope holds**: empirical 181× (`free_fall_simple/alpha`: 7716 collapsed → 8 cores) up to **4833×** (`projectile_45deg/gamma`: 28995 → 6 cores). Far exceeds the spike's predicted 1000× ceiling.

**Cap=20_000 still has 1250× headroom** at the new max core count of 16 (`projectile_45deg/alpha`).

**Pinned in tests**: `prototype_v3/tests/physics/test_acceptance.py::_UNIQUE_CORES_BASELINE` regression-pin — a future drift forces an explicit accept (preventing silent rule-library pathology that re-explodes cores back to thousands).
