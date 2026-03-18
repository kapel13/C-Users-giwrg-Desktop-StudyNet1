# StudyNet — Πλήρης Προδιαγραφή Συστήματος v2

Adaptive Learning Platform για Πανελλήνιες Εξετάσεις
Ενσωματώνει Path Discovery Engine — Μάρτιος 2026

---

## 1. Όραμα Προϊόντος

Προσαρμοστικό ψηφιακό εργαλείο για μαθητές Πανελληνίων Εξετάσεων. Δύο περιβάλλοντα: **Tenant** (φροντιστήριο) και **Study Net** (πλατφόρμα). Φιλοσοφία: τρίγωνο φροντιστήριο – καθηγητής – μαθητής, με γονείς ως παρατηρητές προόδου.

### 1.1 Δύο Περιβάλλοντα

| Tenant (Φροντιστήριο) | Study Net (Πλατφόρμα) |
|---|---|
| Για οργανισμούς και φροντιστήρια | Για μαθητές χωρίς φροντιστήριο / ατομική συνδρομή |
| Καθηγητές διαχειρίζονται τμήματα, ασκήσεις, θεωρία | Αποκλειστικά δικό μας περιεχόμενο — verified λύσεις |
| Συνεργασία καθηγητή-μαθητή | Ο μαθητής δεν επιλέγει ασκήσεις — το σύστημα τις πετά |
| Homework, assignments, διαγωνίσματα, analytics | Στοχευμένη εξάσκηση βάσει skill profile + επιλογές κεφαλαίων |
| Πρόσβαση με συμφωνία φροντιστηρίου | Πρόσβαση με ατομική συνδρομή |

> Ο tenant student βλέπει ΚΑΙ τα δύο περιβάλλοντα. Ο platform student βλέπει ΜΟΝΟ το Study Net.

### 1.2 Navigation Structure

Τρία sections: **Φροντ (X)** → περιβάλλον φροντιστηρίου | **Study Net** → περιβάλλον πλατφόρμας | **Profile**

Main Page = αρχική για μη logged-in χρήστες → redirect στο login.

### 1.3 Κύριες Αξίες

- Αυτόματη ανακάλυψη ΟΛΩΝ των δυνατών λύσεων ανά άσκηση — όχι χειροκίνητη καταγραφή
- Προσαρμοστικότητα βάσει skill profile κάθε μαθητή
- Εξατομικευμένα σχόλια βάσει skill αδυναμιών — reusable σε όλες τις ασκήσεις
- Ακριβής εντοπισμός σημείου λάθους (divergence step) — όχι απλός βαθμός
- Άμεσο feedback μετά από κάθε υποβολή — closest matching path + εναλλακτική λύση
- Ο χρόνος του καθηγητή αξιοποιείται καλύτερα — γράφει μόνο εκφώνηση + απάντηση
- Ενημέρωση γονέων σχεδόν καθημερινά χωρίς άμεση επαφή με φροντιστήριο
- Self-expanding solution base — νέα paths ανακαλύπτονται αυτόματα από μαθητές

### 1.4 Μαθήματα & Επέκταση

- **MVP Prototype**: Μαθηματικά Α' Λυκείου + Φυσική Α' Λυκείου (δύο μαθήματα ταυτόχρονα — testing engines, matching, ingestion σε πραγματικές ασκήσεις πριν το scale)
- **MVP Full**: Επέκταση σε Β' + Γ' Λυκείου (Φυσική + Μαθηματικά Γενικής + Προσανατολισμού)
- **Φάση 3+**: Χημεία, Θεωρητική, Οικονομική, Υγείας κατεύθυνση

> Η αρχιτεκτονική είναι subject-agnostic. Νέα μαθήματα = νέο domain + SkillRules, χωρίς αλλαγή στα engines.

---

## 2. Βασική Φιλοσοφία: Path Discovery

### 2.1 Τι Είναι

Αντί ο καθηγητής να γράφει manually λύσεις (Solution → Steps → Skills), το σύστημα **ανακαλύπτει αυτόματα ΟΛΟΥΣ τους valid τρόπους λύσης** μέσω ενός domain-specific engine που εφαρμόζει skills ως μετασχηματισμούς.

```
ΠΑΛΙΑ ΠΡΟΣΕΓΓΙΣΗ:
  Καθηγητής → γράφει Solution(s) → γράφει Steps → μαπάρει Skills
  Μαθητής → Comparison Engine βρίσκει best-match Solution → βαθμός

ΝΕΑ ΠΡΟΣΕΓΓΙΣΗ:
  Καθηγητής → γράφει Exercise (εκφώνηση + σωστή απάντηση)
  → Path Discovery Engine ανακαλύπτει ΟΛΟΥΣ τους valid τρόπους λύσης (offline)
  → Αποθηκεύονται ως PathTree
  Μαθητής → Matching Engine βρίσκει closest path ΣΤΟ TREE → βαθμός + ακριβής εντοπισμός λάθους
```

### 2.2 Γιατί

1. **Πληρότητα**: Αδύνατο να γραφτούν manually όλοι οι τρόποι λύσης (εκθετικοί συνδυασμοί skills)
2. **Αξιολόγηση**: Αν ο μαθητής κάνει υβρίδιο δύο λύσεων, καμία predefined δεν ταιριάζει → λάθος βαθμός + λάθος skill tracking
3. **Κλιμάκωση**: Ο καθηγητής γράφει μόνο εκφώνηση + απάντηση, όχι πολλαπλές πλήρεις λύσεις

### 2.3 Πώς Λειτουργεί

Κάθε skill είναι ένας **μετασχηματισμός** (transformation rule): παίρνει μια κατάσταση (γνωστές ποσότητες + σχέσεις) και παράγει νέα δεδομένα.

1. Ξεκινά με τα δεδομένα της άσκησης (γνωστά) και το ζητούμενο
2. Ελέγχει ποια skills εφαρμόζονται στην τρέχουσα κατάσταση
3. Εφαρμόζει κάθε applicable skill → νέο branch στο tree
4. Επαναλαμβάνει μέχρι να φτάσει στο ζητούμενο ή να εξαντληθεί
5. Όλα τα valid paths αποθηκεύονται

### 2.4 Offline Execution

Τρέχει **μία φορά**, κατά το ingestion της άσκησης. Ο μαθητής δεν περιμένει ποτέ.
Δεν χρειάζονται aggressive heuristics — ας πάρει λεπτά ή ώρες.

Boundaries:
- **Cycle Detection**: αν ένα βήμα παράγει σχέση που ήδη υπάρχει → invalid branch
- **Max Depth**: λογικό όριο βημάτων (6-7 για φυσική λυκείου)
- **Validity Check**: κάθε βήμα ελέγχεται μαθηματικά/φυσικά

### 2.5 Self-Expanding Solution Base

Όταν μαθητής υποβάλλει σωστό αποτέλεσμα με **άγνωστο path**:
1. Verification τρέχει on-demand (γραμμικό κόστος)
2. Αν valid → αποθηκεύεται ως νέο path (`source=student`)
3. Αν περιέχει βήμα χωρίς γνωστό skill → μαρκάρεται για manual review
4. Νέο path διαθέσιμο για ΟΛΟΥΣ τους μελλοντικούς μαθητές

> Network effect: περισσότεροι μαθητές → περισσότερα paths → καλύτερη αξιολόγηση

### 2.6 Παράδειγμα

Άσκηση: "Ένα σώμα εκτοξεύεται κατακόρυφα με v₀ = 20 m/s. Βρες το μέγιστο ύψος."
Δεδομένα: v₀ = 20 m/s, a = -10 m/s², v = 0 (στο μέγιστο ύψος)
Ζητούμενο: h (= s)

- **Path A**: v² = v₀² + 2as → 0 = 400 + 2(-10)s → s = 20m. (1 βήμα)
- **Path B**: v = v₀ + at → t = 2s, μετά s = v₀t + ½at² → s = 20m. (2 βήματα)
- **Path C**: Ενεργειακή: ½mv₀² = mgh → h = v₀²/2g = 20m. (1 βήμα, διαφορετικό skill)

Και τα τρία βρίσκονται αυτόματα, αποθηκεύονται, και είναι έτοιμα για matching.

---

## 3. Roles

| Role | Περιβάλλον | Περιγραφή |
|---|---|---|
| **Admin** | Tenant | Οργανωτής φροντιστηρίου — τμήματα, θεωρία, ανακοινώσεις, στατιστικά. Πρόσβαση σε όλα τα τμήματα. |
| **Teacher** | Tenant | Διαχειρίζεται τα δικά του τμήματα — αναθέτει ασκήσεις, ελέγχει πρόοδο, βλέπει προσπάθειες. |
| **Independent Teacher** | Tenant (ιδιαίτερα) | Teacher + Admin δικαιώματα. Πλήρης αυτονομία. Για καθηγητές ιδιαίτερων. |
| **Student (tenant)** | Tenant + Study Net | Homework, υποβολές, feedback. Πρόσβαση και στο Study Net. |
| **Student (platform)** | Study Net μόνο | Ατομική συνδρομή. Δεν βλέπει tenant περιβάλλον. |
| **Parent** | Tenant (read-only) | Πρόοδος παιδιού, δραστηριότητα, ανακοινώσεις. |

---

## 4. Homework Submission Flow

Κεντρικό interaction loop — πώς ο μαθητής λύνει και υποβάλλει άσκηση.

### 4.1 Βήματα

1. Μαθητής ανοίγει homework dashboard → βλέπει ανατεθείσες ασκήσεις
2. Πατά σε άσκηση → βλέπει preview (ΔΕΝ βλέπει εκφώνηση ακόμα)
3. Πατάει ξεκίνα → εμφανίζεται η άσκηση (ΟΧΙ λύση)
4. Λύνει: τετράδιο (→ φωτογραφία) ή math keyboard
5. Επιλέγει τρόπο υποβολής:

#### Επιλογή 1 — Τελική Υποβολή

Ο μαθητής θεωρεί ότι η λύση είναι έτοιμη.

- Σύστημα αναγνωρίζει βήματα (OCR φωτο → LaTeX ή direct LaTeX)
- Matching Engine συγκρίνει με PathTree → βρίσκει closest path + divergence
- Υπολογίζεται βαθμός, εντοπίζονται λάθη ανά βήμα
- Καθηγητής λαμβάνει: προσπάθεια + evaluation_zone + βαθμός + divergence_step
- Μαθητής αποκτά πρόσβαση: closest matching path + educationally optimal path + SkillComments

#### Επιλογή 2 — Ξανά Προσπάθεια με Hints

Ο μαθητής θέλει βοήθεια πριν υποβάλει.

