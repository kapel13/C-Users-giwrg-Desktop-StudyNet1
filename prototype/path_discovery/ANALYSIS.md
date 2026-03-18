# Path Discovery Engine — Θεωρητική Ανάλυση Prototype

## 1. Τι Δοκιμάζουμε

Ένα BFS-based engine που παίρνει τα δεδομένα μιας άσκησης και ανακαλύπτει
ΟΛΟΥΣ τους valid τρόπους λύσης, εφαρμόζοντας SkillRules ως μετασχηματισμούς.

Αν αυτό δουλέψει → ολόκληρη η αρχιτεκτονική του StudyNet στέκεται.
Αν δεν δουλέψει → πρέπει να αλλάξει η βασική φιλοσοφία.

---

## 2. Core Concept: State + Transformations

### 2.1 State

Κάθε στιγμή της λύσης είναι ένα **state** — ένα σύνολο γνωστών ποσοτήτων:

```
Αρχικό state (από εκφώνηση):
  { v₀: 20, a: -10, v_final: 0 }

Μετά εφαρμογή skill "v = v₀ + at":
  { v₀: 20, a: -10, v_final: 0, t: 2 }

Μετά εφαρμογή skill "s = v₀t + ½at²":
  { v₀: 20, a: -10, v_final: 0, t: 2, s: 20 }
```

**Κρίσιμη απόφαση — πώς αναπαρίσταται το state:**

Κάθε ποσότητα χρειάζεται:
- **Όνομα** (symbol): `v₀`, `a`, `t`, `s`, `F`, `m` κτλ
- **Τιμή** (value): αριθμητική τιμή (20, -10, 0)
- **Μονάδα** (unit): `m/s`, `m/s²`, `s`, `m` κτλ

```python
# Απλούστερη μορφή — αρκεί για prototype
state = {
    "v0": 20.0,      # m/s
    "a": -10.0,       # m/s²
    "v": 0.0,         # m/s (τελική ταχύτητα)
}
goal = "s"            # ζητούμενο
```

**Ερώτημα 1: Χρειάζονται μονάδες στο prototype;**
- Πρόταση: ΟΧΙ στο prototype. Αριθμοί μόνο. Μονάδες = Φάση 1 validation.

**Ερώτημα 2: Πώς χειριζόμαστε vector quantities (Fx, Fy);**
- Στην κινηματική Α' Λυκείου: 1D μόνο, δεν χρειάζεται decomposition.
- Στη δυναμική: θα χρειαστεί (Φάση 1+). Prototype = μόνο scalar.

### 2.2 SkillRule ως Transformation

Κάθε SkillRule:
1. Ελέγχει αν **εφαρμόζεται** στο τρέχον state (has required quantities)
2. **Παράγει** μία νέα ποσότητα
3. Η τιμή υπολογίζεται αριθμητικά

```python
# Παράδειγμα SkillRule
{
    "skill_code": "physics.kinematics.v_squared",
    "name": "v² = v₀² + 2as",
    "formula": "v² = v₀² + 2·a·s",

    # Τι χρειάζεται για να εφαρμοστεί — ΚΑΙ τι παράγει
    # ΠΡΟΣΟΧΗ: ένας τύπος μπορεί να λύσει για ΠΟΛΛΕΣ μεταβλητές
    "variants": [
        { "needs": ["v0", "a", "s"],  "produces": "v",  "compute": "sqrt(v0**2 + 2*a*s)" },
        { "needs": ["v", "a", "s"],   "produces": "v0", "compute": "sqrt(v**2 - 2*a*s)" },
        { "needs": ["v", "v0", "a"],  "produces": "s",  "compute": "(v**2 - v0**2) / (2*a)" },
        { "needs": ["v", "v0", "s"],  "produces": "a",  "compute": "(v**2 - v0**2) / (2*s)" },
    ]
}
```

**Κρίσιμη σχεδιαστική απόφαση — Variants:**

Ένας τύπος `v² = v₀² + 2as` μπορεί να λύσει για v, v₀, a, ή s.
Πρέπει κάθε variant να είναι ξεχωριστή "εφαρμογή" στο BFS;

- **ΝΑΙ** — κάθε variant = ξεχωριστο branch. Αυτό δίνει πλήρη κάλυψη.
- Ο αριθμός variants ανά τύπο = 3-4, δεν εκρήγνυται.

---

