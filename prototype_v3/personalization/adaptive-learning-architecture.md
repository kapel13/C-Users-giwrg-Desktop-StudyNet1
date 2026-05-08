# Adaptive Learning Architecture — Personalized Recommendation Layer

> **Branch**: `math-analysis`
> **Status**: Design exploration — pre-implementation
> **Scope**: Personalization layer για StudyNet1 — student modeling, error analytics, exercise recommendation
> **Position στο stack**: ξεχωριστό top-level module, ορθογώνιο σε solver (`path_discovery`) και subject modules (`subject_modules/physics`, `subject_modules/math`)
> **Audience**: future implementer + product/privacy stakeholders

---

## 0. TL;DR

Το `prototype_v3` σήμερα είναι **stateless solver**: παίρνει statement → παράγει teacher paths → τελειώνει. Δεν θυμάται students, δεν προσαρμόζεται, δεν προτείνει.

Το προϊον που σχεδιάζεις θέλει ένα **adaptive learning layer**: για κάθε student, διατηρεί mastery state ανά skill, αναλύει error patterns, και προτείνει εξατομικευμένα **σετ ασκήσεων** που στοχεύουν gaps + reinforcement.

Αυτό το έγγραφο σχεδιάζει το `personalization/` module:
- 5 sub-systems (skill taxonomy, student model, error classifier, recommender, set composer)
- Bayesian Knowledge Tracing ως αρχικό student model (interpretable, low-data)
- Zone-of-proximal-development + spaced repetition + multi-armed bandit blend για policy
- Submodular set composition με Tang-style importance sampling για diversity
- Persistence + GDPR-compliant data lifecycle
- 4-phase rollout (M-P0 → M-P3) από minimal-viable σε production-grade
- Critical preconditions: matcher cycle (v3.x) **πρέπει** να παράγει structured error labels πριν ξεκινήσει η personalization

**Δεν είναι quick win.** Είναι 4-6 μήνες FTE work + product decisions για data collection + privacy. Αλλά είναι **αυτό** που μετατρέπει το StudyNet1 από "Greek physics solver" σε "personalized tutor" — διαφορετικό προϊόν, διαφορετικός market.

---

## 1. Διάκριση: recommendation vs adaptive learning

Αυτή η διάκριση καθορίζει όλο το σχεδιασμό.

| Πτυχή | Generic Recommendation (Netflix/Spotify) | Adaptive Learning (Khan/ALEKS/Duolingo) |
|---|---|---|
| Στόχος | Engagement / time-on-platform | **Mastery acquisition** |
| Optimal output | Items user will *enjoy* | Items user **needs to learn next** |
| Success metric | CTR, watch time, retention | Pre/post test gain, mastery rate |
| Data model | User-item matrix | Student × skill mastery + interaction history |
| Cold start | Popular items | **Diagnostic test** ή SME priors |
| Hot zone | High predicted preference | **Zone of Proximal Development**: $P(\text{solve}) \in [0.5, 0.85]$ |
| Diversity goal | Exploration / serendipity | Skill coverage + spaced review |
| Failure mode | Boredom | **Frustration** (too hard) ή **boredom** (too easy) |

**Critical insight**: αν εφαρμόσεις generic recommender (collaborative filtering, content-based, neural two-tower) στο εκπαιδευτικό context, τα αποτελέσματα είναι **κακά**. Ο student δεν θέλει "παρόμοιες ασκήσεις" — θέλει "ασκήσεις που θα κλείσουν gap X".

Άρα: ο sub-systemmust σχεδιαστούν με **mastery-centric** semantics, όχι preference-centric.

---

## 2. Five sub-systems — ευθύνες και contracts

### 2.1 Skill Taxonomy

**Scope**: Ορίζει το vocabulary των skills/concepts που η platform θα παρακολουθεί.

**Structure**: hierarchical DAG. Παράδειγμα για math:

```
calculus
├── differentiation
│   ├── basic_rules (power, sum, constant)
│   ├── chain_rule
│   ├── product_rule
│   ├── quotient_rule
│   ├── implicit_differentiation
│   └── higher_order_derivatives
├── integration
│   ├── ...
└── applications
    ├── extrema (depends_on: differentiation.basic_rules + chain_rule)
    ├── optimization (depends_on: extrema)
    └── related_rates (depends_on: implicit_differentiation)

algebra
├── systems_of_equations
│   ├── substitution_method
│   ├── elimination_method
│   └── matrix_method
├── inequalities
│   ├── linear
│   ├── quadratic
│   └── absolute_value
└── ...
```