- Σύστημα κρατά πρώτη προσπάθεια (pure attempt)
- Matching Engine βρίσκει divergence_step → SkillHint για εκείνο το skill
- Εμφανίζονται hints — στοχευμένα στο ΑΚΡΙΒΕΣ σημείο λάθους
- Hint level: nudge → guide → reveal (ανάλογα πόσες φορές ξαναστραβώνει)
- Μαθητής ξαναπροσπαθεί και υποβάλλει τελικά
- Καθηγητής λαμβάνει ΔΥΟ προσπάθειες:
  - (α) pure — χωρίς hints, με βαθμό + divergence
  - (β) με hints — ποια SkillHints πήρε, με βαθμό + divergence
- Μαθητής αποκτά πρόσβαση: closest path + optimal path + SkillComments

> Η διπλή προσπάθεια δίνει πολύτιμη πληροφορία: αν βελτιώθηκε με hint και ποιο skill hint χρειάστηκε.

### 4.2 Τρόποι Υποβολής

| Τρόπος | Περιγραφή | Processing |
|---|---|---|
| Φωτογραφία τετραδίου | Μαθητής φωτογραφίζει λύση | OCR → LaTeX → Matching Engine |
| Math Keyboard | Ενσωματωμένο keyboard μαθηματικών συμβόλων | Direct LaTeX → Matching Engine |

### 4.3 Τύποι Ασκήσεων

| Τύπος | exercise_type | Περιγραφή | Υποβολή | Path Discovery |
|---|---|---|---|---|
| Άσκηση εξάσκησης | `open` | Ανοιχτή λύση βήμα-βήμα | Φωτο ή math keyboard | NAI |
| Σωστό / Λάθος | `true_false` | Δήλωση αληθής ή ψευδής | Επιλογή + αιτιολόγηση (optional) | ΟΧΙ — απλό comparison |
| Multiple Choice | `multiple_choice` | Επιλογή από απαντήσεις | Click επιλογής | ΟΧΙ — απλό comparison |
| Θέμα Πανελληνίων | `panellinies` | Σύνθετο θέμα με υποερωτήματα (α,β,γ,δ) | Φωτο ή math keyboard ανά υποερώτημα | NAI — ανά υποερώτημα |
| Εξάσκηση θεωρίας | `theory` | Ερωτήσεις θεωρητικής κατανόησης | Κείμενο ή multiple choice | ΟΧΙ — απλό comparison |

### 4.4 Τρεις Ζώνες Αξιολόγησης

Κάθε υποβολή σε `open`/`panellinies` άσκηση πέφτει σε μία από τρεις ζώνες:

| Ζώνη | Περιγραφή | Αποτέλεσμα |
|------|-----------|------------|
| **Known Path** | Το path του μαθητή ταιριάζει με pre-computed path. ~95% περιπτώσεων. | Πλήρες skill tracking, βαθμός, SkillComments, BKT update ανά βήμα |
| **Correct Unknown** | Σωστό αποτέλεσμα, αλλά κανένα known path δεν ταιριάζει. | Βαθμός ΝΑΙ, skill-level feedback ΟΧΙ, **BKT ΟΧΙ** (δεν γνωρίζουμε ποια skills χρησιμοποιήθηκαν). Μαρκάρεται για review. Αν valid → νέο path (`source=student`). |
| **Wrong** | Λανθασμένο αποτέλεσμα. | Closest matching path + σημείο απόκλισης (divergence_step). Skill tracking, BKT update. |

### 4.5 Εμφάνιση Λύσης μετά Υποβολή

| Κατάσταση | Κύρια Λύση (1η προτεραιότητα) | Εναλλακτική (2η προτεραιότητα) |
|-----------|-------------------------------|-------------------------------|
| Μαθητής έκανε λάθος | Closest matching path (δείχνει πού στράβωσε) | Educationally optimal path |
| Μαθητής έκανε σωστά | Matching path (επιβεβαίωση) | Πιο σύντομο/καθαρό path (αν υπάρχει) |

> Γιατί πρώτα closest: αν ο μαθητής έκανε λάθος, χρειάζεται να δει πού ακριβώς στράβωσε μέσα στη ΔΙΚΗ ΤΟΥ πορεία. Μια εντελώς διαφορετική λύση δεν τον βοηθά.

---

## 5. Bounded Contexts

| Domain | Περιεχόμενο | Σημείωση |
|---|---|---|
| **Shared Kernel** | Base classes, Value Objects, Domain Events, Repository interfaces | Μόνο stdlib, μηδέν FastAPI/ORM |
| **Identity & Access** | Authentication, Authorization, JWT, Roles | Per-tenant roles |
| **Organization** | Tenant, Course, Membership, Subscription | Multi-tenant model |
| **Curriculum** | Subject, Grade, Chapter, SubChapter, Topic, SkillCode | Shared reference data — όλα τα domains αναφέρονται εδώ |
| **Exercise** | Exercise, statement, type, correct_answer, given/goal quantities | Περιεχόμενο ασκήσεων — ΧΩΡΙΣ solutions |
| **Path Discovery** | PathTree, Path, PathStep, discovery algorithm, tree matching | Ανακάλυψη + αποθήκευση + matching valid paths |
| **Subject (Physics/Math)** | SkillRules, formulas, applicability, equivalence | Stateless — παρέχει κανόνες στα engines |
| **Student Progress** | Attempt, SkillMastery, ProgressProjection, BKT Engine | Καρδιά της προσαρμοστικότητας |
| **Assignment & Delivery** | Assignment, SkillComment, SkillHint, SkillVisual, Announcement, Document | Πώς φτάνει περιεχόμενο + feedback στον μαθητή |
| **Notification** | Notifications για μαθητές, γονείς, καθηγητές | Events-driven |

### Path Discovery Domain — Responsibilities

```
Owns:
  - PathTree aggregate (root)
  - Path entity
  - PathStep entity

Depends on:
  - Shared Kernel     → ExerciseContext (value object — givens, unknowns, conditions, context_type, sub_questions, dependencies, diagram_data, domain_hints)
  - Subject domain    → SkillRules (applicable transformations)
  - Curriculum domain → skill_codes

Consumed by:
  - Student Progress  → matched_path_id, divergence_step, evaluation_zone
  - Assignment domain → solution display, hints context
  - AI Q&A           → closest path + student steps για context
```

---

## 6. Domain Model — Aggregates

### 6.1 Tenant

| | |
|---|---|
| **Fields** | `tenant_id`, `name`, `subscription_plan`, `subject_codes[]`, `created_on` |
| **Owns** | Memberships, Courses |
| **Invariants** | Τουλάχιστον ένας admin ανά tenant |

### 6.2 Membership

| | |
|---|---|
| **Identity** | `(tenant_id, user_id)` — composite key |
| **Fields** | `role`: `student` \| `teacher` \| `independent_teacher` \| `admin` \| `parent` |
| **Domain Events** | `MembershipCreated`, `MembershipRoleChanged` |
| **Invariants** | `independent_teacher` = teacher + admin permissions. Ένας user μπορεί να έχει διαφορετικό role σε διαφορετικούς tenants. |

### 6.3 Course

| | |
|---|---|
| **Fields** | `course_id`, `tenant_id`, `name`, `subject_code`, `grade_code` |
| **Owns** | CourseMember entities (join table) |
| **Domain Events** | `CourseCreated`, `StudentEnrolled`, `TeacherAssigned` |
| **Invariants** | `subject_code` πρέπει να είναι ενεργό στον tenant. Τουλάχιστον ένας teacher ανά course. |

### 6.3.1 CourseMember

| | |
|---|---|
| **Identity** | `(course_id, user_id)` — composite key |
| **Fields** | `role`: `student` \| `teacher` |
| **Λογική** | Join entity — ένας user μπορεί να είναι σε πολλά courses, ένα course έχει πολλούς members. |

### 6.4 CurriculumNode (Curriculum Domain)

| | |
|---|---|
| **Ιεραρχία** | `Subject → Grade → Chapter → SubChapter → Topic → Skill → Sub-skill` |
| **Παράδειγμα** | `physics → lykeio-3 → kinematics → uniform-acceleration → displacement → v-squared-formula` |
| **Key concept** | Shared reference data. Όλα τα domains αναφέρονται με `skill_code` strings. Δεν κρατάνε αντίγραφα. |

### 6.5 Exercise

| | |
|---|---|
| **Fields** | `exercise_id`, `scope`: `platform` \| `tenant`, `subject_code`, `grade_code`, `main_chapter`, `sub_chapter`, `content_kind`: `practice` \| `exam`, `exercise_type`: `open` \| `multiple_choice` \| `true_false` \| `panellinies` \| `theory`, `statement`, `correct_answer`, `given_quantities`: JSON, `goal_quantity`: str, `difficulty`: `easy` \| `medium` \| `hard` \| `olympiad` (optional override), `tenant_id` (nullable), `course_id` (nullable), `created_by`, `exam_theme`: `a` \| `b` \| `g` \| `d` (nullable), `chapter_scope`: `specific` \| `all` (nullable), `path_tree_id` (nullable) |
| **Domain Events** | `ExerciseCreated`, `PathTreeGenerated` |
| **Invariants** | Για `open`/`panellinies`: τουλάχιστον ένα complete PathTree πριν γίνει visible. Για `multiple_choice`/`true_false`/`theory`: `correct_answer` required. |

### 6.6 PathTree (Path Discovery Domain)

| | |
|---|---|
| **Identity** | `path_tree_id` |
| **Fields** | `exercise_id`, `generated_on`, `status`: `complete` \| `partial` \| `pending`, `total_paths`: int, `discovery_duration_ms`: int |
| **Owns** | Paths (1..N) |
| **Domain Events** | `PathTreeGenerated`, `PathTreeUpdated` |
| **Invariants** | Τουλάχιστον 1 valid path πριν status = `complete` |

### 6.7 Path

| | |
|---|---|
| **Identity** | `path_id` |
| **Fields** | `path_tree_id`, `steps_count`: int, `skill_sequence`: `[skill_code, ...]`, `is_educationally_optimal`: bool, `source`: `discovered` \| `student` \| `manual`, `review_status`: `auto_verified` \| `approved` \| `rejected` (for student paths), `difficulty_score`: float (auto-calculated), `created_on` |
| **Owns** | PathSteps (ordered list) |
| **Domain Events** | `PathDiscovered`, `StudentPathVerified` |
| **Source logic** | `discovered` = discovery algorithm, `student` = μαθητής + verified, `manual` = χειροκίνητα |

### 6.8 PathStep