## 3. SkillRules — Φυσική Α' Λυκείου (Κινηματική)

### 3.1 Ολόκληρο το σύνολο τύπων κινηματικής

Στην ύλη Α' Λυκείου (ευθύγραμμη κίνηση) υπάρχουν αυτοί οι βασικοί τύποι:

| # | Skill Code | Τύπος | Μεταβλητές |
|---|------------|-------|------------|
| 1 | `kinematics.velocity` | v = v₀ + a·t | v, v₀, a, t |
| 2 | `kinematics.displacement` | s = v₀·t + ½·a·t² | s, v₀, a, t |
| 3 | `kinematics.v_squared` | v² = v₀² + 2·a·s | v, v₀, a, s |
| 4 | `kinematics.avg_velocity` | s = ((v₀ + v) / 2) · t | s, v₀, v, t |
| 5 | `energy.kinetic_potential` | ½mv₀² = mgh | v₀, g, h (= s) |

Σημείωση: Ο τύπος #5 (ενεργειακή) δεν είναι αυστηρά κινηματική,
αλλά χρησιμοποιείται σε ασκήσεις κινηματικής → πρέπει να τον συμπεριλάβουμε.

### 3.2 Πόσα variants παράγονται;

| Τύπος | Μεταβλητές | Variants (λύνω για...) |
|-------|-----------|----------------------|
| v = v₀ + at | 4 | 4 (v, v₀, a, t) |
| s = v₀t + ½at² | 4 | 3 (s, v₀, a — **ΟΧΙ t**, γιατί είναι 2ου βαθμού ως προς t) |
| v² = v₀² + 2as | 4 | 4 (v, v₀, a, s) |
| s = (v₀+v)/2 · t | 4 | 4 (s, v₀, v, t) |
| ½mv₀² = mgh | 3 | 2 (v₀, h — m απλοποιείται) |

**Σύνολο: ~17 variants** — πολύ διαχειρίσιμο.

### 3.3 Ειδική Περίπτωση: s = v₀t + ½at² λύνεται για t;

Τεχνικά ναι (τύπος 2ου βαθμού → 2 λύσεις). Στο prototype:
- Πρόταση: ΕΞΑΙΡΕΣΗ. Δεν λύνουμε τύπους 2ου βαθμού ως προς t.
- Αν χρειαστεί t, ο μαθητής χρησιμοποιεί v = v₀ + at (πιο απλό).
- Αυτό αντικατοπτρίζει και τον τρόπο που λύνουν στο λύκειο.

---

## 4. BFS Algorithm — Λεπτομερής Σχεδίαση

### 4.1 Βασική Ροή

```
INPUT:
  givens = { v0: 20, a: -10, v: 0 }
  goal = "s"
  rules = [17 variants κινηματικής]

ALGORITHM (BFS):
  queue = [ (givens, []) ]           # (state, steps_so_far)
  found_paths = []

  while queue not empty:
      state, steps = queue.pop(0)    # FIFO = BFS

      if goal in state:
          found_paths.append(steps)
          continue                    # STOP expanding — βρήκαμε goal

      if len(steps) >= MAX_DEPTH:
          continue                    # πολλά βήματα, κόψε

      for variant in applicable_variants(state, rules):
          # Εφαρμόζεται αν ΟΛΕΣ οι required quantities υπάρχουν
          # ΚΑΙ η produced quantity ΔΕΝ υπάρχει ήδη (cycle detection)

          new_value = variant.compute(state)
          new_state = state | { variant.produces: new_value }
          new_steps = steps + [variant]

          queue.append((new_state, new_steps))

  return found_paths
```

### 4.2 Cycle Detection

Κρίσιμο: αν μια ποσότητα ήδη υπάρχει στο state, ΔΕΝ την ξαναυπολογίζουμε.

```
State: { v0: 20, a: -10, v: 0 }

Variant "v = v₀ + at" θα παράγει v = ?
ΑΛΛΑ v ήδη υπάρχει στο state (v = 0) → SKIP

Variant "s = (v² - v₀²) / 2a" θα παράγει s = ?
s ΔΕΝ υπάρχει → OK, εφαρμόζεται
```

Αυτό εγγυάται termination — κάθε βήμα προσθέτει ακριβώς 1 νέα ποσότητα,
και οι ποσότητες είναι finite set.

### 4.3 Παράδειγμα Εκτέλεσης