**Cardinality**: ~150-300 atomic skills για όλο το Γ' Λυκείου math. Λιγότερα για physics (ήδη ~30 RuleVariant families).

**Key invariants**:
- Atomic skills είναι **non-overlapping** (mutually exclusive set membership)
- Composite skills express-άρονται ως **dependency edges** στο DAG, όχι ως duplicate atomic
- Κάθε exercise tag-άρεται με **set of atomic skills tested** (typically 1-5)

**Source**: SME-authored. **Όχι auto-extracted από LLM**. Pedagogical authenticity είναι το διαφοροποιητικό.

**Connection σε existing**: το `RuleVariant.family` και `RuleVariant.tags` του physics είναι πρωτόλεια form. Το taxonomy επεκτείνει + formalizes.

### 2.2 Student Model (Knowledge Tracer)

**Scope**: Διατηρεί per-student per-skill mastery probability $p_{s,u} \in [0,1]$.

**Algorithm choice — phased**:

**Phase 1 (M-P0): Bayesian Knowledge Tracing (BKT)**

Hidden Markov Model per skill:
- Hidden state: $K_t \in \{0, 1\}$ (skill mastered or not at time $t$)
- Observation: $X_t \in \{0, 1\}$ (correct/incorrect attempt)
- 4 parameters per skill:
  - $P(L_0)$ = prior probability of mastery before any practice
  - $P(T)$ = transition probability from un-mastered to mastered per attempt
  - $P(G)$ = "guess" — correct answer despite not mastering (typically ~0.2 για multiple choice, ~0.05 για open-ended)
  - $P(S)$ = "slip" — wrong answer despite mastering (typically ~0.05-0.15)

Update rule (after attempt):
$$
P(K_t = 1 | X_{1:t}) = \frac{P(X_t | K_t=1) \cdot P(K_t=1 | X_{1:t-1})}{P(X_t | X_{1:t-1})}
$$

όπου $P(X_t | K_t)$ = θόρυβος mastery → observation, $P(K_t=1 | X_{1:t-1})$ = mastery prior μετά previous evidence (with $P(T)$ injection για new attempt).

**Γιατί BKT πρώτα**:
- **Interpretable**: κάθε parameter έχει pedagogical meaning. Εξηγείς σε γονιό/εκπαιδευτικό
- **Low data**: λειτουργεί με 5-10 attempts/skill
- **Robust σε cold start**: $P(L_0)$ από SME αρκεί
- **Industry standard**: Carnegie Learning, ALEKS, KAIT έχουν BKT στο core
- **Auditable**: regulatory/academic acceptance

**Phase 2 (M-P3, αν φτάσεις την κλίμακα): Deep Knowledge Tracing (DKT)**

LSTM/Transformer που λαμβάνει $(\text{exercise}_i, \text{performance}_i)_{i=1..t}$ και προβλέπει $P(\text{correct on next exercise})$ direct.

**Phase 2 conditions**:
- ≥500 active students
- ≥50 attempts/student
- Accept lower interpretability
- Have ML engineer για maintenance

**Πραγματικότητα για Greek high school market**: είναι πιθανό **να μην φτάσεις ποτέ τις προϋποθέσεις του Phase 2**. Αυτό είναι μια χαρά. BKT είναι production-grade — όχι "stepping stone".

### 2.3 Error Classifier

**Scope**: Κάθε student attempt σε exercise παράγει **structured error labels**, όχι απλά right/wrong.

**Taxonomy of errors** (derived από pedagogical literature + Greek-specific patterns):

| Category | Description | Detection σήμα |
|---|---|---|
| `procedural_slip` | Μηχανικό λάθος σε σωστή strategy (sign error, arithmetic, copy mistake) | Matcher: σωστή strategy, σφάλμα σε αριθμητικό βήμα |
| `strategy_misalignment` | Διάλεξε non-canonical (αλλά valid) strategy | Matcher: ταιριάζει με low-amplitude alternative |
| `conceptual_gap` | Δεν ταιριάζει σε καμία valid strategy | Matcher: no alignment found |
| `prerequisite_missing` | Strategy απαιτεί skill X που student δεν έχει | Cross-reference: skills tested vs student mastery |
| `misconception_systematic` | Specific recurring error pattern (π.χ. $\frac{d}{dx}(uv) = u'v'$) | Pattern matching σε wrong steps |
| `notational` | Σωστή ουσία, λάθος σύμβολα/σύνταξη | Matcher: structural match αλλά rendering diff |
| `incomplete` | Δεν ολοκλήρωσε | Submission: missing final answer |

