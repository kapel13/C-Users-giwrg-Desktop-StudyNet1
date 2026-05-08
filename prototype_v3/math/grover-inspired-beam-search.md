# Grover-Inspired Beam Search για Solving-Strategy Selection

> **Branch**: `math-analysis`
> **Status**: Design exploration — pre-implementation
> **Scope**: Math subject_module extension (Γ' Λυκείου: συστήματα αγνώστων, παράγωγοι, ανισότητες, ολοκληρώματα)
> **Inspiration**: Grover's amplitude amplification, dynamically reweighted beam search
> **Author audience**: future implementer of `subject_modules/math/`

---

## 0. TL;DR

Το physics BFS του `prototype_v3` δουλεύει εξαντλητικά: ψάχνει **όλα** τα paths από initial_state σε goal, dedup-άρει, παρουσιάζει στον teacher. Σε physics ο rule library είναι ~190 → 30-50 (post goal-relevance pruning), και η μέγιστη `unique_cores` σε όλα τα τρέχοντα fixtures είναι 16 — άρα exhaustive είναι tractable.

**Στα μαθηματικά αυτό σπάει.** Ένα 12th-grade σύστημα με 3 αγνώστους + παράγωγο + ανισότητα έχει context-sensitive transformations (substitute, eliminate, factor, expand, change of variables, λάδωσε με μέθοδο πινάκων, παραγώγισε before/after substitution, κλπ.) που παράγουν 10⁵–10⁶ valid solving paths. Exhaustive BFS γίνεται intractable και — πιο κρίσιμα — **παράγει pedagogical noise**: 10⁵ "different" paths που στην ουσία είναι παραλλαγές των 5-8 distinct strategies.

Αυτό το έγγραφο προτείνει **Grover-inspired beam search** ως solver για το math module:
- **Beam width ≪ search space** (typical: k=50 αντί 10⁶)
- **Dynamic amplitude reweighting** ανά layer βάσει progress + diversity
- **Επιστρέφει top-N distinct strategies**, όχι όλα τα paths
- **Pedagogical quality πρωταρχικός στόχος**, όχι throughput

Το όφελος είναι **ποιοτικό** (representative strategy diversity, tractable cost) όχι speed-maximization.

---

## 1. Γιατί ο physics BFS δεν επεκτείνεται direct

### 1.1 Διαφορές δομής

| Πτυχή | Physics (prototype_v3) | Math (επερχόμενο) |
|---|---|---|
| Rule cardinality (post-pruning) | 30-50 | 200-2000 (context-sensitive) |
| State representation | Fixed-key dict (`SolverState.quantities`) | Symbolic expression tree (sympy `Expr`) |
| Rule applicability | Static `needs/produces` per variant | Pattern-matched (does rule unify with sub-expression?) |
| Goal predicate | `state.has(goal_qty)` — primitive membership | `expr.equals(target_form)` — modulo simplification |
| Expected paths to goal | 1-16 unique cores | 10²-10⁶ valid derivations |
| Pedagogical value of distinct paths | High (each is a different teacher narrative) | Medium-Low (most are surface variations) |
| Equivalent transformations | Rare (commutative rule reordering) | Common (algebraic identities collapse many paths) |

### 1.2 Συγκεκριμένο παράδειγμα

**Άσκηση**: Δίνεται $f(x) = x^3 - 3x^2 + 2$. Να βρεθούν τα τοπικά ακρότατα.

**Valid solving paths (μερικά)**:
1. $f'(x)$ → solve $f'(x) = 0$ → $f''(x)$ check στις ρίζες
2. $f'(x)$ → factor → solve → first-derivative test (sign analysis)
3. Substitute $x = u + 1$ (eliminate quadratic) → simplify → $f'$ on $u$ → back-substitute
4. Numerical: evaluate $f$ on grid, identify local extrema → verify analytically
5. Graphical reasoning + verification
6. $f''(x)$ first → identify inflection → constrain extrema search
7. ... 10-50 παραλλαγές με expand-vs-factor, sympy-vs-manual, ordering swaps

Από αυτές, **3-5** είναι pedagogically distinct strategies. Οι υπόλοιπες είναι ή trivially equivalent (commutative reordering) ή sub-optimal noise (expand πριν simplify).

Exhaustive BFS θα παρήγαγε ~500 paths για αυτό το πρόβλημα. Pedagogically χρήσιμα: ~5. **Signal-to-noise = 1%.**

### 1.3 Γιατί το dedup του physics δεν αρκεί

Το physics BFS dedup-άρει με `frozenset(variant_id)` — order-insensitive identity πάνω στους κανόνες που χρησιμοποιήθηκαν. Στο physics δουλεύει γιατί **ο rule set μιας solution είναι μικρός** (typically 5-15 rules) και **distinct rule sets ⟹ pedagogically distinct paths** (rules έχουν fine-grained semantic identity).

Στο math:
- Rules είναι generic transformations (`differentiate`, `factor`, `substitute`, `simplify`, `expand`...)
- Ίδιο rule set, **εφαρμοσμένο σε διαφορετικά sub-expressions**, παράγει διαφορετικά intermediate states
- `frozenset(rule_id)` collapses paths που είναι **σημασιολογικά διαφορετικά** (e.g., `differentiate` εφαρμοσμένο πρώτα στο εσωτερικό vs εξωτερικό composite function)
- Άρα το physics dedup **είτε χάνει σημασιολογία** (αν dedup πολύ aggressive) **είτε δεν dedup-άρει αρκετά** (αν δεν ξέρει context)

**Συμπέρασμα**: το πρόβλημα δεν είναι "πιο γρήγορο BFS" — είναι **διαφορετική σχεδίαση που να εκμεταλλεύεται την αλγεβρική δομή**.

---

## 2. Quantum intuition: Grover's algorithm σε 60''

Ο Grover's algorithm ψάχνει για ένα "marked element" σε unsorted database μεγέθους N. Classical: O(N) average. Grover: O(√N).

Η μηχανική:
1. Ξεκίνα από uniform superposition: όλα τα N στοιχεία έχουν ίσο amplitude $1/\sqrt{N}$.
2. **Oracle**: flip το πρόσημο του amplitude του marked element.
3. **Diffusion**: reflect όλα τα amplitudes γύρω από τον μέσο όρο.
4. Επανάλαβε ~$\sqrt{N}$ φορές. Το amplitude του marked element συγκεντρώνεται σε ~1.
5. Measure → with high probability βγάζει το marked element.

**Το structural insight που μας ενδιαφέρει**:
- Ξεκινάς με broad exploration (uniform amplitudes)
- Σταδιακά **συγκεντρώνεις πιθανότητα** στα promising candidates μέσω επαναλαμβανόμενης reweighting
- Η reweighting δεν είναι static heuristic — είναι **dynamic**, εξαρτάται από τη θέση όλων των άλλων amplitudes

Αυτό είναι το πρότυπο που δανειζόμαστε. **Δεν** χρησιμοποιούμε quantum hardware. Χρησιμοποιούμε classical beam search **με δυναμικά ρυθμιζόμενα weights** που συγκεντρώνουν προσπάθεια στα promising paths ενώ διατηρούν diversity.

---

## 3. Algorithm: Diversity-Aware Amplitude Beam Search (DAABS)

### 3.1 High-level

```
Input:
  initial_expr           — starting equation/expression
  goal_predicate         — "is this a valid final form?"
  rules                  — set of algebraic transformations
  beam_width k           — typically 50
  max_depth D            — typically 15
  N_strategies_returned  — typically 5-8

Output:
  ranked list of distinct solving strategies
```

```
1. beam ← {(initial_expr, [], amplitude=1.0)}  # one starting point
2. completed_strategies ← []
3. for layer in 1..D:
     candidates ← []
     for (expr, history, amp) in beam:
       if goal_predicate(expr):
         completed_strategies.append((expr, history, amp))
         continue
       for rule in applicable(rules, expr):
         new_expr = rule.apply(expr)
         new_history = history + [rule]
         new_amp = recompute_amplitude(new_expr, new_history,
                                       beam, completed_strategies)
         candidates.append((new_expr, new_history, new_amp))
     beam ← top_k(candidates, k=beam_width, by=amplitude)
     if len(completed_strategies) >= N_strategies_returned * 3:
       break  # κρατάμε buffer για diversity ranking
4. return diverse_top_n(completed_strategies, n=N_strategies_returned)
```

### 3.2 Amplitude function

Η καρδιά του αλγορίθμου. Τρεις συνιστώσες:

$$
A(p) = \underbrace{\exp(-\alpha \cdot \text{cost}(p))}_{\text{progress}} \cdot \underbrace{\text{canonicality}(p)}_{\text{pedagogy}} \cdot \underbrace{\text{diversity}(p, \mathcal{B})}_{\text{coverage}}
$$

όπου $p$ είναι το current partial path, $\mathcal{B}$ το current beam.

**Progress component**:
$$
\text{cost}(p) = \text{distance}(\text{expr}(p), \text{goal\_form}) + \beta \cdot |\text{history}(p)|
$$
- `distance(...)` = κάποια μετρική που εκτιμά πόσο "μακριά" είναι η current expression από solved form. Πρακτικά: complexity score (count of operations, depth of expression tree, presence of unresolved derivatives/integrals).
- $\beta$ = penalty για path length (αποφυγή unnecessary detours)

**Canonicality component**:
$$
\text{canonicality}(p) = \prod_{\text{step} \in p} q(\text{step})
$$
- $q(\text{step})$ = pedagogical quality score per transformation
- Πρακτικά: factor-first > expand-first σε quadratic; chain rule before product rule σε composite διαφορίσεις· κανόνες που ένας Έλληνας καθηγητής Γ' Λυκείου θα προτιμούσε να δει πρώτα.
- Έρχεται από **lookup table** που γράφει domain expert (math teacher), όχι από LLM. Auditable.

**Diversity component (το crucial Grover-inspired κομμάτι)**:
$$
\text{diversity}(p, \mathcal{B}) = \exp\left(-\gamma \cdot \max_{p' \in \mathcal{B}, p' \neq p} \text{similarity}(p, p')\right)
$$
- `similarity(p, p')` = 1 αν τα δύο paths έχουν ταυτόσημη early structure, → 0 αν είναι entirely orthogonal strategies
- Operationalization: Jaccard similarity πάνω στα **strategy fingerprints** των πρώτων 3 βημάτων. Strategy fingerprint = abstract category του rule (e.g., "differentiate", "substitute", "factor"), **όχι** ο specific rule.
- Ο όρος αυτός παίζει το ρόλο του **Grover diffusion**: βάζει damping στα beams που είναι σχεδόν-ίδια με ήδη υπάρχοντα, ευνοώντας branching σε διαφορετικές strategies.

### 3.3 Δυναμική: γιατί λέγεται "Grover-inspired"

Σε static beam search, η heuristic είναι σταθερή — κάθε path αξιολογείται χωρίς να ξέρει ότι άλλα paths υπάρχουν στο beam. Αυτό μοιάζει με classical exhaustive search.

Στο DAABS, το **diversity term εξαρτάται από τη σύνθεση του beam**: το amplitude ενός path **damp-άρεται** όταν συγκλίνει σε υπάρχουσα strategy. Αυτό είναι classical analog του Grover's diffusion operator: reweight σχετικά με ολόκληρο το state, όχι ανεξάρτητα.

Συνέπεια: όταν beam_i βρίσκει ότι μια strategy "δουλεύει" καλά, τα άλλα beams **πιέζονται** να εξερευνήσουν διαφορετικά. Αυτό συγκλίνει σε **portfolio of distinct strategies**, όχι σε single optimal path.

Δεν είναι quantum speedup. Είναι **quality structuring** που το quantum framework έκανε prominent.

### 3.4 Top-N selection με diversity ranking

Στο τέλος, `completed_strategies` περιέχει ίσως 30-100 paths που έφτασαν στο goal. Πώς διαλέγουμε τα top 5-8?

```
def diverse_top_n(strategies, n=5):
    sorted_by_amp = sorted(strategies, key=lambda s: s.amplitude, reverse=True)
    selected = [sorted_by_amp[0]]
    for s in sorted_by_amp[1:]:
        if all(similarity(s, s_prev) < tau for s_prev in selected):
            selected.append(s)
        if len(selected) >= n:
            break
    return selected
```

Greedy diversification: κάθε φορά διάλεξε το επόμενο highest-amplitude path που είναι αρκετά **διαφορετικό** από τα ήδη επιλεγμένα. `tau` τυπικά 0.6-0.7.

---

## 4. Integration με `prototype_v3` architecture

### 4.1 Module placement

```
prototype_v3/
└── subject_modules/
    └── math/
        ├── domain/
        │   ├── expression.py        # sympy wrapper με render contracts
        │   ├── transformation.py    # Rule analog για math
        │   └── strategy.py          # Strategy = Path analog
        ├── engine/
        │   ├── beam_search.py       # ← το DAABS εδώ
        │   ├── amplitude.py         # progress + canonicality + diversity
        │   └── transformation_registry.py
        └── ingestion/
            └── ...                  # parallel structure με physics
```

### 4.2 Σχέση με υπάρχουσες αφαιρέσεις

| Physics abstraction | Math analog |
|---|---|
| `SolverState.quantities` | `MathState.expression` (sympy Expr) + `assumptions` set |
| `RuleVariant` | `Transformation` (τύπος + applicability predicate + apply fn) |
| `discover_paths()` | `search_strategies()` (το DAABS) |
| `PathTree` | `StrategyPortfolio` (top-N strategies + amplitude scores) |
| `PathDAG` | `TransformationDAG` (transformation dependency graph per strategy) |

### 4.3 Subject-agnostic invariant

Το `path_discovery` module **παραμένει subject-agnostic** — δεν επεκτείνεται. Αντί αυτού, το `subject_modules/math/engine/beam_search.py` είναι ξεχωριστός solver. Αυτό σέβεται το hexagonal layering και τους import-graph guards (`tests/architecture/test_import_graph.py`).

**Πιθανή μελλοντική refactoring**: εξαγωγή κοινών primitives (search abstractions) σε `path_discovery/engines/` ως third engine δίπλα στο `numerical_bfs/` και το deferred `symbolic/`. Αλλά αυτό **μετά** την v3.x math launch — premature abstraction τώρα είναι κίνδυνος.

### 4.4 Reuse του LLM ingestion pipeline

Η ingestion (statement → ParsedExercise) είναι ορθογώνια στο solver. Το `llm_core` + `prompt_builder` + `mappers` του physics επεκτείνονται με math-specific examples + transformation taxonomy. Το **DAABS τρέχει μετά** την ingestion, σε ήδη-parsed expression tree.

---

## 5. Παράδειγμα execution

**Άσκηση**: $f(x) = x^3 - 3x^2 + 2$. Βρες τοπικά ακρότατα.

**Initial state**: `expr = x^3 - 3*x^2 + 2`, `goal = local_extrema(f)`

**Layer 1** — beam = {initial}, expand:
- `differentiate(f, x)` → `f' = 3x^2 - 6x` (amp=0.85)
- `substitute(x = u+1)` → translated form (amp=0.45)
- `expand(f)` → no-op σε ήδη-expanded (amp=0.05) ← canonical penalty
- `factor(f)` → `(x-1)(x^2-2x-2)` (amp=0.62)
- `differentiate_twice(f, x)` → `f'' = 6x - 6` (amp=0.40) ← progress penalty (bypass intermediate)
- ... 15 candidates total
- top-50 (k=beam_width) → όλοι περνούν

**Layer 2** — beam=15, expand each:
- Στο `f' = 3x^2 - 6x` branch:
  - `solve(f' = 0)` → `x ∈ {0, 2}` (amp=0.92, **high progress**)
  - `factor(f')` → `3x(x-2)` (amp=0.78, smaller progress)
  - `differentiate(f')` → `f'' = 6x - 6` (amp=0.55, useful prep για 2nd-derivative test)
- Στο `(x-1)(x^2-2x-2)` factored branch:
  - `differentiate(...)` → product rule (amp=0.50)
  - **diversity damping**: η differentiate-first strategy εμφανίζεται σε άλλο beam με higher amp → αυτό το branch damp-άρεται περισσότερο
- ... 100 candidates
- top-50 → drop χαμηλού amplitude

**Layer 3-5** — converge towards solutions:
- Strategy A (mainstream): `f' → solve → f'' check at roots → conclude`
- Strategy B (factor-first): `factor f → f' με product rule → solve → 1st-derivative sign test`
- Strategy C (substitution): `u-substitution to depress cubic → f'(u) → ...`
- Strategy D (numerical-then-verify): `evaluate f on coarse grid → identify candidates → analytic verification`

**Layer 6-8** — completion:
- 4 distinct strategies reach goal με high amplitude
- 30+ minor variations damped or pruned
- Top-5 selection με diversity threshold τ=0.6:
  1. Strategy A (canonical, amp=0.91)
  2. Strategy B (factor-route, amp=0.74, sim_to_A=0.55 ✓)
  3. Strategy C (substitution, amp=0.62, sim_to_others < 0.4 ✓)
  4. Strategy D (numerical+verify, amp=0.48, sim_to_others < 0.3 ✓)
  5. Variant of A with explicit sign analysis (amp=0.40, sim_to_A=0.65 ✗ rejected)
  → 4 distinct strategies returned, no 5th sufficiently distinct

**Total cost**: ~250 expression evaluations (vs ~10⁵ exhaustive). **Pedagogical signal-to-noise**: 4/4 = 100%.

---

## 6. Trade-offs και limits

### 6.1 Πού κερδίζει vs classical exhaustive

| Metric | Exhaustive BFS | DAABS |
|---|---|---|
| Expressions evaluated | 10⁴–10⁶ | 10²–10³ |
| Strategies returned | All valid (post-dedup) | Top-N distinct |
| Pedagogical signal-to-noise | 1-5% | 80-100% |
| Wall-clock | 30s-10min | <2s |
| Memory peak | GBs | <100MB |
| Determinism | Full | High αλλά εξαρτάται από beam ordering |
| Coverage guarantee | Όλα τα paths | Top-N άρα **incomplete** |

**Critical caveat**: το DAABS **δεν εγγυάται completeness**. Μπορεί να χάσει μια valid strategy αν αυτή είναι "low-amplitude early" αλλά "valid late". Mitigation:
- Αρκετά μεγάλο `beam_width` (k≥50)
- Diversity term ευνοεί exploration
- Optional `--exhaustive` flag για audit/CI mode που τρέχει full BFS και συγκρίνει

### 6.2 Πού χάνει

- **Πρόβλημα με μοναδική σωστή strategy**: το diversity term προσπαθεί να βρει N>1 strategies. Αν στην πραγματικότητα υπάρχει μόνο μία (e.g., trivial linear equation), η force-diversity ίσως παράγει pseudo-strategies.
  - **Mitigation**: `min_amplitude_threshold` — paths κάτω από threshold απορρίπτονται ανεξάρτητα από diversity
- **Adversarial inputs**: όπως κάθε beam search, vulnerable σε pathological cases όπου η heuristic οδηγεί λάθος. Mitigation: optional exhaustive fallback για high-stakes contexts (exam grading)
- **Tunable parameters**: $\alpha$, $\beta$, $\gamma$, $\tau$, k, D. Five+ knobs που χρειάζονται καλιμπράρισμα. Βλ. §7.4.

### 6.3 Πού **δεν** βοηθάει

- **Symbolic computation per se**: Sympy δουλεύει όπως πάντα. DAABS controls **ποια** computations εκτελούνται, όχι πώς. Δεν είναι sympy replacement.
- **Numerical accuracy**: irrelevant. Symbolic.
- **Correctness verification of student work**: αυτό είναι recognizer/matcher cycle (v3.x), ξεχωριστό από strategy generation.

---

## 7. Open questions

### 7.1 Domain expert involvement (κρίσιμο)

Το `canonicality(step)` lookup table **πρέπει** να γραφεί από Έλληνα math teacher. Generic LLM-generated canonicality scores είναι noise. Η pedagogical authenticity είναι το διαφοροποιητικό feature — μην το εξωτερικεύσεις σε black box.

**Initial scope**: ~50 transformation types × ~5 context categories = 250 entries. SME effort: ~8-16 ώρες με dedicated session.

### 7.2 Calibration των parameters

$\alpha, \beta, \gamma, \tau, k$ χρειάζονται grid search σε διαμορφωμένο test set. Πρόταση:
- Συλλογή 20-30 representative ασκήσεων (varied difficulty + topic) + expert-annotated "right" strategies
- Grid search μεγιστοποιώντας **strategy recall** (ποσοστό expert strategies που βρίσκει το DAABS) με constraint **noise rate ≤ 20%** (παράγωγα strategies που δεν είναι expert-approved)
- Ανατύπωση κάθε 6 μήνες καθώς το rule library επεκτείνεται

### 7.3 Σύγκριση με alternative approaches

Γιατί DAABS και όχι:
- **Pure beam search** (χωρίς diversity term)? → Παράγει amplifications της ίδιας strategy. Diversity είναι το pedagogical α-priori.
- **MCTS με UCB**? → Νόμιμο alternative. UCB exploration term παίζει παρόμοιο ρόλο με diversity. **Σύγκριση αξίζει** σε pilot. Πιθανώς MCTS είναι καλύτερο σε deep paths (>15 layers), DAABS σε shallow με high branching.
- **LLM-as-strategist** (απλά ζήτα από Claude τις strategies)? → Black box, non-auditable, non-deterministic. **Όχι αποδεκτό για production teacher tool**. Μπορεί όμως να χρησιμεύσει σαν oracle για evaluation.
- **Reinforcement learning agent** trained σε math problems? → Δεκάδες χιλιάδες παραδείγματα needed. Δεν υπάρχουν στα ελληνικά. Παράκαμψη.

### 7.4 Determinism για CI

DAABS με `top_k(candidates, k, by=amplitude)` δεν είναι ντετερμινιστικό όταν tie-amplitudes. Για test reproducibility:
- Tie-breaker: lexicographic ordering των history strings (deterministic)
- Random seed για οποιοδήποτε stochastic component (καλύτερα, **κανένα** stochastic component στο production solver)

### 7.5 Ενσωμάτωση στο matcher cycle (v3.x)

Όταν φτάσει η ώρα του recognizer/matcher (v3.x), ο matcher καταναλώνει `StrategyPortfolio`. Ο student submission γίνεται unified ενάντια στις top-N strategies — **ο μαθητής βαθμολογείται καλύτερα αν ταιριάζει σε high-amplitude canonical strategy**, χαμηλότερα σε low-amplitude variant. Αυτό δίνει pedagogical feedback granularity που το physics dedup δεν παρέχει.

---

## 8. Implementation roadmap (αν προχωρήσει)

| Phase | Σκοπός | Effort | Prereqs |
|---|---|---|---|
| **M-0** | Sympy wrapper (`MathState`, `Transformation`) με ≥10 transformation types | 1 εβδομάδα | sympy ως dependency |
| **M-1** | Skeleton beam_search.py με static heuristic (no diversity) — baseline | 3 μέρες | M-0 |
| **M-2** | Diversity term + amplitude function v1 + 5 calibration fixtures | 1 εβδομάδα | M-1 + SME session #1 (canonicality table) |
| **M-3** | Calibration grid search σε 20-fixture test set + Streamlit visualization | 1 εβδομάδα | M-2 + SME-annotated fixtures |
| **M-4** | Integration με existing ingestion pipeline (math prompts + parsers) | 2 εβδομάδες | M-3 + LLM physics infrastructure stable |
| **M-5** | Acceptance suite — 12-15 fixtures parallel σε physics structure | 1 εβδομάδα | M-4 |
| **M-6** | Performance audit, exhaustive-mode comparison, soak testing | 1 εβδομάδα | M-5 |

**Συνολικά**: ~6-7 εβδομάδες FTE work. Όχι trivial. **Μην το ξεκινήσεις πριν το physics M4 (live ingestion) σταθεροποιηθεί** — αλλιώς γενικεύεις abstractions πάνω σε ασταθές foundation.

---

## 9. Πότε **δεν** πρέπει να γίνει αυτό

- Αν το math module περιοριστεί σε arithmetic / linear algebra Α' Λυκείου → exhaustive κλασικό solver επαρκεί, DAABS overkill
- Αν δεν υπάρχει SME availability για canonicality table → η pedagogical aspect αποτυγχάνει, και το DAABS γίνεται απλά "fancy beam search" χωρίς διαφοροποιητικό
- Αν το product roadmap δίνει προτεραιότητα σε student-side cycle (recognizer/matcher) → focus εκεί, math solver μπορεί να παραμείνει minimal sympy wrapper προσωρινά

---

## 10. Connections και references

- **Quantum walks foundational**: Aharonov, Ambainis, Kempe, Vazirani (2001), "Quantum walks on graphs"
- **Classical analog framework**: Tang (2018), "A quantum-inspired classical algorithm for recommendation systems" — το paper που έδειξε ότι πολλά claimed quantum speedups dequantize-άρονται
- **Diverse beam search σε NLP**: Vijayakumar et al. (2016), "Diverse Beam Search: Decoding Diverse Solutions from Neural Sequence Models" — direct precedent για diversity term
- **MCTS-with-amplitudes**: AlphaGo's MCTS με neural priors είναι θεματικά παραπλήσιο· value network παίζει ρόλο amplitude function
- **Physics rule precedent**: τα `SCOPE_GATE_TAGS` και `goal_relevance_pruning` του `prototype_v3` είναι domain-specific analogs του amplitude shaping

---

## 11. Verdict

DAABS είναι **νόμιμο quantum-inspired classical algorithm** για το math extension. Δεν είναι gimmick — η Grover δομή (dynamic reweighting βάσει state of all candidates) ταιριάζει στη φύση του προβλήματος (επιλογή pedagogically distinct strategies από exponentially-large candidate pool).

**Αλλά**:
- Δεν είναι speed optimization — είναι **quality structuring**
- Απαιτεί SME canonicality work που δεν αυτοματοποιείται
- Είναι complementary, όχι replacement, στο sympy ecosystem
- Σωστή ενσωμάτωση χρειάζεται 6-7 εβδομάδες FTE και σταθεροποιημένο physics foundation

**Recommendation**: parking-lot το ως candidate για v3.x ή v4.0 math launch. Πριν προχωρήσει, χρειάζεται:
1. Confirmed scope του math module (πόσο deep → quantum-inspired ROI)
2. SME availability commitment
3. Stable v3.0 physics base (post-M4)

Αν το product θα ζητάει "βλέπω 5 διαφορετικούς τρόπους να λύσω αυτή την άσκηση, καθένας με διαφορετική στρατηγική, σε ελληνικό μαθητικό register" — DAABS είναι ο σωστός μηχανισμός. Αν θα ζητάει απλώς "δώσε μου την απάντηση", classical sympy solver είναι αρκετός και πιο φθηνός.