Άσκηση: v₀ = 20 m/s, a = -10 m/s², v = 0. Βρες s.

```
Βήμα 0: state = {v0:20, a:-10, v:0}, goal = s

  Applicable variants:
    [A] v_squared → s:  needs(v,v0,a) ✓ → produces s ✓
    [B] velocity → t:   needs(v,v0,a) ✓ → produces t ✓
    [C] avg_vel → t:    needs(v,v0,s) ✗ — δεν έχω s → SKIP
    [D] energy → h:     needs(v0,g) — δεν έχω g → SKIP*
    ...

  * Αν g δίνεται ρητά (10 m/s²), θα ήταν applicable.
    Κρυμμένο δεδομένο — δουλειά του LLM Ingestion.

  Branch A: state = {v0:20, a:-10, v:0, s:20} → GOAL REACHED ✓
            Path A = [v_squared→s]  (1 βήμα)

  Branch B: state = {v0:20, a:-10, v:0, t:2}
    Applicable variants:
      [B1] displacement → s: needs(v0,a,t) ✓ → produces s ✓
      [B2] avg_vel → s:      needs(v0,v,t) ✓ → produces s ✓
      [B3] v_squared → s:    needs(v,v0,a) ✓ → produces s ✓
      ...

    Branch B1: state = {..., t:2, s:20} → GOAL REACHED ✓
              Path B1 = [velocity→t, displacement→s]  (2 βήματα)

    Branch B2: state = {..., t:2, s:20} → GOAL REACHED ✓
              Path B2 = [velocity→t, avg_velocity→s]  (2 βήματα)

    Branch B3: state = {..., t:2, s:20} → GOAL REACHED ✓
              Path B3 = [velocity→t, v_squared→s]  (2 βήματα)
              Σημείωση: v_squared→s ΔΕΝ χρειάζεται t,
              δηλαδή Path B3 = A αλλά με "περιττό" βήμα.
              Αυτό είναι valid αλλά suboptimal.

RESULT: 4 paths (A, B1, B2, B3)
  + Path C (ενεργειακή) αν g δίνεται
```

### 4.4 Πρόβλημα: Περιττά Paths

Στο παραπάνω, Path B3 = [velocity→t, v_squared→s] κάνει ένα βήμα
που δεν χρησιμοποιεί (t δεν χρειάζεται για v_squared→s).

**Αυτό ΔΕΝ είναι bug.** Αφήνουμε ΟΛΟΥΣ τους paths γιατί:
1. Ένας μαθητής μπορεί πράγματι να υπολογίσει t πρώτα και μετά να
   χρησιμοποιήσει v² = v₀² + 2as (δεν ξέρει ότι δεν χρειάζεται t)
2. Δεν πειράζει αν είναι λίγα παραπάνω paths — offline execution

**Αλλά** μπορούμε να τα μαρκάρουμε:
- Paths χωρίς "dead-end" steps = βέλτιστα (educationally optimal candidates)
- Paths με περιττά βήματα = valid αλλά suboptimal

### 4.5 Max Depth & Max Paths

- **Max Depth = 7**: Ασκήσεις κινηματικής Α' Λυκείου λύνονται σε 1-4 βήματα.
  7 είναι πολύ γενναιόδωρο — safety margin.
- **Max Paths = 50**: Θεωρητικό πλαφόν. Πρακτικά αναμένουμε 3-10 paths.

---

## 5. Ανοιχτά Ερωτήματα για το Prototype

### Q1: Πώς χειριζόμαστε τύπους με πολλαπλά outputs;

Πχ ο τύπος v² = v₀² + 2as μπορεί να δώσει v ΚΑΙ -v (τετραγωνική ρίζα).
- Πρόταση: στο prototype, παίρνουμε ΜΟΝΟ τη φυσικά σωστή τιμή.
  Πχ αν v₀ > 0 και a < 0, ξέρουμε ότι |v| = θετική ρίζα.
- Full validation = Φάση 1.

### Q2: Πώς αναπαρίσταται η "ενεργειακή μέθοδος";

½mv₀² = mgh → h = v₀²/(2g)

Αυτό χρειάζεται g (βαρυτική επιτάχυνση), η οποία:
- Μερικές φορές δίνεται ρητά (g = 10 m/s²)
- Μερικές φορές είναι implicit (κρυμμένο δεδομένο)
- Στο prototype: **hardcode g = 10** ως implicit given κινηματικής.
  Στο production: το LLM Ingestion θα το εξάγει.