**Source of signals**: το **matcher cycle (v3.x)** του prototype_v3. Όταν student submission συγκριθεί ενάντια σε `StrategyPortfolio` (DAABS output ή physics PathTree):
- Μέτρα alignment quality
- Identify divergence points
- Categorize divergence κατά taxonomy

**Critical dependency**: το personalization layer **δεν μπορεί να δουλέψει** χωρίς στατικά error labels. Αυτό σημαίνει ότι ο matcher (v3.x) πρέπει να σχεδιαστεί από την αρχή με **structured output**, όχι απλό match score.

**Error taxonomy update mechanism**: όταν ένας error pattern εμφανίζεται repeatedly across students, αυτό είναι signal για **misconception level**. Spaced learning theory λέει ότι misconceptions χρειάζονται explicit instruction, όχι απλώς πρόσθετη πρακτική.

### 2.4 Recommender (Decision Policy)

**Scope**: Δοθέντος student state $\vec{p}$ + history + θεσμικός context (κεφάλαιο που διδάσκεται τώρα), διαλέγει επόμενο exercise(s).

**Multi-objective blend**:

```
score(exercise e | student u, context c) =
    w_zpd  · zpd_score(e, u)
  + w_sr   · spaced_review_score(e, u)
  + w_explore · exploration_bonus(e, u)
  - w_overlap · context_overlap_penalty(e, c)
```

**ZPD score** (Zone of Proximal Development):
$$
\text{zpd\_score}(e, u) = \exp\left(-\frac{(P(u \text{ solves } e) - 0.7)^2}{2\sigma^2}\right)
$$
Gaussian centered στο 0.7 (sweet spot per pedagogical literature). $P(u \text{ solves } e)$ προβλέπεται από product του student model:
$$
P(u \text{ solves } e) = \prod_{s \in \text{skills}(e)} p_{s,u}
$$
(naive independence assumption — ωραίο first cut)

**Spaced review score**:
$$
\text{sr\_score}(e, u) = \sum_{s \in \text{skills}(e)} \mathbb{1}[\text{retention}(s, u) < \theta]
$$
όπου `retention(s, u)` = εκτιμώμενη τρέχουσα retention του skill $s$ από student $u$ βάσει forgetting curve (FSRS algorithm). Ο όρος ευνοεί skills που **κινδυνεύουν να ξεχαστούν**.

**Exploration bonus**:
$$
\text{exploration}(e, u) = \beta \sqrt{\frac{\log(t)}{n_{e,u} + 1}}
$$
UCB1-style, όπου $n_{e,u}$ = πόσες φορές προτάθηκε αυτό το exercise/strategy combination στον student. Καινοτομεί όταν data αρχίζει να συγκλίνει.

**Context overlap penalty**:
Αν ο εκπαιδευτικός διδάσκει "παράγωγος σύνθετης συνάρτησης" αυτή την εβδομάδα και ο student προωθείται σε integration exercise, penalize. Sync με curriculum.

**Default weights** (calibration TBD):
- $w_{zpd} = 0.5$, $w_{sr} = 0.25$, $w_{explore} = 0.15$, $w_{overlap} = 0.1$

**Calibration**: A/B testing με two-arm Thompson sampling πάνω σε learning gain (pre/post quiz score difference).

### 2.5 Set Composer

**Scope**: Επιλέγει **set of N exercises** (όχι μεμονωμένη), με constraint optimization.

**Constraints**:
1. **Skill coverage**: το set να αγγίζει ≥3 distinct atomic skills
2. **Difficulty progression**: 30% easy / 50% medium / 20% stretch
3. **Time budget**: Σ(estimated_time(e)) ≤ T (user-configurable, default 45 min)
4. **No repetition**: cannot include exercise solved correctly within last 7 days (unless spaced review trigger)

**Objective**: max Σ score(e) subject to constraints.

**Naive approach** — greedy max-score with constraint satisfaction. Δουλεύει 80% των περιπτώσεων.

**Better approach (M-P2+)** — submodular optimization με diversity bonus:

$$
F(S) = \sum_{e \in S} \text{score}(e) + \lambda \cdot \text{diversity}(S)
$$

όπου:
$$
\text{diversity}(S) = \left|\bigcup_{e \in S} \text{skills}(e)\right| - \alpha \sum_{(e_1, e_2) \in S^2} \text{skill\_overlap}(e_1, e_2)
$$

Submodular functions είναι NP-hard να optimize-αρθούν exactly, αλλά **greedy provides $(1 - 1/e) \approx 0.63$ approximation guarantee**. Standard technique.