| | |
|---|---|
| **Identity** | `path_step_id` |
| **Fields** | `skill_code`: str, `formula_used`: str, `input_state`: JSON, `output_state`: JSON, `latex_expression`: str |
| **Ownership** | Ανήκει σε Path μέσω join table `(path_id, path_step_id, order)`. Ένα PathStep μπορεί να ανήκει σε πολλαπλά Paths (DAG/shared steps). Η σειρά (`order`) ορίζεται στο join table, ΟΧΙ στο PathStep. |
| **Key concept** | `input_state` = γνωστές ποσότητες/σχέσεις ΠΡΙΝ. `output_state` = ΜΕΤΑ. Επιτρέπει ακριβή σύγκριση με βήματα μαθητή. |

### 6.9 SkillRule (Subject Domain — domain layer, ΟΧΙ DB)

| | |
|---|---|
| **Δεν αποθηκεύεται σε DB** | Ζει στον κώδικα του PhysicsDomain / MathDomain |
| **Fields** | `skill_code`: str, `name`: str, `formula`: str, `required_quantities`: `[str]`, `produces`: str, `applicability_check`: callable |
| **Παράδειγμα** | `skill_code="physics.kinematics.v_squared"`, `formula="v² = v₀² + 2as"`, `required_quantities=["v₀", "a", "s"]` ή `["v", "a", "s"]`, `produces="v"` ή `"s"` |

### 6.10 SkillComment (Assignment & Delivery Domain)

| | |
|---|---|
| **Identity** | `comment_id` |
| **Fields** | `skill_code`: str, `author_id`, `body`: str, `target_student_id` (nullable), `context_exercise_id` (nullable), `mastery_threshold`: float, `difficulty_tags[]`, `created_on` |
| **Λογική εμφάνισης** | `target_student_id = null` → global. `target_student_id = X` → εμφανίζεται ΜΟΝΟ αν `mastery(skill_code) < mastery_threshold`. |
| **Πλεονέκτημα** | Γράφεται μία φορά ανά skill, εμφανίζεται σε ΚΑΘΕ path που χρησιμοποιεί αυτό το skill. |

### 6.11 SkillHint (Assignment & Delivery Domain)

| | |
|---|---|
| **Identity** | `hint_id` |
| **Fields** | `skill_code`: str, `author_id`, `body`: str, `hint_level`: `nudge` \| `guide` \| `reveal`, `created_on` |
| **Λογική** | Μετά τη 1η προσπάθεια, hint για το skill στο divergence_step. Level αυξάνεται σε κάθε αποτυχία στο ίδιο skill. |

### 6.12 SkillVisual (Assignment & Delivery Domain)

| | |
|---|---|
| **Identity** | `visual_id` |
| **Fields** | `skill_code`: str, `renderer`: str, `payload_ref`: str, `linked_comment_id` (nullable), `created_on` |

### 6.13 Attempt (Student Progress Domain)

| | |
|---|---|
| **Fields** | `attempt_id`, `tenant_id` (nullable — null για platform students), `student_id`, `exercise_id`, `score`: float [0,1], `duration_seconds`: int, `occurred_on` |
| **Path Discovery Fields** | `matched_path_id` (nullable), `evaluation_zone`: `known_path` \| `correct_unknown` \| `wrong`, `student_steps`: JSON, `divergence_step` (nullable): int |
| **Optional Fields** | `upload_ref` (S3 key), `selected_option` (multiple choice), `latex_transcription` (OCR output), `skill_hint_ids_used[]` |
| **Linked Attempts** | `attempt_type`: `pure` \| `with_hints`, `parent_attempt_id` (για linked attempts) |
| **Domain Events** | `AttemptRecorded`, `ExerciseCompleted` |
| **Triggers** | BKT update ανά βήμα (per-step, ΟΧΙ per-exercise) |

### 6.14 SkillMastery (Student Progress Domain)

| | |
|---|---|
| **Identity** | `(student_id, skill_code)` — global per student, ΟΧΙ per tenant |
| **Fields** | `mastery`: float [0,1], `attempts`: int, `last_observation_correct`: bool, `updated_on` |
| **BKT Params** | `initial_knowledge=0.25`, `learn=0.20`, `guess=0.20`, `slip=0.10` |

### 6.15 ProgressProjection (Student Progress Domain)

| | |
|---|---|
| **Identity** | `(tenant_id, student_id, exercise_id)` |
| **Fields** | `attempts`: int, `best_score`: float, `last_score`: float, `completed`: bool, `updated_on` |

### 6.16 Assignment (Assignment & Delivery Domain)

| | |
|---|---|
| **Fields** | `assignment_id`, `tenant_id`, `course_id`, `teacher_id`, `student_id`, `exercise_id`, `allow_solutions`, `created_on` |
| **Extra fields** | `deadline` (για διαγωνίσματα), `assignment_group_id` (ομαδικές αναθέσεις / διαγωνίσματα), `hint_allowed`: bool |

### 6.17 Announcement

| | |
|---|---|
| **Fields** | `announcement_id`, `tenant_id`, `author_id`, `author_role`, `message`, `audience_roles[]` (`student` \| `teacher` \| `admin` \| `parent` \| `all`), `course_id` (nullable — αν null = tenant-wide), `created_on` |

### 6.18 Document

| | |
|---|---|
| **Fields** | `document_id`, `tenant_id`, `course_id`, `title`, `resource_url`, `created_by`, `created_on` |

---

## 7. Engine Architecture

### 7.1 Engines

| Engine | Σκοπός | Τεχνολογία |
|--------|--------|------------|
| **Path Discovery Engine** | Ανακαλύπτει offline ΟΛΟΥΣ τους valid τρόπους λύσης. Τρέχει μία φορά κατά ingestion. | SkillRules (domain-specific) + tree search |
| **Matching Engine** | Αναγνωρίζει skill_code ανά βήμα μαθητή, συγκρίνει skill sequences με PathTree. Βρίσκει closest path + divergence_step. Arithmetic check μόνο στο τελικό αποτέλεσμα. | Skill-based recognition + sequence matching. Αναλυτικά: §8.2 |
| **LLM Ingestion Engine** | Σκανάρει εκφώνηση + σχέδια → ExerciseContext. Εξάγει givens (άμεσα + κρυμμένα), conditions, context_type, sub_questions, dependencies, diagram_data, domain_hints. Τρέχει **μία φορά** κατά exercise creation. | LLM (multimodal) + SymPy validation. Αναλυτικά: §7.6-7.10 |
| **Student Input Parser** | OCR φωτο → LaTeX → split σε βήματα → skill recognition ανά βήμα. Τρέχει **ανά υποβολή μαθητή** (online). | Mathpix (OCR) + Hybrid recognition (§7.11) |

### 7.2 Subject Domain Interface (Shared Kernel)

Κάθε subject domain υλοποιεί αυτό το interface. Τα engines καλούν μόνο αυτό.

| Μέθοδος | Επιστροφή |
|---------|-----------|
| `discover_paths(exercise_context)` | `PathTree` — όλα τα valid paths |
| `match_against_tree(student_steps, path_tree)` | `MatchResult` — closest path + divergence |
| `verify_path(path)` | `bool` — αν ένα path είναι valid |
| `is_equivalent(expr_a, expr_b)` | `bool` — ισοδυναμία εκφράσεων |

> `parse_statement` δεν ανήκει εδώ — ανήκει στο **LLM Ingestion Engine** (§7.6). Το Subject Domain είναι deterministic/stateless, δεν καλεί LLM.

### 7.3 DomainRegistry

Routing layer — αποφασίζει ποιο domain βάσει `subject_code`.