### Q3: Πρέπει ο αλγόριθμος να κάνει symbolic ή numeric computation;

- **Numeric** (αρκεί για prototype): βάζεις αριθμούς, παίρνεις αριθμό.
  Πλεονέκτημα: απλό, γρήγορο, αμέσως verifiable.

- **Symbolic** (SymPy, για production): χειρίζεται μεταβλητές,
  ισοδυναμίες, γενικά αποτελέσματα.
  Πλεονέκτημα: scalable σε μαθηματικά.

- **Πρόταση**: Prototype = numeric μόνο. Φυσική Α' = αριθμοί.
  Symbolic θα χρειαστεί για Math Domain (Φάση 1).

### Q4: Ένας SkillRule = ένας τύπος, ή μία "εννοιολογική μέθοδος";

Πχ "ενεργειακή μέθοδος" = 1 skill ή 2 skills (KE + PE);

- Στην κινηματική Α' Λυκείου: **1 τύπος = 1 SkillRule** αρκεί.
  Δεν υπάρχουν multi-step μέθοδοι (αυτές εμφανίζονται σε δυναμική, Β'/Γ' Λυκείου).
- Πρόταση: 1 τύπος = 1 SkillRule. Η "μέθοδος" αναδεικνύεται
  από τη σειρά skills στο path, δεν χρειάζεται χωριστή αναπαράσταση.

### Q5: BFS ή DFS;

- **BFS** (breadth-first): Βρίσκει πρώτα τα πιο σύντομα paths.
  Πλεονέκτημα: τα shortest paths = πιο πιθανά educationally optimal.
- **DFS** (depth-first): Βρίσκει ένα path γρήγορα, αλλά μπορεί
  να χαθεί σε deep branches.
- **Πρόταση: BFS** — ο χρόνος δεν μετράει (offline),
  θέλουμε πληρότητα, και τα shortest paths πρώτα.

---

## 6. Δομή Prototype Κώδικα (Plan)

```
prototype/path_discovery/
├── ANALYSIS.md              ← αυτό το αρχείο
├── engine.py                ← BFS discovery algorithm
├── skill_rules.py           ← SkillRules κινηματικής Α' Λυκείου
├── models.py                ← State, PathStep, Path, PathTree dataclasses
├── exercises.py             ← 5-10 test exercises με known expected paths
└── test_discovery.py        ← Τρέχει discovery, ελέγχει ότι βρίσκει τα σωστά paths
```

---

## 7. Test Cases (Ασκήσεις Κινηματικής)

### Exercise 1 — Κατακόρυφη Βολή (αναφέρεται στο spec §2.6)
```
Εκφώνηση: Σώμα εκτοξεύεται κατακόρυφα με v₀ = 20 m/s. Βρες μέγιστο ύψος.
Givens: { v0: 20, a: -10, v: 0 }
Goal: s
Expected paths:
  A: [v_squared → s]           (1 βήμα)
  B: [velocity → t, displacement → s]  (2 βήματα)
  C: [velocity → t, avg_velocity → s]  (2 βήματα)
  D: [energy → h]              (1 βήμα, αν g στα givens)
```

### Exercise 2 — Ευθύγραμμη Ομαλά Επιταχυνόμενη
```
Εκφώνηση: Αυτοκίνητο ξεκινά από ηρεμία και επιταχύνεται με a = 2 m/s²
           για t = 10 s. Βρες την τελική ταχύτητα.
Givens: { v0: 0, a: 2, t: 10 }
Goal: v
Expected paths:
  A: [velocity → v]            (1 βήμα, v = 0 + 2·10 = 20)
```

### Exercise 3 — Βρες χρόνο
```
Εκφώνηση: Σώμα κινείται με v₀ = 10 m/s και a = -2 m/s².
           Πότε σταματά;
Givens: { v0: 10, a: -2, v: 0 }
Goal: t
Expected paths:
  A: [velocity → t]            (1 βήμα, t = (0-10)/(-2) = 5)
```

### Exercise 4 — Δύο ζητούμενα (multi-goal)
```
Εκφώνηση: v₀ = 30 m/s, a = -10 m/s². Βρες (α) χρόνο μέχρι
           να σταματήσει, (β) απόσταση που διάνυσε.
Givens: { v0: 30, a: -10, v: 0 }
Goals: [t, s]  (sub-questions)
Expected: α → [velocity → t], β → [displacement → s] ή [v_squared → s]
```