**Tang-style importance sampling angle**: αντί να scan-άρεις όλο το exercise pool $P$ (που μπορεί να γίνει 10⁴+ exercises), sample-άρεις $K \ll |P|$ candidates **proportional σε προ-υπολογισμένο score weight**, μετά τρέχεις greedy submodular σε αυτά. Πολυλογαριθμικό σε $|P|$, διατηρεί approximation quality.

**Αυτό είναι το σημείο** όπου quantum-inspired classical algorithms (Tang 2018) γίνονται **legitimately relevant**: γρήγορη εξαγωγή subset από huge corpus με προστασία κάλυψης. Production edtech σε scale Khan Academy ή Duolingo χρησιμοποιεί παρόμοιες techniques.

---

## 3. Architecture στο `prototype_v3`

### 3.1 Module structure

```
prototype_v3/
├── personalization/                            ← νέο top-level module
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── student_profile.py                  # mastery vector + history snapshot
│   │   ├── skill.py                            # atomic skill ταυτότητα + DAG node
│   │   ├── skill_taxonomy.py                   # full taxonomy DAG
│   │   ├── error_label.py                      # structured error from matcher
│   │   ├── exercise_metadata.py                # skills_tested + difficulty_estimate
│   │   ├── interaction.py                      # immutable record (student × exercise × outcome)
│   │   └── recommendation.py                   # set + scores + rationale
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── knowledge_tracer.py                 # BKT update rule
│   │   ├── error_classifier.py                 # matcher output → ErrorLabel
│   │   ├── recommender.py                      # multi-objective scoring
│   │   ├── set_composer.py                     # submodular optimization
│   │   ├── retention_model.py                  # FSRS forgetting curve
│   │   └── exploration_policy.py               # UCB1 / Thompson sampling
│   ├── application/
│   │   ├── __init__.py
│   │   └── use_cases/
│   │       ├── __init__.py
│   │       ├── update_student_model.py         # consume Interaction → update profile
│   │       ├── recommend_next_set.py           # main entry point για UI
│   │       ├── compute_progress_report.py      # για teacher/parent view
│   │       └── ingest_diagnostic_test.py       # cold-start initialization
│   └── persistence/                            # ← το πραγματικά νέο
│       ├── __init__.py
│       ├── student_repo.py                     # interface + impl
│       ├── interaction_log.py                  # append-only event log
│       ├── exercise_metadata_repo.py
│       └── adapters/
│           ├── sqlite_adapter.py               # dev / single-school deployment
│           └── postgres_adapter.py             # production (deferred)
├── tests/
│   └── personalization/
│       ├── domain/
│       ├── engine/
│       │   ├── test_bkt.py                     # synthetic + recovery tests
│       │   ├── test_error_classifier.py
│       │   ├── test_recommender.py
│       │   └── test_set_composer.py
│       ├── application/
│       └── persistence/
└── docs/
    └── personalization/
        ├── skill-taxonomy-conventions.md       # για SME authoring
        ├── privacy-and-data-policy.md          # GDPR, retention
        └── calibration-protocol.md             # για A/B test setup
```

### 3.2 Layering invariants (CI-enforced)

Νέα import-graph guards (extension του υπάρχοντος `tests/architecture/test_import_graph.py`):

**Guard 6**: `personalization/domain/` και `personalization/engine/` δεν εισάγουν `path_discovery`, `subject_modules.*`, `llm_core`. Personalization είναι ορθογώνιο σε solver.

**Guard 7**: `personalization/persistence/` είναι το **μόνο** module που εισάγει database libraries (sqlalchemy, sqlite3). Domain/engine είναι persistence-agnostic.