| Φάση | Routing |
|------|---------|
| MVP Prototype | `"physics"` → `PhysicsDomain()`, `"math"` → `MathDomain()` (Α' Λυκείου) |
| MVP Full | Επέκταση Β' + Γ' Λυκείου (ίδια domains, περισσότερα SkillRules) |
| Φάση 3 | `"chemistry"` → `ChemistryDomain()` |
| Pattern | Strategy Pattern — engine = context, domain = strategy |

### 7.4 Physics Domain

| Στοιχείο | Περιγραφή |
|----------|-----------|
| **Skill Taxonomy** | Ιεραρχία: `physics.kinematics.v_squared`, `physics.dynamics.newtons_second_law` κτλ |
| **SkillRules** | Κλειστό σύνολο τύπων κινηματικής, δυναμικής, ενέργειας. Code-driven. |
| **Applicability** | `context_type` (από ExerciseContext) φιλτράρει relevant skills κατά ~90%. `conditions` αποκλείουν inapplicable skills. Available quantities στο state ορίζουν ποια rules εφαρμόζονται. |
| **Validity Check** | Αριθμητικό: βάζεις inputs στον τύπο, ελέγχεις output |
| **Πεδίο εφαρμογής** | MVP Prototype: Φυσική Α' Λυκείου (κινηματική, βασική δυναμική). MVP Full: Β' + Γ' Λυκείου (ενέργεια, κύματα, ηλεκτρισμός κτλ) |

### 7.5 Math Domain

| Στοιχείο | Περιγραφή |
|----------|-----------|
| **Skill Taxonomy** | Ιεραρχία: `math.calculus.limits.lhopital`, `math.algebra.factoring` κτλ |
| **SymPy Core** | Expression AST, simplification, symbolic solving, equivalence checking |
| **Applicability** | Expression pattern matching μέσω SymPy (structural patterns, όχι text keywords) |
| **Validity Check** | `sympy.simplify(before - after) == 0` ή domain-specific verification |
| **Πεδίο εφαρμογής** | MVP Prototype: Μαθηματικά Α' Λυκείου (εξισώσεις, ανισώσεις, βασική άλγεβρα). MVP Full: Β' + Γ' Λυκείου (Γενικής + Προσανατολισμού — ανάλυση, ολοκληρώματα κτλ) |

### 7.6 LLM Ingestion Engine — Αναλυτική Περιγραφή

Το LLM Ingestion Engine είναι ο **"μεταφραστής"** μεταξύ ανθρώπινης γλώσσας και του deterministic Path Discovery Engine. Τρέχει **μία φορά** κατά το ingestion κάθε άσκησης. Χωρίς αυτό, το Path Discovery θα έπρεπε να καταλάβει ελληνικά, να δει σχέδια, να βρει κρυμμένα δεδομένα — πράγματα που μόνο ένα LLM μπορεί να κάνει.

#### Αλυσίδα Επεξεργασίας

```
LLM Ingestion (κατανοεί εκφώνηση)
  → ExerciseContext (structured data)
    → Path Discovery (εφαρμόζει skills, βρίσκει paths)
      → Stored Paths
        → Matching Engine (συγκρίνει με μαθητή)
```

#### Τι Κάνει και Τι ΔΕΝ Κάνει

| Το LLM Κάνει | Το LLM Δεν Κάνει |
|---|---|
| Κατανοεί φυσική γλώσσα και εικόνες | Δεν λύνει την άσκηση |
| Εξάγει δεδομένα, ζητούμενα, συνθήκες | Δεν βρίσκει paths |
| Αναγνωρίζει σχέδια και γεωμετρίες | Δεν βαθμολογεί μαθητές |
| Δίνει context και hints για prioritization | Δεν κάνει symbolic math |
| Χωρίζει ερωτήματα και dependencies | Δεν αποθηκεύει ή συγκρίνει δεδομένα |

### 7.7 LLM στη Φυσική Λυκείου

Στη φυσική, το LLM είναι ιδιαίτερα πολύτιμο γιατί οι εκφωνήσεις περιέχουν πολλά "κρυμμένα" δεδομένα που ένα deterministic σύστημα δεν μπορεί να εξάγει.

#### Εξαγωγή Δεδομένων (Givens Extraction)

**Άμεσα Δεδομένα**: Αριθμητικές τιμές που αναφέρονται ρητά.
Παράδειγμα: "σώμα μάζας 2kg εκτοξεύεται με ταχύτητα 10m/s" → `{m: 2 kg, v₀: 10 m/s}`

**Κρυμμένα Δεδομένα (Implicit Givens)** — Το πιο κρίσιμο. Πολλά δεδομένα δεν αναφέρονται αριθμητικά αλλά μέσω φράσεων:

| Φράση στην Εκφώνηση | Κρυμμένο Δεδομένο | Τιμή |
|---|---|---|
| "ξεκινά από ηρεμία" | v₀ | 0 m/s |
| "λείο επίπεδο" | μ (friction coefficient) | 0 |
| "σταματά" / "ακινητοποιείται" | v_final | 0 m/s |
| "στο μέγιστο ύψος" | vy | 0 m/s |
| "ελαστική κρούση" | e (restitution) | 1 |
| "πλήρως ανελαστική" | e (restitution) | 0 |
| "αμελούμε την αντίσταση του αέρα" | F_air | 0 |
| "ελεύθερη πτώση" | a, v₀x | g = 10 m/s², v₀x = 0 |
| "g = 10 m/s²" (ή απουσία τιμής) | g | 10 m/s² (default Πανελλήνιες) |

#### Αναγνώριση Σχεδίων (Diagram Recognition)

Το LLM βλέπει το σχέδιο της άσκησης (multimodal input) και εξάγει:
- **Γεωμετρικές σχέσεις**: γωνίες, αποστάσεις, αναλογίες από το σχήμα
- **Δυνάμεις**: αναγνωρίζει βέλη δυνάμεων, διευθύνσεις, σημεία εφαρμογής
- **Τοπολογία**: κεκλιμένο επίπεδο, τροχαλία, ελατήριο, εκκρεμές, κύκλωμα
- **Συνδέσεις**: ποια σώματα συνδέονται με νήματα, ράβδους, ελατήρια

> Κρίσιμο: αυτό είναι κάτι που ένα deterministic σύστημα δεν μπορεί να κάνει. Μόνο ένα multimodal LLM μπορεί να "δει" ένα σχέδιο και να εξάγει δομημένες πληροφορίες.

#### Physical Context Identification

Το LLM αναγνωρίζει σε ποιο φυσικό πλαίσιο ανήκει η άσκηση. Αυτό καθορίζει ποιο σύνολο skills είναι relevant:

| Context Type | Relevant Skills | Keywords-Triggers |
|---|---|---|
| kinematics_1d | v=u+at, s=ut+½at², v²=u²+2as | ευθύγραμμη, επιτάχυνση, ταχύτητα |
| projectile_motion | 2D κινηματική, τριγωνομετρία | βολή, υπό γωνία, οριζόντια, βεληνεκές |
| newton_laws | F=ma, δυνάμεις, τριβή | δύναμη, κεκλιμένο, τριβή, νήμα |
| energy | K=½mv², U=mgh, W=Fd, ΔΕΜ | ενέργεια, έργο, διατήρηση, ύψος |
| momentum | p=mv, ωρμή, κρούσεις | κρούση, ωρμή, συγκολλώνται |
| oscillation | x=A·sin(ωt), T=2π/ω, ΑΑΤ | ταλάντωση, ελατήριο, περίοδος |
| circular_motion | a_c=v²/r, F_c=mv²/r, ω=v/r | κυκλική, κεντρομόλος, στροφές |
| waves | v=λf, στάσιμα, ηχητικά | κύμα, συχνότητα, μήκος κύματος |
| electricity | V=IR, P=VI, κυκλώματα | ρεύμα, τάση, αντίσταση, Kirchhoff |

> Context type μειώνει τα applicable skills κατά 90%+ — δραστικά μικρότερο search space για το Path Discovery.

#### Implicit Conditions

Συνθήκες που αλλάζουν τα applicable skills:
- "Αμελούμε την αντίσταση του αέρα" → αφαιρεί air resistance skills
- "Ελαστική κρούση" → ενεργοποιεί διατήρηση KE + διατήρηση ορμής
- "Αδιαβατική μεταβολή" → Q=0, απενεργοποιεί heat transfer skills
- "Σταθερή ταχύτητα" → a=0, ΣF=0

> Χωρίς αυτές τις συνθήκες, το Path Discovery θα εξερευνούσε paths που δεν ισχύουν στη συγκεκριμένη άσκηση.

#### Ερωτήματα & Dependencies (Πανελλήνιες)

Σε θέματα Πανελληνίων (α, β, γ, δ), το LLM:
1. Χωρίζει κάθε ερώτημα σε ξεχωριστό `sub_question` με δικό του ζητούμενο
2. Αναγνωρίζει dependencies: "χρησιμοποιώντας το αποτέλεσμα του α" → β εξαρτάται από α
3. Ορίζει σειρά εκτέλεσης: πρώτα λύνει το α, τα αποτελέσματα γίνονται givens για το β

Παράδειγμα:
```
α) Βρες την ταχύτητα στο έδαφος.
β) Βρες τον χρόνο πτώσης.
γ) Βρες την απόσταση από τη βάση.

LLM output: {"β": ["α"], "γ": ["β"]}
```

> Αυτό λύνει πλήρως το πρόβλημα του chain discovery σε panellinies θέματα.

#### Domain Hints για Prioritization

Το LLM προτείνει πιθανές μεθόδους — **όχι hard constraints**, το Path Discovery εξερευνά όλα τα paths.

Παράδειγμα: άσκηση με ύψος και ταχύτητα → hint: `["energy_method", "kinematics"]`. Το Path Discovery βρίσκει και τα δύο, αλλά ξέρει ότι `energy_method` είναι pedagogically recommended.

### 7.8 LLM στα Μαθηματικά Λυκείου

Στα μαθηματικά, το LLM έχει διαφορετικό ρόλο. Δεν δίνει αριθμητικά δεδομένα αλλά δομημένες εκφράσεις και classification.

#### Expression Parsing

Μετατρέπει ελληνική φυσική γλώσσα σε μαθηματικές εκφράσεις (SymPy-ready):

| Εκφώνηση (Ελληνικά) | LLM Output (SymPy-ready) |
|---|---|
| "βρείτε το όριο του ημχ/χ καθώς χ→ 0" | `lim(x→0) sin(x)/x` |
| "να παραγωγίσετε την f(x) = 3x² + 2x - 1" | `diff(3*x**2 + 2*x - 1, x)` |
| "να υπολογίσετε το ολοκλήρωμα ∫(0,π) ημχ dx" | `integrate(sin(x), (x, 0, pi))` |
| "δείξτε ότι f(χ) ≥ 0 για κάθε x ∈ ℝ" | `prove: f(x) >= 0, domain: Reals` |
| "να λύσετε την x² - 5x + 6 = 0" | `solve(x**2 - 5*x + 6, x)` |

> Απαραίτητο: οι εκφωνήσεις Πανελληνίων είναι σε ελληνικά με μαθηματική ορολογία. Μόνο LLM μετατρέπει αξιόπιστα φυσική γλώσσα σε formal expressions.

#### Problem Type Classification

| Problem Type | Χαρακτηριστικά Motifs | Applicable Skill Groups |
|---|---|---|
| function_study | μονοτονία → ακρότατα → κυρτότητα | diff, solve, sign_analysis |
| limit_computation | υπολογισμός ορίου | lhopital, factoring, basic_limits, taylor |
| equation_solving | επίλυση εξίσωσης/ανίσωσης | factoring, quadratic, substitution |
| integral_computation | υπολογισμός ολοκληρώματος | substitution, parts, partial_fractions |
| proof_inequality | απόδειξη ανισότητας | MVT, monotonicity, extrema |
| continuity_proof | δείξε συνέχεια/παραγωγισιμότητα | limits, piecewise_analysis |
| sequence_series | ακολουθίες, σειρές | recursive, arithmetic, geometric, induction |

#### Expression Domain Identification

Ο τύπος κάθε έκφρασης καθορίζει ποια skills μπορούν να εφαρμοστούν:
- **Πολυωνυμική**: x² - 5x + 6 → factoring, quadratic formula, completing_square
- **Τριγωνομετρική**: sin²(x) + cos(x) → trig_identities, substitution
- **Εκθετική**: eˣ - 1 → exp_properties, ln_conversion
- **Λογαριθμική**: ln(x²+1) → log_properties, chain_rule
- **Σύνθετη**: e^(sin(x)) → chain_rule, composition_analysis

> Διαφορά από φυσική: στη φυσική, το LLM δίνει σχεδόν όλα τα inputs. Στα μαθηματικά, δίνει αρχικά inputs αλλά η πορεία εξαρτάται από expression analysis σε κάθε βήμα — αυτό είναι δουλειά SymPy, όχι LLM.

#### Structural Hints

Το LLM αναγνωρίζει structural patterns που το SymPy δεν βλέπει εύκολα:
- "Δείξτε ότι f(x) > 0" → hint: "find_extrema_then_prove"
- "Μελέτη f" → standard motif: πεδίο ορισμού → όρια → παράγωγος → μονοτονία → ακρότατα → γραφική
- Σύνθετη δομή "τετραγωνική ως προς sin(x)" → hint: "substitution t = sin(x)"

### 7.9 Σύγκριση: LLM Αξία σε Φυσική vs Μαθηματικά

| Συνεισφορά LLM | Φυσική | Μαθηματικά |
|---|---|---|
| Εξαγωγή δεδομένων | Κρίσιμη. Αριθμητικές τιμές + κρυμμένα δεδομένα. | Απαραίτητη. Parsing ελληνικών σε SymPy. |
| Σχέδια | Πολύ σημαντική. Γεωμετρίες, δυνάμεις, τοπολογία. | Μικρότερη αξία. Κυρίως γραφικές παραστάσεις. |
| Context type | Καθοριστική. Μειώνει skills κατά 90%+. | Χρήσιμη. Ορίζει motif αλλά όχι επαρκής για filtering. |
| Conditions | Κρίσιμες. Αλλάζουν τα applicable skills. | Λιγότερες. Κυρίως πεδίο ορισμού, συνθήκες συνέχειας. |
| Sub-questions | Συχνές. Πολλά ερωτήματα με dependencies. | Συχνές. Συνήθως ακολουθούν motif. |
| Domain hints | Prioritization. Ποιο path είναι standard. | Structural hints. Substitution ideas, motif αναγνώριση. |
| Συνολική αξία | Πολύ υψηλή. Παρέχει σχεδόν όλα τα inputs. | Υψηλή. Παρέχει αρχικά inputs + structural hints. |

### 7.10 Πλήρες Pipeline ανά Μάθημα

#### Φυσική Pipeline
```
1. Εκφώνηση + σχέδιο → LLM Ingestion
2. LLM εξάγει: givens (άμεσα + κρυμμένα), unknowns, conditions,
   context_type, sub_questions, dependencies, diagram_data, domain_hints
3. ExerciseContext → PhysicsDomain.discover_paths()
4. PhysicsDomain χρησιμοποιεί:
   - context_type → φιλτράρει relevant skills
   - conditions → αποκλείει inapplicable skills
   - givens → initial state
5. Path Discovery τρέχει offline → αποθηκεύονται valid paths
6. domain_hints ορίζουν ποιο path = primary (pedagogically recommended)
```

#### Μαθηματικά Pipeline
```
1. Εκφώνηση → LLM Ingestion
2. LLM εξάγει: SymPy expressions, problem_type, expression_domain,
   sub_questions, dependencies, structural_hints
3. ExerciseContext → MathDomain.discover_paths()
4. MathDomain χρησιμοποιεί:
   - expression_domain → initial skill filtering
   - SymPy structural analysis σε κάθε βήμα → applicable skills
5. Path Discovery τρέχει offline → αποθηκεύονται valid paths
6. structural_hints + problem_type ορίζουν primary path
```

### 7.11 Student Input Parser — Hybrid Recognition Pipeline

Το Student Input Parser τρέχει **ανά υποβολή μαθητή** (online). Χρησιμοποιεί hybrid approach: rule-based πρώτα, AI fallback μόνο όπου χρειάζεται.

#### Pipeline

```
1. Mathpix: φωτογραφία → LaTeX (σχεδόν εγγυημένο, 95%+ accuracy)
2. Rule-based splitter: LaTeX → βήματα (split σε newlines, "άρα", "→", "⇒" κτλ)
3. Rule-based recognizer: κάθε βήμα → skill_code (regex/pattern matching)
4. AI fallback: ΜΟΝΟ αν ο recognizer δεν αναγνωρίσει → Claude API
```

#### Rule-Based Skill Recognition

Κάθε skill έχει σύνολο γνωστών patterns + synonyms:

```
"ΣF" ή "Σ F" ή "ΣFx"        → newton_second_law
"v² = v₀²" ή "v^2 = v_0^2"  → kinematics_v_squared
"½mv²" ή "K =" ή "KE ="     → kinetic_energy
"W = F" ή "W = Fd"           → work_definition
"mgh" ή "U = " ή "Ep ="     → potential_energy
"p = mv" ή "Δp ="            → momentum
"Fx = F·cos" ή "Fy = F·sin"  → force_decomposition
```

Η ομάδα (φοιτητές θεωρητικής φυσικής) γράφει exhaustive patterns ανά skill. Finite set — η φυσική λυκείου έχει περιορισμένους τύπους.

#### AI Fallback

Ενεργοποιείται ΜΟΝΟ όταν ο rule-based recognizer δεν βρει match. Claude API παίρνει το LaTeX βήμα και επιστρέφει structured output:

```json
{ "skill_code": "kinematics_velocity", "confidence": 0.95 }
```

#### Γιατί Hybrid > Pure AI

| | Rule-based | AI-only | Hybrid |
|---|---|---|---|
| Ταχύτητα | Instant | 200-500ms API call | ~90% instant |
| Κόστος | Δωρεάν | API cost ανά submission | ~90% δωρεάν |
| Determinism | 100% | Μπορεί να hallucinate | 90% deterministic |
| Accuracy | ~85-90% (known patterns) | ~95% (αλλά inconsistent) | ~95% (consistent) |
| Βελτίωση | Προσθέτεις patterns | Fine-tuning / prompt | Κάθε AI fallback → νέο pattern |

#### Continuous Improvement Loop

```
1. AI fallback πιάνει κάτι που ο rule-based δεν αναγνώρισε
2. Καταγράφεται: ποιο pattern ήταν, ποιο skill αντιστοιχεί
3. Η ομάδα προσθέτει νέο regex pattern
4. Επόμενη φορά τρέχει rule-based, χωρίς AI
5. Σταδιακά το AI fallback rate πέφτει → στόχος: <5%
```

> Μετρήστε live το AI fallback rate. Αν πέσει κάτω από 5%, μπορείτε να αφαιρέσετε τελείως το AI fallback και να κρατήσετε pure rule-based.

---

## 8. Path Discovery Algorithm

### 8.1 Pseudocode

```python
def discover_paths(exercise_context):
    initial_state = exercise_context.givens
    goal = exercise_context.unknowns[0]      # ή ανά sub_question
    conditions = exercise_context.conditions  # φιλτράρει skills
    context_type = exercise_context.context_type  # μειώνει search space

    # Context type + conditions μειώνουν applicable skills κατά ~90%
    all_rules = get_rules_for_context(context_type)
    applicable_rules = filter_by_conditions(all_rules, conditions)

    queue = [(initial_state, [])]
    valid_paths = []

    while queue:
        state, steps = queue.pop()

        if goal_reachable(state, goal):
            valid_paths.append(steps)
            continue

        if len(steps) >= MAX_DEPTH:
            continue

        for rule in get_applicable_rules(state, applicable_rules):
            new_state = rule.apply(state)

            if has_cycle(new_state, steps):
                continue

            queue.append((new_state, steps + [rule]))

    # domain_hints ορίζουν ποιο path = educationally optimal
    mark_optimal(valid_paths, exercise_context.domain_hints)

    return PathTree(valid_paths)
```

### 8.2 Matching Algorithm — Skill-Based Approach

Το matching γίνεται **αναγνωρίζοντας ποιο skill χρησιμοποιήθηκε σε κάθε βήμα**, όχι symbolic comparison. Αυτό είναι ταυτόχρονα πιο εύκολο ΚΑΙ πιο ποιοτικό, γιατί μετράει αυτό που πραγματικά μετράει: **ξέρει ο μαθητής τη μέθοδο ή όχι**.

#### Αναγνώριση Skills

```
Βλέπεις ΣF = ma           → skill: newton_second_law
Βλέπεις Fx = F·cosθ       → skill: force_decomposition_x
Βλέπεις v = v₀ + at       → skill: kinematics_velocity
Βλέπεις K = ½mv²          → skill: kinetic_energy
Βλέπεις W = F·d·cosθ      → skill: work_definition
```

Η αναγνώριση γίνεται μέσω pattern recognition (regex/keyword-based). Κάθε skill έχει σύνολο γνωστών patterns + synonyms (π.χ. `s`, `d`, `Δx` για μετατόπιση).

#### Αλγόριθμος

```python
def match_against_tree(student_steps, path_tree):
    # 1. Αναγνώριση skill_code ανά βήμα μαθητή
    student_skills = [recognize_skill(step) for step in student_steps]

    best_match = None
    best_score = -1

    for path in path_tree.paths:
        # 2. Σύγκριση skill sequences (όχι symbolic math)
        score, divergence = compare_skill_sequences(
            student_skills, path.skill_sequence
        )
        if score > best_score:
            best_match = path
            best_score = score
            best_divergence = divergence

    # 3. Αριθμητικός έλεγχος τελικού αποτελέσματος (απλή σύγκριση)
    answer_correct = is_answer_correct(student_answer, correct_answer)

    if answer_correct and best_match is None:
        zone = "correct_unknown"
    elif answer_correct:
        zone = "known_path"
    else:
        zone = "wrong"

    return MatchResult(
        matched_path_id=best_match.path_id if best_match else None,
        evaluation_zone=zone,
        divergence_step=best_divergence,
        score=best_score
    )
```

#### Γιατί Skill-Based > Symbolic Comparison

1. **Μετράει μέθοδο, όχι σύνταξη** — "ξέρει ο μαθητής τον 2ο νόμο;" αντί "ταιριάζει η έκφραση symbolically;"
2. **Feedback σωστού επιπέδου** — "δεν έκανες ανάλυση δυνάμεων" αντί "η έκφρασή σου δεν ταιριάζει"
3. **BKT πιο ακριβές** — ξέρεις ότι εφαρμόστηκε σωστά `newton_second_law`, δεν ταίριαξε απλά ένα βήμα
4. **Πολύ πιο απλό implementation** — string/sequence matching αντί symbolic algebra
5. **Ανθεκτικό σε notation** — `v = v₀ + at` και `a = (v-v₀)/t` αναγνωρίζονται ως ίδιο skill

> Ο μόνος symbolic check γίνεται στο **τελικό αποτέλεσμα** — απλή αριθμητική σύγκριση. Προωθούμε επίσης "καλή γραφή" ασκήσεων (π.χ. "γράψε πάντα ΣF = ... πριν αντικαταστήσεις") για ακόμα πιο αξιόπιστη αναγνώριση.

---

## 9. Λογική Εξατομίκευσης

### 9.1 BKT Engine

Ενημερώνει skill mastery μετά από κάθε attempt — **ανά βήμα, ΟΧΙ ανά άσκηση**.

| Παράμετρος | Τιμή |
|---|---|
| `initial_knowledge` | 0.25 |
| `learn` | 0.20 |
| `guess` | 0.20 |
| `slip` | 0.10 |
| `mastery_threshold` | 0.80 |

```
BKT update ΑΝΑ ΒΗΜΑ:
  - Steps πριν divergence_step → observed_correct = true
  - Step στο divergence_step → observed_correct = false
  - Steps μετά → δεν αξιολογούνται (δεν φτάσαμε εκεί)
```

### 9.2 Recommendations (Study Net)

```python
# Skills από ΟΛΑ τα paths — μια άσκηση καλύπτει πολλά skills
all_skills = set()
for path in exercise.path_tree.paths:
    all_skills.update(path.skill_sequence)

weak_skills = [s for s in all_skills if mastery(s) < threshold]
priority_score = len(weak_skills) / len(all_skills)
```

- **MVP**: priority_score βάσει PathTree skills. Απλό αλλά λειτουργικό.
- **Φάση 2**: Difficulty matching, recency, diversity across chapters, prerequisite chains.

### 9.3 SkillComments

`target_student_id = null` → global comment για όλους.
`target_student_id = X` AND `mastery(skill_code) < mastery_threshold` → εμφανίζεται μόνο στον X.

Εμφανίζονται σε ΟΠΟΙΟΔΗΠΟΤΕ path περιέχει το αντίστοιχο skill.

### 9.4 Hints System

Τα hints είναι **SkillHints** — δεμένα σε skill_code, στοχευμένα στο ακριβές σημείο λάθους.

```
Μαθητής υποβάλλει (pure attempt)
→ Matching Engine βρίσκει divergence_step
→ divergence_step.skill_code = "physics.kinematics.v_squared"
→ Σύστημα βρίσκει SkillHint για αυτό το skill_code
→ Εμφανίζει hint (level: nudge → guide → reveal)
→ Μαθητής ξαναπροσπαθεί (with_hints attempt)
```

Hint levels:
- **nudge**: Υπόδειξη κατεύθυνσης ("Σκέψου ποιον τύπο δεν χρειάζεται χρόνο")
- **guide**: Πιο συγκεκριμένη βοήθεια ("Δοκίμασε τον τύπο v² = v₀² + 2as")
- **reveal**: Σχεδόν αποκάλυψη ("Αντικατέστησε v=0, v₀=20, a=-10 στον v² = v₀² + 2as")

### 9.5 AI Q&A Βοηθός

- **Scope**: Q&A chatbot που εξηγεί τη λύση. ΔΕΝ λύνει, ΔΕΝ βαθμολογεί.
- **Context**: Closest matching path + student_steps + divergence_step + εναλλακτικά paths + skill profile μαθητή
- **Trigger**: Ο μαθητής το καλεί εθελοντικά μετά από attempt

> Ο AI μπορεί να πει: "Στο βήμα 3 εφάρμοσες v=v₀+at αλλά δεν ήξερες τον χρόνο. Θα μπορούσες να χρησιμοποιήσεις v²=v₀²+2as που δεν χρειάζεται χρόνο."

---

## 10. Use Cases ανά Role

### 10.1 Admin

- Δημιουργία / ρύθμιση tenant
- Upsert membership (καθηγητής, μαθητής, γονέας, independent_teacher)
- Δημιουργία course και ανάθεση καθηγητή
- Εγγραφή μαθητών σε course
- Ανέβασμα θεωρίας και ανακοινώσεων (για όλα τα τμήματα)
- Προβολή admin stats — συνολική πρόοδος φροντιστηρίου

### 10.2 Teacher / Independent Teacher

- Δημιουργία exercise (εκφώνηση + σωστή απάντηση + δεδομένα/ζητούμενο)
- PathTree auto-generated → teacher reviews paths, μαρκάρει "educationally optimal"
- Γράφει SkillComments (μία φορά ανά skill — reusable σε όλες τις ασκήσεις)
- Γράφει SkillHints (μία φορά ανά skill — reusable)
- Ανάθεση platform ή tenant exercise σε μαθητή ή τμήμα
- Έλεγχος visibility λύσεων ανά assignment
- Δημιουργία διαγωνίσματος (grouped assignments με deadline)
- Αποστολή σετ ασκήσεων που το σύστημα προτείνει ανά μαθητή
- Προβολή analytics τάξης — BKT mastery per skill per student
- Προβολή προσπαθειών μαθητών: pure attempt + attempt με hints + evaluation_zone + divergence
- Δημιουργία announcement και document για course
- **Independent Teacher επιπλέον**: δημιουργία τμημάτων, manage μαθητών (admin δικαιώματα)

### 10.3 Student (Tenant)

- Εγγραφή σε course
- Προβολή homework dashboard — ανατεθείσες ασκήσεις με deadline
- Λύση άσκησης: open / math keyboard / φωτογραφία / multiple choice / σ-λ
- Υποβολή: τελική ή με hints
- Άμεση πρόσβαση σε: closest matching path + educationally optimal path + SkillComments
- Ερώτηση στον AI βοηθό (Q&A context-aware με divergence info)
- Προβολή προσωπικής προόδου και skill vector
- Πρόσβαση στο Study Net (recommended exercises κτλπ)

### 10.4 Student (Platform — Study Net)

- Δηλώνει κεφάλαια/υποκεφάλαια που θέλει να εξασκηθεί
- ΔΕΝ επιλέγει ασκήσεις — το σύστημα τις πετά βάσει skill profile (path-aware recommendations)
- Μόλις ανεβαίνει προσπάθεια: αξιολόγηση + closest path + optimal path + SkillComments αυτόματα
- Πρόσβαση σε θεωρία, analytics, mobile app
- Προτεινόμενα κεφάλαια επανάληψης
- Προτεινόμενα σετ ασκήσεων και διαγωνίσματα (σε μορφή προσομοίωσης ή όχι)

> Ο platform student δεν βλέπει ποτέ tenant περιβάλλον. Δεν έχει καθηγητή.

### 10.5 Parent

- Προβολή προόδου παιδιού (read-only)
- Προβολή πρόσφατης δραστηριότητας
- Λήψη ανακοινώσεων από φροντιστήριο / καθηγητή
- Ειδοποιήσεις για ολοκλήρωση assignments

---

## 11. Τεχνική Αρχιτεκτονική

### 11.1 Layers

| Layer | Περιεχόμενο | Κανόνες |
|---|---|---|
| **Domain** | Aggregates, Value Objects, Domain Events, Repository interfaces, Engine interfaces | Μόνο Python stdlib. Μηδέν FastAPI/ORM/HTTP. |
| **Application** | Use Cases (1 αρχείο = 1 use case), ApplicationService facade | Depends only on Domain interfaces |
| **Infrastructure** | SQLAlchemy, StateStore, TelemetryStore, S3 adapter, AI adapter, SymPy adapters | Implements domain repository interfaces |
| **Interfaces** | FastAPI routes, Pydantic schemas, JWT auth | Calls Application layer only |

### 11.2 State Management

- **Structural state**: SQLite (dev) → PostgreSQL (production)
- **Telemetry**: SQLite (dev) → PostgreSQL (production)
- **File storage**: MinIO (dev) → S3 / Cloudflare R2 (production)
- **PathTree storage**: DB (JSON fields for state) + optional file cache

> Κρίσιμο: progress και skill_mastery φορτώνονται από DB στο boot. Δεν χάνονται στο restart.

### 11.3 API Design

- REST: `/auth`, `/student`, `/teacher`, `/admin`, `/parent`
- JWT Bearer — claims: `sub` (user_id), `tenant_id`, `role`
- Pagination σε όλα τα list endpoints
- Errors: 401, 403, 404, 422

### 11.4 Tech Stack

| Component | Technology |
|---|---|
| Backend | Python + FastAPI |
| Physics/Math Engine | SymPy |
| AI | Claude API (claude-sonnet) — LLM Ingestion Engine + AI Q&A + Student Input Parser fallback |
| OCR | Mathpix API — φωτογραφία → LaTeX |
| Skill Recognition | Hybrid: rule-based (regex/patterns) + AI fallback (§7.11) |
| ORM | SQLAlchemy |
| Frontend | Next.js 14+ (App Router) + Tailwind CSS |
| Math Rendering | KaTeX ή MathJax |
| State Management | React Query + Zustand |
| Mobile | React Native ή PWA (Φάση 4) |

---

## 12. Teacher Workflow

### Παλιό workflow
```
1. Γράφει exercise (εκφώνηση)
2. Γράφει solution(s) (πλήρεις λύσεις βήμα-βήμα)
3. Γράφει steps ανά solution
4. Μαπάρει skills ανά step
5. Γράφει StepComments
6. Γράφει hints
```

### Νέο workflow
```
1. Γράφει exercise (εκφώνηση + σωστή απάντηση + δεδομένα/ζητούμενο)
2. PathTree auto-generated (offline)
3. OPTIONAL: review paths, μαρκάρει "educationally optimal"
4. Γράφει SkillComments (μία φορά ανά skill — reusable σε ΟΛΕΣ τις ασκήσεις)
5. Γράφει SkillHints (μία φορά ανά skill — reusable)
```

> Ο καθηγητής ξοδεύει χρόνο σε SkillComments/SkillHints που ωφελούν ΟΛΕΣ τις ασκήσεις, αντί να γράφει repetitive comments ανά step ανά solution.

---

## 13. Σχέδιο Υλοποίησης

### Φάση 0 — Path Discovery Prototype (Μαθηματικά + Φυσική Α' Λυκείου)

Το πιο αβέβαιο κομμάτι — πρέπει να λυθεί πρώτα. Δύο μαθήματα ταυτόχρονα για να τεστάρουμε engines σε διαφορετικά domains.

**Φυσική Α' Λυκείου:**
- 5-10 ασκήσεις κινηματικής (ευθύγραμμη ομαλή, ομαλά επιταχυνόμενη)
- Κωδικοποίηση 10-15 SkillRules για βασικούς τύπους κινηματικής
- Path discovery algorithm (BFS/DFS tree search)

**Μαθηματικά Α' Λυκείου:**
- 5-10 ασκήσεις (εξισώσεις, ανισώσεις, βασική άλγεβρα)
- Κωδικοποίηση 10-15 SkillRules μέσω SymPy
- Expression parsing (ελληνικά → SymPy) μέσω LLM

**Testing (και τα δύο):**
- Verification: τρέξε τον αλγόριθμο, δες αν βρίσκει τα paths που ξέρεις
- Matching: δοκίμασε 2-3 student solutions (σωστές + λάθος) — skill-based recognition
- LLM Ingestion: δοκίμασε ExerciseContext extraction σε πραγματικές εκφωνήσεις
- Αν δουλεύουν → proceed. Αν όχι → ξέρουμε πού εστιάζουμε.

### Φάση 1 — Domain Foundation

- Shared Kernel: base classes, interfaces, domain events
- Identity & Access Domain
- Organization Domain: Tenant, Course, Membership (+ independent_teacher)
- Curriculum Domain: skill taxonomy Φυσικής + Μαθηματικών Α' Λυκείου
- Physics Domain: SkillRules, applicability checks
- Math Domain: SkillRules μέσω SymPy, expression analysis
- Path Discovery Domain: PathTree, Path, PathStep aggregates
- LLM Ingestion: ExerciseContext extraction pipeline
- Unit tests για aggregates, discovery algorithm, και skill-based matching

### Φάση 2 — Core Backend

- Exercise Domain (με PathTree reference)
- Student Progress Domain: Attempt (matched_path_id, zone, divergence), BKT per-step
- Assignment & Delivery Domain: SkillComment, SkillHint, homework flow
- Matching Engine: skill-based recognition + sequence matching against PathTree
- Infrastructure: SQLAlchemy, StateStore, TelemetryStore (DB persistence)
- FastAPI routes: /auth, /student, /teacher, /admin

### Φάση 3 — Frontend Sprint

- Next.js setup + API client με JWT
- Auth flow: login → token → protected routes
- Student: homework dashboard, exercise view, submission flow, solution display (closest + optimal path)
- Teacher: exercise creation (εκφώνηση + απάντηση), PathTree review, SkillComment/SkillHint editor
- Study Net: recommended exercises, skill vector, progress

### Φάση 4 — Expansion + Advanced Features

- Επέκταση Φυσικής + Μαθηματικών σε Β' + Γ' Λυκείου (Γενικής + Προσανατολισμού)
- OCR pipeline: φωτογραφία → LaTeX
- Math keyboard (frontend)
- AI Q&A βοηθός
- Parent portal
- Διαγωνίσματα σε μορφή προσομοίωσης
- Notification Domain
- Mobile app (React Native ή PWA)

### Φάση 5 — Scale

- Chemistry Domain + adapters
- Billing / Payments Domain
- PostgreSQL migration

---

## 14. Value Objects

Value objects που χρησιμοποιούνται σε interfaces αλλά δεν αποθηκεύονται αυτόνομα:

### 14.1 ExerciseContext (αντικαθιστά το παλιό ExerciseState)

Output του LLM Ingestion Engine. Ζει στο Shared Kernel. Πολύ πλουσιότερο από απλό state — περιέχει όλη την πληροφορία που χρειάζεται το Path Discovery.

```python
ExerciseContext:
  # Βασικά δεδομένα
  givens: dict[str, Value]              # πχ {v₀: 20 m/s, m: 2 kg, θ: 30°}
  unknowns: list[str]                   # πχ ["h", "t_flight"]
  conditions: list[str]                 # πχ ["no_friction", "no_air_resistance"]

  # Context identification
  context_type: str                     # πχ "projectile_motion", "energy"
  subject_code: str                     # πχ "physics", "math"

  # Sub-questions (Πανελλήνιες)
  sub_questions: list[SubQuestion]      # πχ [{id: "α", asks: "h_max"}, {id: "β", asks: "t"}]
  dependencies: dict[str, list[str]]    # πχ {"β": ["α"], "γ": ["α", "β"]}

  # Multimodal
  diagram_data: DiagramContext | None   # πχ {type: "inclined_plane", angle: 30, ...}

  # Prioritization (soft, NOT hard constraints)
  domain_hints: list[str]               # πχ ["energy_method", "kinematics"]

  # Math-specific
  expressions: list[SymPyExpr] | None   # parsed SymPy expressions
  problem_type: str | None              # πχ "function_study", "equation_solving"
  expression_domain: str | None         # πχ "polynomial", "trigonometric"
  structural_hints: list[str] | None    # πχ ["substitution t=sin(x)"]
```

> Εξάγεται μία φορά κατά ingestion από το LLM Ingestion Engine. Τροφοδοτεί το Path Discovery Engine. Τα `domain_hints` και `structural_hints` είναι soft — βοηθούν στο prioritization, δεν περιορίζουν την εξερεύνηση.

### 14.2 MatchResult

```python
MatchResult:
  matched_path_id: str | None
  evaluation_zone: EvaluationZone        # known_path | correct_unknown | wrong
  divergence_step: int | None            # σε ποιο βήμα στράβωσε
  score: float                           # [0, 1]
  closest_path: Path | None              # για εμφάνιση στον μαθητή (None σε correct_unknown)
  optimal_path: Path | None              # educationally optimal, αν διαφέρει
```

> Επιστρέφεται από Matching Engine. Καταναλώνεται από Student Progress + UI.

---

## 15. Ανταγωνιστικό Πλεονέκτημα

### 15.1 Μοναδικότητα

Δεν υπάρχει κανένα αντίστοιχο σύστημα στην ελληνική αγορά Πανελληνίων. Διεθνώς, το **Carnegie Learning (MATHia)** κάνει κάτι ανάλογο αλλά για αμερικανικό curriculum. Κανένα σύστημα δεν συνδυάζει offline path discovery με self-expanding solution base.

### 15.2 Moat

Το engine δεν είναι θέμα UI ή marketing — είναι **deep domain engineering** που απαιτεί expertise σε φυσική/μαθηματικά λυκείου και μήνες δουλειάς. Δεν αντιγράφεται εύκολα. Η ομάδα (φοιτητές θεωρητικής φυσικής) έχει unfair advantage στην κωδικοποίηση domain rules.

### 15.3 Network Effect

Η self-expanding solution base δημιουργεί network effect: όσο περισσότεροι μαθητές χρησιμοποιούν το σύστημα, τόσο περισσότερα paths ανακαλύπτονται, τόσο καλύτερη γίνεται η αξιολόγηση για όλους.

---

## 16. PathTree Storage — Βελτιστοποίηση DAG

Paths που μοιράζονται κοινά αρχικά βήματα αποθηκεύονται ως **branches ενός DAG**, όχι ως ξεχωριστές ακολουθίες. Αυτό μειώνει αποθηκευτικό χώρο και επιταχύνει το matching.

```
Παράδειγμα — 3 paths με κοινό πρώτο βήμα:

         [Step 1: v=v₀+at]
              /        \
   [Step 2a: s=v₀t+½at²]   [Step 2b: s=(v+v₀)/2 * t]
         |                        |
      GOAL: s                  GOAL: s

Αντί 2 ξεχωριστά paths × 2 steps = 4 steps stored,
αποθηκεύονται 3 steps (step 1 shared).
```

> Η υλοποίηση γίνεται με shared PathStep references. Κάθε PathStep μπορεί να ανήκει σε πολλαπλά Paths. Σε DB, αυτό γίνεται many-to-many table (path_id, path_step_id, order).

---

## 17. Student-Submitted Paths — Review Flow

Όταν ένας μαθητής υποβάλλει σωστό αποτέλεσμα με άγνωστο path:

```
1. Verification (αυτόματο, αστραπιαίο)
   → Κάθε βήμα ελέγχεται μαθηματικά/φυσικά
   → Αν ΟΛΟΣ ο αλγόριθμος valid → αποθηκεύεται

2. Path αποθηκεύεται ως:
   source = "student"
   review_status = "auto_verified"      # mathematically checked, not teacher-reviewed
   is_educationally_optimal = false      # ΠΟΤΕ auto — μόνο teacher μπορεί

3. Teacher Review Queue
   → Teacher βλέπει student-submitted paths
   → Μπορεί να: approve (review_status="approved"), reject, ή μαρκάρει ως optimal

4. Pending review paths:
   → Χρησιμοποιούνται κανονικά για matching/grading (είναι mathematically valid)
   → ΔΕΝ εμφανίζονται ως "Προτεινόμενη Μέθοδος" μέχρι teacher review
```

> Enum **PathReviewStatus** (`auto_verified` | `approved` | `rejected`) και πεδίο `review_status` ορίζονται στο Path aggregate (§6.7) και στο Enums (§18).

---

## 18. Enums & Value Objects — Πλήρης Λίστα

| Όνομα | Τιμές |
|-------|-------|
| **Role** | `student`, `teacher`, `independent_teacher`, `admin`, `parent` |
| **ExerciseScope** | `platform`, `tenant` |
| **ExerciseType** | `open`, `multiple_choice`, `true_false`, `panellinies`, `theory` |
| **Difficulty** | `easy`, `medium`, `hard`, `olympiad` |
| **GradeCode** | `lykeio-1`, `lykeio-2`, `lykeio-3` |
| **ContentKind** | `practice`, `exam` |
| **ExamTheme** | `a`, `b`, `g`, `d` |
| **ChapterScope** | `specific`, `all` |
| **AttemptType** | `pure`, `with_hints` |
| **ProgressStatus** | `not_started`, `in_progress`, `completed` |
| **AudienceRole** | `student`, `teacher`, `admin`, `parent`, `all` |
| **CourseMemberRole** | `student`, `teacher` |
| **EvaluationZone** | `known_path`, `correct_unknown`, `wrong` |
| **PathSource** | `discovered`, `student`, `manual` |
| **PathTreeStatus** | `complete`, `partial`, `pending` |
| **HintLevel** | `nudge`, `guide`, `reveal` |
| **PathReviewStatus** | `auto_verified`, `approved`, `rejected` |

---

## 19. Entity Relationship Diagram

```
Tenant
  ├── Membership (tenant_id, user_id, role)
  ├── Course (tenant_id, subject_code, grade_code)
  │     ├── CourseMember (course_id, user_id, role)
  │     ├── Exercise (scope=tenant, course_id)
  │     │     └── PathTree (exercise_id, status)
  │     │           └── Path (path_tree_id, source, is_educationally_optimal)
  │     │                 └── PathStep (path_id, order, skill_code, input_state, output_state)
  │     ├── Assignment (course_id, student_id, exercise_id, deadline?, group_id?)
  │     ├── Document (course_id)
  │     └── Announcement (course_id?)
  └── Announcement (tenant-wide, course_id=null)

Platform Exercise (scope=platform, tenant_id=null, course_id=null)
  └── PathTree → Path → PathStep

CurriculumNode (tree)
  Subject → Grade → Chapter → SubChapter → Topic → Skill → Sub-skill

SkillComment (skill_code, author_id, target_student_id?, mastery_threshold)
SkillHint (skill_code, author_id, hint_level)
SkillVisual (skill_code, renderer, payload_ref)

Telemetry (per tenant + student)
  ├── Attempt (student_id, exercise_id, matched_path_id?, evaluation_zone, divergence_step?)
  ├── ProgressProjection (student_id, exercise_id)
  └── SkillMastery (student_id, skill_code)

LLM Ingestion Engine (offline, runs once per exercise)
  ← Raw statement (text + images/diagrams)
  → ExerciseContext (givens, unknowns, conditions, context_type,
     sub_questions, dependencies, diagram_data, domain_hints)

Path Discovery Engine (offline, stateless)
  ← ExerciseContext from LLM Ingestion
  ← SkillRules from Subject domain (PhysicsDomain / MathDomain)
  → PathTree stored in Path Discovery domain

Matching Engine (online, skill-based)
  ← student_steps from Attempt → recognize skill_code per step
  ← PathTree from Path Discovery domain → skill_sequences
  → compare skill sequences → MatchResult (matched_path_id, evaluation_zone, divergence_step)
  → arithmetic check on final answer only

DomainRegistry → routes to PhysicsDomain / MathDomain / ...
```

---

## 20. Σχόλια & Παρατηρήσεις

*\* Το MVP Prototype ξεκινά με Μαθηματικά + Φυσική Α' Λυκείου ταυτόχρονα — σκοπός: testing engines, matching, ingestion σε δύο διαφορετικά domains πριν scale. Α' Λυκείου = πιο απλή ύλη, ιδανικό για validation. Η ομάδα είναι φοιτητές θεωρητικής φυσικής 5ο έτος, οπότε η κωδικοποίηση domain rules και στα δύο μαθήματα είναι natural fit.*

*\* Τα SkillRules ζουν στον κώδικα (PhysicsDomain), ΟΧΙ στη DB. Κάθε νέος τύπος ή κανόνας απαιτεί deploy. Εναλλακτικά μπορούν να γίνουν DB-driven (admin UI για διαχείριση rules), αλλά αυτό προσθέτει πολυπλοκότητα. Πρόταση: ξεκινήστε code-driven, αν χρειαστεί μετά γίνονται DB-driven.*

*\* Η εκτίμηση "95% known paths" δεν έχει τεκμηρίωση. Εξαρτάται από: (α) πληρότητα SkillRules, (β) πολυπλοκότητα ασκήσεων, (γ) "δημιουργικότητα" μαθητών. Πρόταση: μετρήστε live και αναπροσαρμόστε.*

*\* Τα SkillComments/SkillHints reusable ανά skill είναι τεράστιο πλεονέκτημα, αλλά μπορεί να χαθούν context-specific σχόλια. Γι' αυτό υπάρχει `context_exercise_id` — αν θέλει, ο καθηγητής γράφει comment μόνο για μία άσκηση.*

*\* Το `input_state`/`output_state` ως JSON είναι flexible αλλά untyped. Σε production θέλετε typed schema ανά subject domain (πχ PhysicsState: `{quantities: {v: 20, a: -10}, relations: [...]}`) για validation.*

*\* Η self-expanding solution base δημιουργεί moderation ανάγκη. Student-submitted paths: auto-verify μαθηματικά, αλλά ΜΗΝ μαρκάρετε ως `is_educationally_optimal` χωρίς teacher review.*

*\* Η αλλαγή στο BKT (update ανά βήμα αντί ανά exercise) αυξάνει τον αριθμό updates. Σε scale μπορεί να γίνει bottleneck — batched updates ή async processing μπορεί να χρειαστούν.*

*\* Path discovery εφαρμόζεται ΜΟΝΟ σε `open` + `panellinies` exercises. Τα `multiple_choice`, `true_false`, `theory` δεν έχουν multi-step paths — κρατάνε απλό answer comparison.*

*\* Ασκήσεις `panellinies` με αλληλεξαρτώμενα υποερωτήματα (α→β→γ→δ): κάθε υποερώτημα τρέχει ξεχωριστό discovery, αλλά τα output_state του α γίνονται given_quantities του β. Αυτό λύνεται πλέον πλήρως μέσω του ExerciseContext: το LLM εξάγει `sub_questions` + `dependencies` (πχ `{"β": ["α"], "γ": ["β"]}`) και το Path Discovery τρέχει chain discovery με σειρά.*

*\* Η μετάβαση Comparison → Matching Engine δεν είναι rename. Comparison ήταν: symbolic comparison (σύγκρισε μαθηματικές εκφράσεις step-by-step). Matching είναι: skill-based recognition — αναγνωρίζει ποιο skill χρησιμοποιήθηκε σε κάθε βήμα (πχ βλέπει ΣF=ma → newton_second_law) και συγκρίνει skill sequences με τα paths στο PathTree. Πιο εύκολο ΚΑΙ πιο ποιοτικό: μετράει κατανόηση μεθόδου, όχι σύνταξη. Arithmetic check μόνο στο τελικό αποτέλεσμα.*

*\* Η difficulty μπορεί να υπολογίζεται αυτόματα από PathTree (min_steps, skill_diversity), αλλά κρατάμε teacher override option γιατί η εκπαιδευτική δυσκολία δεν είναι πάντα ίδια με την αλγοριθμική.*

*\* Η DAG αποθήκευση PathTree (shared steps μεταξύ paths) είναι βελτιστοποίηση που μπορεί να γίνει μετά. Στο MVP, flat αποθήκευση (κάθε path = ξεχωριστή ακολουθία steps) είναι αρκετή. Optimize μόνο αν τα paths γίνουν πολλά (>50 ανά άσκηση).*

*\* Τα ExerciseContext/MatchResult value objects πρέπει να οριστούν στο Shared Kernel ώστε να τα χρησιμοποιούν πολλαπλά domains χωρίς coupling. Δεν πρέπει να ζουν σε κάποιο specific domain.*

*\* Η τοποθέτηση SkillComment/SkillHint στο Assignment & Delivery domain αντί στο Curriculum domain ήταν αρχιτεκτονική επιλογή — τα comments/hints αφορούν delivery εκπαιδευτικού content, όχι τη δομή του curriculum. Αν αργότερα αποδειχθεί ότι ανήκουν καλύτερα αλλού, η μετακίνηση είναι εύκολη.*

*\* Δεν υπάρχει ακόμα σαφής ορισμός του "score" στο MatchResult. Πιθανές προσεγγίσεις: (α) ποσοστό σωστών βημάτων πριν divergence, (β) weighted score βάσει skill importance, (γ) binary σωστό/λάθος ανά ερώτημα. Χρειάζεται design decision.*

### 20.1 Ανησυχίες & Πιθανές Λύσεις

*\* **Ανησυχία: Συνδυαστικά θέματα (ενέργεια + δυνάμεις + κινηματική) μπορεί να δώσουν πολύ μεγάλο PathTree.** Λύση: max_depth (6-7 steps) + max_paths (~50) στο BFS. Αν κάποιο exotic path δεν βρεθεί, μπαίνει αργότερα μέσω student-tries (self-expanding base). Δεν χρειάζεσαι ΟΛΟΥΣ τους paths day one.*

*\* **Ανησυχία: Implicit skills — ο μαθητής κάνει 2 βήματα σε 1 γραμμή (πχ decomposition + αντικατάσταση μαζί).** Λύση: ο recognizer δέχεται merged steps — αν δύο consecutive skills γίνονται σε μία γραμμή, αναγνωρίζει και τα δύο. Δεν είναι blocker, είναι implementation detail.*

*\* **Ανησυχία: Σειρά skills — μαθητής Α γράφει πρώτα κινηματική, μετά δυνάμεις, μαθητής Β αντίστροφα.** Λύση: ήδη λυμένο — είναι ΔΙΑΦΟΡΕΤΙΚΑ paths στο PathTree. Αρκεί ο discovery engine να τα βρει και τα δύο.*

*\* **Ανησυχία: Αριθμητικό λάθος με σωστό skill (πχ v = 10 + 2·3 = 18 αντί 16).** Λύση: skill recognition + arithmetic check στο τελικό. Δίνει πολύ ωραίο feedback: "σωστή μέθοδος, αριθμητικό λάθος στην πράξη".*

*\* **Ανησυχία: Uncommon notation — μαθητής γράφει W = Fs αντί W = F·d.** Λύση: ο pattern recognizer ξέρει synonyms (s, d, Δx για μετατόπιση). Finite set, γράφεται μία φορά ανά skill. Η ομάδα (φοιτητές φυσικής) μπορεί να καταγράψει exhaustively τα synonyms.*

*\* **Ανησυχία: LLM hallucination — εξάγει λάθος κρυμμένα δεδομένα ή context_type.** Λύση: (α) validation layer μετά το LLM — ελέγχει consistency (πχ αν context_type=projectile_motion, πρέπει να υπάρχουν 2D quantities), (β) teacher review στο ingestion — ο καθηγητής βλέπει το ExerciseContext πριν γίνει discovery και μπορεί να διορθώσει, (γ) fine-tuning σε ελληνικές εκφωνήσεις Πανελληνίων με τον καιρό.*

*\* **Ανησυχία: Diagram recognition accuracy — LLM κάνει λάθος σε πολύπλοκα σχέδια.** Λύση: (α) teacher override — αν το diagram_data δεν είναι σωστό, ο καθηγητής μπορεί να το διορθώσει χειροκίνητα, (β) fallback — αν δεν υπάρχει σχέδιο ή δεν αναγνωρίζεται, τα diagram_data γίνονται null και χρησιμοποιούνται μόνο text-based givens, (γ) τα σχέδια φυσικής λυκείου είναι σχετικά τυπικά (κεκλιμένο, τροχαλία, ελατήριο) — finite set.*

*\* **Ανησυχία: LLM API cost — κάθε exercise ingestion κοστίζει.** Λύση: (α) τρέχει ΜΟΝΟ ΜΙΑ ΦΟΡΑ ανά exercise (offline), (β) caching — ίδιες εκφωνήσεις δεν ξανατρέχουν, (γ) batch processing — πολλές ασκήσεις σε ένα call, (δ) μακροπρόθεσμα: fine-tuned μικρότερο μοντέλο για repetitive patterns.*

*\* **Ανησυχία: Ανάλυση δυνάμεων φαίνεται πολύπλοκη — πώς ξέρεις ποιες δυνάμεις ασκούνται σε κάθε σώμα;** Λύση: στη φυσική λυκείου η ανάλυση δυνάμεων ΠΑΝΤΑ ακολουθεί: (α) διάλεξε ορθοκανονικούς άξονες, (β) ανάλυσε κάθε δύναμη σε συνιστώσες, (γ) λύσε σύστημα. Δεν υπάρχουν πολικές συντεταγμένες, δεν υπάρχουν curved coordinates. Finite choice: ποιους άξονες × ποιες δυνάμεις. Η ομάδα ξέρει τι ακριβώς διδάσκεται στο λύκειο.*

*\* **Ανησυχία: Student input parsing (OCR/LaTeX → structured steps).** Λύση: Hybrid pipeline (§7.11) — (α) Mathpix OCR: φωτο→LaTeX (95%+ accuracy, εγγυημένο), (β) rule-based splitter + recognizer: LaTeX→βήματα→skill_codes (regex patterns, deterministic, δωρεάν, instant), (γ) AI fallback ΜΟΝΟ για unrecognized patterns (<10-20% αρχικά, στόχος <5%), (δ) continuous improvement: κάθε AI fallback γίνεται νέο pattern → σταδιακά εξαλείφεται η ανάγκη για AI, (ε) προωθήστε "καλή γραφή" στους μαθητές για πιο reliable recognition.*

*\* **Ανησυχία: Τι γίνεται πριν ολοκληρωθεί το Path Discovery (pending status);** Λύση: η άσκηση ΔΕΝ γίνεται visible σε μαθητές μέχρι `path_tree.status = complete`. Ο teacher βλέπει ένδειξη "Path Discovery σε εξέλιξη...". Invariant: `open`/`panellinies` exercise πρέπει να έχει τουλάχιστον ένα valid path πριν γίνει assignable.*