### Exercise 5 — Βρες επιτάχυνση
```
Εκφώνηση: Σώμα κινείται και σε 5 s η ταχύτητά του αυξάνεται
           από 10 m/s σε 30 m/s. Βρες επιτάχυνση.
Givens: { v0: 10, v: 30, t: 5 }
Goal: a
Expected paths:
  A: [velocity → a]            (1 βήμα, a = (30-10)/5 = 4)
```

---

## 8. Κριτήρια Επιτυχίας Prototype

| Κριτήριο | Πώς ελέγχεται |
|----------|---------------|
| Βρίσκει ΟΛΟΥΣ τους αναμενόμενους paths | Τρέξε 5 ασκήσεις, σύγκρινε output με expected |
| ΔΕΝ βρίσκει invalid paths | Κάθε path → αριθμητικό verification (φτάνει στο σωστό αποτέλεσμα;) |
| Τερματίζει πάντα | Cycle detection + max depth → εγγυημένο |
| Εκτελείται σε <1 sec | 17 variants × max depth 7 = μικρό search space |
| Paths μαρκάρονται σωστά | Shortest = optimal candidates, longer = valid but suboptimal |

---

## 9. Μετά το Prototype — Τι Ακολουθεί

Αν τα 5 κριτήρια περάσουν:

### Βήμα 1 — Matching Engine prototype
Fake student input (hardcoded skill sequences) → compare με PathTree →
βρες closest path + divergence_step. Καθαρό sequence matching, χωρίς OCR/LaTeX.

### Βήμα 2 — Επέκταση SkillRules σε δυναμική
Προσθήκη Newton's laws (ΣF=ma), δυνάμεις (βάρος, τριβή, κ.α.),
decomposition (κεκλιμένο). Αυτό φέρνει 2D state (Fx, Fy) και
multi-step paths 4-5 βημάτων (πχ κεκλιμένο με τριβή).
Πηγή: Νευτωνας.κινηματικη.txt §2-4, §10.

### Βήμα 3 — Math Domain prototype
SymPy-based SkillRules αντί numeric. Ασκήσεις Μαθηματικών Α' Λυκείου
(εξισώσεις, ανισώσεις). Εδώ αλλάζει ο τρόπος: expression transformation
αντί αριθμητικής πράξης.

### Βήμα 4 — LLM Ingestion test
Εκφώνηση σε ελληνικά → ExerciseContext JSON. Δοκιμή σε 5-10
πραγματικές εκφωνήσεις: εξάγει σωστά givens, implicit givens,
context_type, conditions;

### Βήμα 5 — Φάση 1 (Domain Foundation)
Αν όλα τα παραπάνω δουλεύουν → full project structure,
Shared Kernel, aggregates, unit tests. Ξεκινάει η πραγματική ανάπτυξη.

---

## 10. Σημειώσεις από Νευτωνας.κινηματικη.txt

Πηγή: `analysis/versions/path finding engine/Νευτωνας.κινηματικη.txt`

### 10.1 Τύποι που λείπουν από το prototype (δεν χρειάζονται τώρα)

Το prototype χρησιμοποιεί 5 τύπους σταθερής επιτάχυνσης. Το αρχείο
δείχνει ότι υπάρχουν κι άλλοι βασικοί που θα χρειαστούν αργότερα:

| Τύπος | Χρήση | Πότε μπαίνει |
|-------|-------|--------------|
| `u_μ = s_ολ / t_ολ` | Μέση ταχύτητα (scalar) | Βήμα 2 |
| `v_μ = Δx / Δt` | Μέση διανυσματική ταχύτητα | Βήμα 2 |
| `a = Δv / Δt` | Ορισμός επιτάχυνσης | Βήμα 2 |
| `x = x₀ + v·t` | Ομαλή ευθύγραμμη (a=0) | Βήμα 2 |
| `Δx = x - x₀` | Ορισμός μετατόπισης | Βήμα 2 |

### 10.2 SkillRules δυναμικής (Βήμα 2)

Νόμοι Νεύτωνα:

| Skill Code | Τύπος | Σημείωση |
|------------|-------|----------|
| `newton.second_law` | ΣF = m·a | Βασικός — συνδέει δυνάμεις με επιτάχυνση |
| `newton.second_law_x` | ΣFx = m·ax | Σε άξονα x |
| `newton.second_law_y` | ΣFy = m·ay | Σε άξονα y |
| `newton.first_law` | ΣF = 0 → a = 0 | Ισορροπία ή σταθερή ταχύτητα |
| `newton.third_law` | F_AB = -F_BA | Δράση-αντίδραση |

Δυνάμεις:

| Skill Code | Τύπος | Σημείωση |
|------------|-------|----------|
| `force.weight` | w = m·g | Πάντα κατακόρυφα κάτω |
| `force.normal` | N | Κάθετη στην επιφάνεια — ΟΧΙ πάντα mg |
| `force.friction` | T = μ·N | Αντίθετη της κίνησης |
| `force.spring` | Fελ = k·x | Προς θέση ισορροπίας |

Κεκλιμένο επίπεδο (decomposition):

| Skill Code | Τύπος | Σημείωση |
|------------|-------|----------|
| `decomposition.weight_parallel` | wx = mg·sinθ | Παράλληλα στο επίπεδο |
| `decomposition.weight_perpendicular` | wy = mg·cosθ | Κάθετα στο επίπεδο |

### 10.3 Composite Patterns (multi-step paths για testing αργότερα)

Αυτά είναι γνωστά paths 3-5 βημάτων που ο engine πρέπει να βρει
αυτόματα όταν προστεθεί η δυναμική:

**Pattern A — Οριζόντιο χωρίς τριβή:**
```
ΣFy = 0 → N = mg
ΣFx = m·a → a = F/m
v = v₀ + at (ή άλλος κινηματικός)
```

**Pattern B — Οριζόντιο με τριβή:**
```
N = mg
T = μN = μmg
F - T = ma → a = (F - μmg) / m
κινηματική με αυτό το a
```

**Pattern C — Κεκλιμένο χωρίς τριβή:**
```
wx = mg·sinθ
mg·sinθ = ma → a = g·sinθ
κινηματική με αυτό το a
```

**Pattern D — Κεκλιμένο με τριβή:**
```
wy = mg·cosθ → N = mg·cosθ
T = μN = μmg·cosθ
mg·sinθ - μmg·cosθ = ma → a = g(sinθ - μcosθ)
κινηματική με αυτό το a
```

**Pattern E — Κατακόρυφη βολή:**
```
a = -g (ή +g ανάλογα άξονα)
v = 0 στο ανώτερο σημείο
t_ανόδου = v₀/g
h_max = v₀²/2g
```

**Pattern F — Ελεύθερη πτώση:**
```
v₀ = 0, a = g
v = g·t
h = ½g·t²
v² = 2gh
```

### 10.4 Decision Tree ("πότε ποιον τύπο") — Validation

Το αρχείο §11 δίνει ένα χειροκίνητο decision tree:

```
Δεν δίνεται χρόνος     → v² = v₀² + 2aΔx
Δεν δίνεται θέση       → v = v₀ + at
Δεν δίνεται τελική v   → x = x₀ + v₀t + ½at²
Δίνεται v₀, v, t       → Δx = [(v₀+v)/2]·t
Έχει δυνάμεις          → ΣF = ma
Ισορροπία              → ΣF = 0
```

Ο BFS του prototype κάνει ακριβώς αυτό αυτόματα — κοιτάει ποιες
ποσότητες υπάρχουν στο state και εφαρμόζει τον κατάλληλο τύπο.
Αυτό το decision tree μπορεί να χρησιμοποιηθεί ως **validation**:
αν ο engine δεν βρει path που αντιστοιχεί σε κάποιον κανόνα εδώ,
κάτι λείπει.

### 10.5 Υλικό για SkillHints / SkillComments (μελλοντικό)

Δεν αφορά τον engine αλλά αξίζει σαν σημείωση:

- **§6 (Κόλπα)**: "Πρώτα ξεχωρίζω κινηματική ή δυναμική" →
  μελλοντικό nudge-level hint
- **§8 (Συχνά λάθη)**: "N ≠ mg πάντα", "δράση-αντίδραση σε
  διαφορετικά σώματα" → μελλοντικά SkillComments
- **§7 (Σειρά σκέψης)**: 7-βήματο problem-solving → μελλοντικό
  guide-level hint structure