**Guard 8**: `personalization/domain/` δεν εισάγει `personalization/engine/` (domain doesn't know about its own algorithms).

### 3.3 Connection points με existing modules

```
ParsedExercise (subject_modules) ──┐
                                   ├──→ exercise_metadata_repo.py (skill tags + difficulty)
SME tags (manual) ─────────────────┘

Student submission ──→ matcher (v3.x) ──→ AlignmentResult ──→ error_classifier.py
                                                                        │
                                                                        ▼
Student state (BKT) ←──────────────── update_student_model.py ←─── Interaction
        │
        ▼
recommend_next_set.py ──→ Recommendation (set + rationale) ──→ Streamlit UI
```

**Critical contract**: ο matcher (v3.x) πρέπει να εξάγει `AlignmentResult` με:
- `matched_strategy_id: str | None`
- `divergence_points: list[StepDivergence]`
- `error_categories: list[ErrorCategory]`
- `confidence: float`

**Αυτή η contract πρέπει να σχεδιαστεί όταν φτιαχτεί ο matcher**, όχι post-hoc. Personalization is **not** retrofittable — ο matcher είναι downstream prerequisite.

---

## 4. Persistence + Privacy

### 4.1 Data model (high level)

```sql
-- Students (anonymized)
CREATE TABLE students (
    student_id UUID PRIMARY KEY,
    cohort TEXT,                          -- Γ Λυκείου, school code
    enrollment_date DATE,
    consent_status TEXT,                  -- explicit GDPR consent record
    consent_recorded_at TIMESTAMP
);

-- Per-skill mastery (BKT state)
CREATE TABLE student_mastery (
    student_id UUID,
    skill_id TEXT,
    mastery_probability REAL,             -- p(K_t = 1 | history)
    last_updated TIMESTAMP,
    attempts_count INTEGER,
    PRIMARY KEY (student_id, skill_id)
);

-- Append-only interaction log
CREATE TABLE interactions (
    interaction_id UUID PRIMARY KEY,
    student_id UUID,
    exercise_id TEXT,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    outcome TEXT,                         -- correct/incorrect/abandoned
    error_labels TEXT,                    -- JSON: [{category, severity}, ...]
    matched_strategy_id TEXT,
    response_time_ms INTEGER
);

-- Exercise metadata (managed by SMEs)
CREATE TABLE exercises (
    exercise_id TEXT PRIMARY KEY,
    statement_text TEXT,
    skills_tested TEXT,                   -- JSON array of skill_ids
    difficulty_irt REAL,                  -- IRT b parameter
    discrimination_irt REAL,              -- IRT a parameter
    estimated_time_seconds INTEGER,
    created_by TEXT,
    created_at TIMESTAMP
);
```

### 4.2 GDPR compliance (Greece + EU)

**Data subject rights**:
- **Right to access**: student/parent can request full data export (JSON)
- **Right to rectification**: correct inaccurate data
- **Right to erasure**: delete all personal data within 30 days (cascade delete + interaction log anonymization)
- **Right to restriction**: pause processing without deletion
- **Right to portability**: machine-readable export

**Consent management**:
- Explicit consent at enrollment (parental consent για <16)
- Granular consent: minimum required (functioning) vs analytics vs research
- Withdrawal: any time, takes effect within 24h
- Audit log: every consent change recorded immutably

**Data minimization**:
- Δεν αποθηκεύουμε ονοματεπώνυμα στο production DB
- Email/contact info ζει σε **ξεχωριστό auth service**, joined με student_id μόνο όταν χρειάζεται
- Interaction log anonymizable: όταν student διαγραφεί, οι interactions του γίνονται aggregate-only (για platform analytics)

**Retention policy** (default):
- Active student data: indefinite (όσο enrolled)
- Post-graduation: 2 χρόνια (για longitudinal analysis), μετά anonymization
- Logs: 90 μέρες
- Backups: 30 μέρες, encrypted

**Implementation requirements**:
- Encryption at rest (DB-level)
- Encryption in transit (TLS 1.3)
- Role-based access control (RBAC): teacher sees only own students, admin sees all, researcher sees anonymized
- Audit log για admin actions
- DPO contact στο product UI

**Compliance documentation**:
- DPIA (Data Protection Impact Assessment) πριν production launch
- Privacy policy σε Greek + English
- Article 28 GDPR data processor agreement αν third-party hosting

### 4.3 Storage choice (phased)

| Phase | Storage | Rationale |
|---|---|---|
| M-P0 | SQLite (file-based, single-server) | Dev simplicity, single school pilot |
| M-P1 | SQLite + WAL mode | Concurrent reads, single-writer OK |
| M-P2 | PostgreSQL (managed, EU region) | Multi-school, better reliability |
| M-P3 | PostgreSQL + read replicas + Redis caching | Production scale |

**Avoid**: NoSQL (MongoDB, DynamoDB) — relational queries are core use case. Premature exotic storage = pain.

---

## 5. Cold Start Strategies

Cold start είναι **το** πραγματικό πρόβλημα στα πρώτα 6 μήνες. Τέσσερις mitigations:

### 5.1 Diagnostic test (preferred)

Νέος student κάνει **15-20 exercises calibration test** που καλύπτει core skills. Από αυτό:
- BKT $P(L_0)$ initial estimate per skill
- IRT-based ability estimate $\theta$
- Έχεις enough data για first 2 εβδομάδες

**Trade-off**: 30-45 λεπτά upfront commitment. Πολλοί students εγκαταλείπουν. Σχεδίασε προσεκτικά UX (gamification, "ας μάθω από εσένα").

### 5.2 SME priors

SME (math teacher) δίνει default priors per skill:
- "Παράγωγοι βασικών κανόνων": $P(L_0) = 0.6$ (typical Γ Λυκείου student στην αρχή του χρόνου)
- "Ολοκληρώματα με αντικατάσταση": $P(L_0) = 0.2$ (advanced)

Από κει BKT updates κανονικά με κάθε attempt.

### 5.3 Cohort-based bootstrapping

Όταν φτάσεις >50 students, χρησιμοποίησε **cohort-average mastery** ως prior για νέους εντός ίδιου cohort (school + grade). Faster convergence.

### 5.4 LLM-based first-pass (experimental)

Νέος student δίνει **5-minute interview** ("τι κεφάλαια έχεις διδαχτεί", "πού δυσκολεύεσαι"). LLM παράγει initial mastery vector. **Treat as low-confidence**, override fast με attempt data.

**Caveat**: είναι unrobust signal. Use only για UX purposes (να μη δείχνει irrelevant exercises την πρώτη μέρα), όχι για production decisions.

---

## 6. Phased Rollout

### M-P0 — Minimum Viable Personalization (Phase 0)

**Σκοπός**: prove out the loop with simplest possible model.

**Scope**:
- BKT only (single skill at a time)
- Hand-curated exercise pool (~50 exercises)
- Manual SME tagging of skills + difficulty
- Greedy recommendation: top-3 exercises by ZPD score
- SQLite storage
- Streamlit UI με "next exercise" button
- No spaced repetition, no diversity, no exploration

**Effort**: 3-4 εβδομάδες FTE (assumes matcher v3.x ready)

**Success criteria**: ένας student με 10 attempts βλέπει visible BKT mastery convergence σε >2 skills· recommendations είναι "λογικά" κατά SME inspection (qualitative check).

**Failure modes να παρακολουθήσεις**:
- BKT priors λάθος → recommendations stuck σε easy/hard extremes
- Exercise pool too small → repetition fatigue σε 3-4 sessions
- SME tagging inconsistencies → noisy mastery signals

### M-P1 — Forgetting Curve + Set Composition (Phase 1)

**Σκοπός**: τα recommendations να γίνουν "sets" όχι μεμονωμένες προτάσεις, με spaced review.

**New scope**:
- FSRS retention model integration
- Set composer με greedy submodular (κάλυψη + difficulty progression)
- Spaced review trigger: skills με `retention < 0.6` priorityzed
- Time budget constraint
- Progress report generation για students/parents

**Effort**: +3-4 εβδομάδες (μετά M-P0)

**Success criteria**: students εκτελούν 4+ exercises ανά session με <10% abandon rate· post-session quiz dawnsι >0.7 success rate σε included skills.

### M-P2 — Exploration + Multi-Strategy Awareness (Phase 2)

**Σκοπός**: το σύστημα **μαθαίνει ποια διδακτική προσέγγιση δουλεύει** για κάθε student, όχι μόνο ποια skills να εξασκήσει.

**New scope**:
- Thompson sampling πάνω σε strategy types (which DAABS-output strategy να δείξεις)
- Per-student "preferred strategy profile"
- Tang-style importance sampling για candidate exercise pre-filtering (όταν exercise pool >1000)
- A/B testing infrastructure για recommendation policy variants
- Misconception detection: cross-student error pattern analysis

**Effort**: +4-6 εβδομάδες

**Success criteria**: Thompson sampling identifies pedagogically distinct subgroups of students· measured learning gain per subgroup διαφέρει >15% σε strategy variation.

**Critical milestone**: το personalization layer τώρα **παράγει actionable insight για εκπαιδευτικούς**, όχι μόνο για students. Teacher dashboard.

### M-P3 — Deep Knowledge Tracing (αν υπάρχει scale)

**Conditions για να ξεκινήσει**:
- ≥500 active students
- ≥50 mean attempts/student
- ≥6 μήνες continuous data collection
- ML engineer hired ή available

**Scope**:
- DKT (Transformer-based) σε parallel με BKT (shadow model πρώτα)
- Comparison framework: predict-next-correct accuracy
- Migrate primary recommendation από BKT σε DKT αν +5% accuracy gain
- Maintain BKT as interpretable backup

**Effort**: 2-3 μήνες FTE + ongoing maintenance

**Failure mode να αποφύγεις**: μην ξεκινήσεις DKT πριν τα data prerequisites. Είναι η συχνότερη παγίδα στο edtech.

---

## 7. Connections με DAABS και existing modules

### 7.1 Personalization × DAABS

DAABS παράγει `StrategyPortfolio` per exercise (top-N distinct teacher strategies).

Personalization επιλέγει **ποια** strategy παρουσιάζει σε κάθε student:

```
def personalize_strategy_presentation(
    portfolio: StrategyPortfolio,
    student: StudentProfile,
    exercise_skills: set[Skill],
) -> PresentationOrder:
    """
    Order strategies by personalized preference:
    - Mastered student: canonical strategy first, advanced variants second
    - Struggling student: simplest strategy first, optional alternatives
    - Specific misconception detected: strategy that avoids the trap
    """
    student_skill_state = {s: student.mastery[s] for s in exercise_skills}
    misconceptions = student.recent_misconceptions

    ranked = sorted(
        portfolio.strategies,
        key=lambda s: (
            -strategy_appropriateness(s, student_skill_state),
            +misconception_avoidance_score(s, misconceptions),
            -s.canonicality_score,
        )
    )
    return PresentationOrder(strategies=ranked, primary=ranked[0])
```

Καθαρή ανάθεση: DAABS = library generation, personalization = library selection.

### 7.2 Personalization × matcher

Ο matcher (v3.x) πρέπει να εξάγει structured `AlignmentResult` (βλ. §3.3). Το personalization layer καταναλώνει αυτό για:
- Update BKT (per-skill correctness inference)
- Classify error (taxonomy mapping)
- Detect misconceptions (cross-attempt pattern matching)

**Critical**: matcher contract σχεδιάζεται **πριν** ξεκινήσει υλοποίηση. Co-design.

### 7.3 Personalization × subject_modules

Subject modules (`subject_modules/physics`, `subject_modules/math`) παρέχουν:
- **Skill taxonomy entries** (which atomic skills exist per domain)
- **Exercise metadata producers** (από parsed statement → skill tags + difficulty estimate)

Personalization δεν ξέρει τίποτα για physics ή math semantics — μόνο για skill IDs and metadata.

### 7.4 Personalization × interfaces

Νέα Streamlit pages:
- `/student/today` — recommended set + start practice
- `/student/progress` — mastery dashboard ανά skill
- `/teacher/cohort` — class-wide mastery heatmap + outliers
- `/teacher/student/{id}` — individual student deep-dive
- `/admin/data-export` — GDPR Article 15 self-service

CLI extensions για data ops (admin):
- `python -m prototype_v3.personalization.cli export-student-data --id ...`
- `python -m prototype_v3.personalization.cli delete-student --id ... --confirm`

---

## 8. Open Questions (πρέπει να αποφασιστούν πριν M-P0)

### 8.1 Product

1. **Single school pilot vs multi-school από αρχή;** Single school = simpler privacy + faster iteration. Multi-school = κρισιμότερο για viability validation.
2. **Free vs paid;** Επηρεάζει data collection ethics + scale assumptions.
3. **Teacher-in-loop vs autonomous;** Recommendations εμφανίζονται direct στον student, ή teacher τις προ-εγκρίνει;
4. **Curriculum sync;** Hard-coded κεφάλαιο schedule, ή dynamic από teacher input;
5. **Mobile app vs web only;** Affects engagement patterns + data needs.

### 8.2 Technical

1. **Skill DAG depth**: 3-level (chapter → topic → atomic) vs 4-level (+sub-atomic);
2. **BKT parameter calibration source**: SME priors only, ή expectation-maximization από aggregate data;
3. **Multi-skill exercises**: factorize into per-skill BKT updates (independence assumption), ή joint multi-skill model (intractable BKT, requires DKT);
4. **Real-time vs batch updates**: BKT update κάθε attempt (transactional) ή nightly batch (simpler, slower feedback);
5. **Exercise difficulty source**: SME estimate, IRT-calibrated από data, ή hybrid;

### 8.3 Privacy / legal

1. **Data residency**: EU only (γεωγραφικά constraints σε cloud provider);
2. **Parental consent flow**: in-product ή external (school administrator-mediated);
3. **Anonymization vs pseudonymization**: regulatory implications;
4. **Research data sharing**: opt-in για aggregate research use; collaboration με πανεπιστήμια;
5. **Insurance / liability**: αν recommendation causes "wrong" learning, ποιος ευθύνεται;

### 8.4 Ethical

1. **Bias auditing**: reverse-engineering ότι το σύστημα δεν disadvantages συγκεκριμένα cohorts (socioeconomic, language background);
2. **Mental health flags**: αν student δείχνει επίμονη frustration/abandonment, escalation path; (ευθύνη της platform vs ευθύνη του εκπαιδευτικού)
3. **Transparency**: students πρέπει να ξέρουν ότι σύστημα μετράει τα attempts τους; (παιδαγωγικό vs surveillance);
4. **Deletion vs inheritance**: τι γίνεται με data μετά graduation;

---

## 9. Risks & Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Matcher v3.x καθυστερεί → personalization αδύνατο | Critical | Δεν ξεκινήσεις πριν matcher contract pinned |
| GDPR violation → fines + reputation | Critical | DPIA + Greek lawyer consultation πριν launch |
| Student fatigue από repetitive recommendations | High | Diversity term στο set composer + max repeat policy |
| BKT priors λάθος → recommendations meaningless | High | SME-calibrated priors + monitoring dashboard |
| Cold start frustration | High | Diagnostic test με good UX |
| Cohort bias → some students systematically disadvantaged | High | Quarterly bias audits |
| Scale prematurely → DKT before data exists | Medium | Hard gate σε M-P3 conditions |
| Misconception detection false positives → wrong feedback | Medium | High confidence threshold + teacher review για flagged |
| Ingestion pipeline (LLM-generated exercises) → skill tag drift | Medium | SME validation step για auto-generated exercises |

---

## 10. References

- **Bayesian Knowledge Tracing**: Corbett, A. T., & Anderson, J. R. (1995). "Knowledge tracing: Modeling the acquisition of procedural knowledge." *User Modeling and User-Adapted Interaction*, 4(4), 253-278.
- **IRT foundations**: Lord, F. M. (1980). *Applications of item response theory to practical testing problems*.
- **Deep Knowledge Tracing**: Piech, C., et al. (2015). "Deep knowledge tracing." *NeurIPS*.
- **Self-Attentive Knowledge Tracing**: Pandey, S., & Karypis, G. (2019). "A self-attentive model for knowledge tracing." *EDM*.
- **FSRS** (modern spaced repetition): Ye, J., et al. (2023). "Free Spaced Repetition Scheduler" — open-source, Anki integration.
- **Submodular optimization for set selection**: Krause, A., & Golovin, D. (2014). "Submodular function maximization." *Tractability: Practical Approaches to Hard Problems*.
- **Multi-armed bandits in edtech**: Whitehill, J., & Movellan, J. (2017). "Approximately optimal teaching of approximately optimal learners." *IEEE Trans. Learning Tech.*
- **Tang dequantization** (relevant για set composition sampling): Tang, E. (2019). "A quantum-inspired classical algorithm for recommendation systems." *STOC '19*.
- **Maximal Marginal Relevance** (diversity in retrieval): Carbonell, J., & Goldstein, J. (1998). *SIGIR*.
- **Privacy by design**: Cavoukian, A. (2010). "Privacy by design: The 7 foundational principles."
- **GDPR + edtech specifically**: Council of Europe (2020). *Guidelines on safeguarding privacy in the AI age, with focus on education*.

---

## 11. Verdict

**Adaptive learning είναι το feature που μετατρέπει το StudyNet1 από solver σε platform**. Είναι το πιο high-leverage σχεδιαστικό thread που μπορείς να ξεκινήσεις, αλλά:

- **Δεν είναι v3.0**. Είναι v3.x ή v4.0.
- **Έχει hard prerequisite** το matcher (v3.x), συγκεκριμένα τη structured `AlignmentResult` contract.
- **Έχει product/legal prerequisites** (data collection ethics, GDPR DPIA, school district legalities) που είναι σοβαρότερα από τον κώδικα.
- **Phased rollout είναι κρίσιμο**. Πες όχι σε DKT πριν κερδίσεις δικαίωμα. BKT είναι production-grade — όχι προσωρινό.
- **SME involvement είναι uncompromisable**. Η pedagogical authenticity (skill taxonomy, error labels, canonicality) δεν αυτοματοποιείται.

**Recommendation στον product owner**:
1. Stage 1: ολοκλήρωσε physics M4 + matcher v3.x → πάρε structured `AlignmentResult`
2. Stage 2: pin data/privacy strategy + sign DPA με school district pilot
3. Stage 3: ξεκίνα M-P0 (BKT + greedy recommendation, ~4 εβδομάδες)
4. Stage 4: iterate to M-P1/P2 βάσει actual usage data
5. Stage 5: αξιολόγησε M-P3 (DKT) μετά 6+ μήνες continuous operation

Αν product team είναι serious για αυτή τη direction, αυτό το έγγραφο είναι **starting point** — όχι final spec. Επόμενο βήμα: alignment session με SME + privacy lawyer + product για να πιν-down τα open questions του §8 πριν γραφτεί κώδικας.
