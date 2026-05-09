"""Physics statement ingestion prompt builder (PR-15a core + PR-15b extension).

Per ARCHITECTURE.md §"prompt_builder.py" + pr-details PR-15a + PR-15b.

Public API
----------
SYSTEM_PROMPT
    Static, cacheable Greek+English system prompt — identical in Step 1 (CoT)
    and Step 2 (structured extraction). Sized < 6500 tokens (re-baselined
    twice per plan-deviations PR-15b «System-prompt token cap re-baselined»;
    original spec said < 4K, PR-15a measured 3772 tokens, and the 6 PR-15b
    fixture-aligned examples added ~2.4K tokens that were structurally
    incompatible with the 4K cap). PR-15b ships at 6215 tokens. JSON example
    payloads are minified inline (no whitespace); empty `interactions` /
    `relations` / `newton_third_law_pairs` arrays are omitted. Carries:
    Greek-terminology table, canonical-symbol contract (kinematic +
    energy/work), force-index/phase-naming conventions, multi-goal
    extraction rules, signed dx/vx discipline, body-1 origin auto-injection,
    inclined-plane frame (phi/vs/as/ds, motion-direction tags),
    Newton-3rd-law pair rules, same_ax/same_as relation rules, and 9 worked
    examples (3 from PR-15a + 6 added in PR-15b: inclined_rough_up,
    multi_segment_friction, two_body_contact_flat, encounter_simple,
    multi_goal_simple, energy_conservation_only).

build_cot_prompt(statement, *, corrections=(), structural_feedback=None)
    Construct messages for the Step-1 chain-of-thought call. PR-15b shape:
    `corrections` is `Iterable[tuple[str, str, str]]` of
    (statement_excerpt, wrong_excerpt, correct_excerpt) per RQ-15.
    `structural_feedback` is rendered with the RQ-16 attempt-3 Greek template.

build_extraction_prompt(statement, cot_reasoning, *, validation_feedback=None)
    Construct messages for the Step-2 structured-extraction call. The Step-1
    CoT free-text reasoning is replayed in the assistant role so the model
    produces JSON conditioned on its own analysis. `validation_feedback` is
    rendered with the RQ-16 attempt-2 Greek template.

get_response_format()
    Build the OpenAI `response_format` dict from `ParsedExercise`'s Pydantic
    JSON Schema. Asserts the serialized schema is < 30 KB (R9 risk mitigation
    — if this ever fires, refactor `RelationSpec.kind` enum into `$defs`).

PR-15b does NOT make live LLM calls. Wiring into `ingest_statement.py` is
PR-19's job. This module is a pure prompt-construction utility.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    ValidationError,
)

# ----------------------------------------------------------------------
# Markers
# ----------------------------------------------------------------------
EXAMPLE_BLOCK_MARKER = "### Example:"

# PR-C2 (finding 2.5): `_SCHEMA_SIZE_CAP_BYTES` and the `import json` were
# only used by `get_response_format` (v2-era OpenAI dead branch). Schema-
# size CI guard is now owned by `tests/architecture/` (proper home for
# spec-level invariants).


# ======================================================================
# PR-15a — 3 baseline examples (kept verbatim)
# ======================================================================
_FREE_FALL_SIMPLE_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 30 m πάνω από το έδαφος. "
    "Να υπολογιστεί η ταχύτητά του τη στιγμή της πρόσκρουσης. "
    "Δίνεται g = 10 m/s². Η αντίσταση του αέρα είναι αμελητέα."
)

_FREE_FALL_SIMPLE_JSON = (
    '{"body_timelines":[{"body":1,"phases":["drop_0","impact_1"],'
    '"phase_events":{"impact_1":"ground_impact"},'
    '"segment_regimes":[{"from_phase":"drop_0","to_phase":"impact_1",'
    '"tags":["free_flight","constant_acceleration"]}]}],'
    '"known":{"m|b1":2,"g":10,"y|drop_0|b1":30,"vx|drop_0|b1":0,"vy|drop_0|b1":0},'
    '"goals":[{"id":"alpha","label":"ταχύτητα τη στιγμή της πρόσκρουσης",'
    '"quantity":"vy|impact_1|b1","extra_known":{}}]}'
)

_PROJECTILE_45DEG_STATEMENT = (
    "Σώμα μάζας 2 kg εκτοξεύεται από το έδαφος υπό γωνία 45° με αρχική ταχύτητα 20 m/s. "
    "Δίνεται g = 10 m/s². α) Βεληνεκές. β) Χρόνος πτήσης. γ) Μέγιστο ύψος."
)

_PROJECTILE_45DEG_JSON = (
    '{"body_timelines":[{"body":1,"phases":["launch_0","apex_1","impact_2"],'
    '"phase_events":{"apex_1":"apex","impact_2":"same_level"},'
    '"segment_regimes":['
    '{"from_phase":"launch_0","to_phase":"apex_1",'
    '"tags":["projectile_launch","free_flight","constant_acceleration"]},'
    '{"from_phase":"apex_1","to_phase":"impact_2",'
    '"tags":["free_flight","constant_acceleration"]}]}],'
    '"known":{"m|b1":2,"g":10,"y|launch_0|b1":0,'
    '"vm|launch_0|b1":20,"th|launch_0|b1":45},'
    '"goals":['
    '{"id":"alpha","label":"βεληνεκές","quantity":"dx|launch_0|impact_2|b1","extra_known":{}},'
    '{"id":"beta","label":"χρόνος πτήσης","quantity":"dt|launch_0|impact_2|b1","extra_known":{}},'
    '{"id":"gamma","label":"μέγιστο ύψος","quantity":"y|apex_1|b1","extra_known":{}}'
    "]}"
)

_INCLINED_SMOOTH_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να ολισθήσει από την κορυφή λείου κεκλιμένου επιπέδου "
    "γωνίας 30°. Το μήκος του κεκλιμένου είναι 4 m. Δίνεται g = 10 m/s². "
    "Να βρεθεί η ταχύτητα στη βάση."
)

_INCLINED_SMOOTH_JSON = (
    '{"body_timelines":[{"body":1,"phases":["top_0","base_1"],'
    '"phase_events":{},'
    '"segment_regimes":[{"from_phase":"top_0","to_phase":"base_1",'
    '"tags":["inclined_plane","no_friction","constant_acceleration","sliding_down"]}]}],'
    '"known":{"m|b1":2,"g":10,"phi|top_0|base_1|b1":30,'
    '"ds|top_0|base_1|b1":4,"vs|top_0|b1":0,'
    '"y|top_0|b1":2,"y|base_1|b1":0},'
    '"goals":[{"id":"alpha","label":"ταχύτητα στη βάση του κεκλιμένου",'
    '"quantity":"vs|base_1|b1","extra_known":{}}]}'
)


# ======================================================================
# PR-15b — 6 additional examples
# ======================================================================
# (1) inclined_rough_up — slope frame + sliding_up + signed friction.
_INCLINED_ROUGH_UP_STATEMENT = (
    "Σώμα μάζας 2 kg εκτοξεύεται προς τα πάνω, κατά μήκος τραχέος κεκλιμένου "
    "επιπέδου γωνίας 30°, με αρχική ταχύτητα 10 m/s. Ο συντελεστής τριβής μ = 0.2. "
    "Δίνεται g = 10 m/s². Να βρεθεί η απόσταση που διανύει μέχρι να σταματήσει."
)

_INCLINED_ROUGH_UP_JSON = (
    '{"body_timelines":[{"body":1,"phases":["launch_0","stop_1"],'
    '"phase_events":{},'
    '"segment_regimes":[{"from_phase":"launch_0","to_phase":"stop_1",'
    '"tags":["inclined_plane","rough_surface","constant_acceleration","sliding_up"]}]}],'
    '"known":{"m|b1":2,"g":10,"mu|b1":0.2,"phi|launch_0|stop_1|b1":30,'
    '"vs|launch_0|b1":-10,"vs|stop_1|b1":0},'
    '"goals":[{"id":"alpha","label":"απόσταση μέχρι να σταματήσει",'
    '"quantity":"ds|launch_0|stop_1|b1","extra_known":{}}]}'
)


# (2) multi_segment_friction — multi-segment timeline, per-segment regime gating.
_MULTI_SEGMENT_FRICTION_STATEMENT = (
    "Σώμα μάζας 2 kg κινείται με αρχική ταχύτητα 5 m/s πάνω σε τραχύ οριζόντιο "
    "επίπεδο με συντελεστή τριβής μ = 0.3 για 3 m. Στη συνέχεια συναντάει λείο "
    "οριζόντιο επίπεδο και κινείται για άλλα 2 m. Δίνεται g = 10 m/s². "
    "Να βρεθεί η τελική ταχύτητα."
)

_MULTI_SEGMENT_FRICTION_JSON = (
    '{"body_timelines":[{"body":1,"phases":["start_0","transition_1","end_2"],'
    '"phase_events":{},'
    '"segment_regimes":['
    '{"from_phase":"start_0","to_phase":"transition_1",'
    '"tags":["contact","rough_surface","moving_right","constant_acceleration"]},'
    '{"from_phase":"transition_1","to_phase":"end_2",'
    '"tags":["contact","no_friction","uniform_velocity"]}]}],'
    '"known":{"m|b1":2,"g":10,"mu|b1":0.3,'
    '"vx|start_0|b1":5,"vy|start_0|b1":0,'
    '"dx|start_0|transition_1|b1":3,"dx|transition_1|end_2|b1":2,'
    '"y|start_0|b1":0,"y|transition_1|b1":0,"y|end_2|b1":0},'
    '"goals":[{"id":"alpha","label":"τελική ταχύτητα",'
    '"quantity":"vx|end_2|b1","extra_known":{}}]}'
)


# (3) two_body_contact_flat — N3 pairs + same_ax + composite-system Newton.
_TWO_BODY_CONTACT_FLAT_STATEMENT = (
    "Σώμα Α μάζας 3 kg σπρώχνει σώμα Β μάζας 2 kg σε λείο οριζόντιο επίπεδο. "
    "Στο σώμα Α ασκείται οριζόντια δύναμη F = 20 N κατά τη φορά της κίνησης. "
    "Δίνεται g = 10 m/s². α) Κοινή επιτάχυνση. β) Δύναμη επαφής Α–Β."
)

_TWO_BODY_CONTACT_FLAT_JSON = (
    '{"body_timelines":['
    '{"body":1,"phases":["start_0","end_1"],"phase_events":{},'
    '"segment_regimes":[{"from_phase":"start_0","to_phase":"end_1",'
    '"tags":["contact","no_friction","constant_acceleration"]}]},'
    '{"body":2,"phases":["start_0","end_1"],"phase_events":{},'
    '"segment_regimes":[{"from_phase":"start_0","to_phase":"end_1",'
    '"tags":["contact","no_friction","constant_acceleration"]}]}'
    "],"
    '"known":{"m|b1":3,"m|b2":2,"g":10,'
    '"F1|start_0|end_1|b1":20,"th_F1|start_0|end_1|b1":0,'
    '"th_F2|start_0|end_1|b1":180,"th_F1|start_0|end_1|b2":0},'
    '"goals":['
    '{"id":"alpha","label":"κοινή επιτάχυνση",'
    '"quantity":"ax|start_0|end_1|b1","extra_known":{}},'
    '{"id":"beta","label":"δύναμη επαφής μεταξύ Α και Β",'
    '"quantity":"F1|start_0|end_1|b2","extra_known":{}}'
    "],"
    '"relations":[{"kind":"same_ax","body_a":1,"body_b":2,'
    '"phase_a":"start_0","phase_b":"start_0",'
    '"end_phase_a":"end_1","end_phase_b":"end_1"}],'
    '"newton_third_law_pairs":[{"segment":["start_0","end_1"],'
    '"body_a":1,"force_index_a":2,"body_b":2,"force_index_b":1}]}'
)


# (4) encounter_simple — InteractionSpec → RelationSpec mapping + same_dt.
_ENCOUNTER_SIMPLE_STATEMENT = (
    "Από ύψος 20 m πάνω από το έδαφος αφήνεται να πέσει σώμα Α μάζας 1 kg. "
    "Την ίδια στιγμή, από το έδαφος εκτοξεύεται κατακόρυφα προς τα πάνω σώμα Β "
    "μάζας 1 kg με αρχική ταχύτητα 20 m/s. Να βρεθεί ο χρόνος μέχρι να συναντηθούν. "
    "Δίνεται g = 10 m/s²."
)

_ENCOUNTER_SIMPLE_JSON = (
    '{"body_timelines":['
    '{"body":1,"phases":["drop_0","meet_1"],"phase_events":{},'
    '"segment_regimes":[{"from_phase":"drop_0","to_phase":"meet_1",'
    '"tags":["free_flight","constant_acceleration"]}]},'
    '{"body":2,"phases":["launch_0","meet_1"],"phase_events":{},'
    '"segment_regimes":[{"from_phase":"launch_0","to_phase":"meet_1",'
    '"tags":["free_flight","constant_acceleration"]}]}'
    "],"
    '"known":{"g":10,"m|b1":1,"m|b2":1,'
    '"y|drop_0|b1":20,"vx|drop_0|b1":0,"vy|drop_0|b1":0,'
    '"y|launch_0|b2":0,"vx|launch_0|b2":0,"vy|launch_0|b2":20},'
    '"goals":[{"id":"alpha","label":"χρόνος μέχρι τη συνάντηση",'
    '"quantity":"dt|drop_0|meet_1|b1","extra_known":{}}],'
    '"interactions":[{"type":"encounter",'
    '"body_phases":{"1":"meet_1","2":"meet_1"},"axes":["y"],'
    '"shared_time_from":{"1":"drop_0","2":"launch_0"}}]}'
)


# (5) multi_goal_simple — multi-goal extraction (3 goals on shared structure).
_MULTI_GOAL_SIMPLE_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 30 m πάνω από το έδαφος. "
    "Δίνεται g = 10 m/s². α) Ταχύτητα στην πρόσκρουση. "
    "β) Χρόνος μέχρι την πρόσκρουση. γ) Κινητική ενέργεια στην πρόσκρουση."
)

_MULTI_GOAL_SIMPLE_JSON = (
    '{"body_timelines":[{"body":1,"phases":["drop_0","impact_1"],'
    '"phase_events":{"impact_1":"ground_impact"},'
    '"segment_regimes":[{"from_phase":"drop_0","to_phase":"impact_1",'
    '"tags":["free_flight","constant_acceleration"]}]}],'
    '"known":{"m|b1":2,"g":10,"y|drop_0|b1":30,'
    '"vx|drop_0|b1":0,"vy|drop_0|b1":0},'
    '"goals":['
    '{"id":"alpha","label":"ταχύτητα τη στιγμή της πρόσκρουσης",'
    '"quantity":"vy|impact_1|b1","extra_known":{}},'
    '{"id":"beta","label":"χρόνος μέχρι την πρόσκρουση",'
    '"quantity":"dt|drop_0|impact_1|b1","extra_known":{}},'
    '{"id":"gamma","label":"κινητική ενέργεια τη στιγμή της πρόσκρουσης",'
    '"quantity":"Ek|impact_1|b1","extra_known":{}}'
    "]}"
)


# (6) energy_conservation_only — synthesized; goal = Em at impact.
# Demonstrates that energy quantities can be the goal and Em is derived
# from the conservative-segment chain (Em|drop = Em|impact).
_ENERGY_CONSERVATION_ONLY_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 20 m πάνω από το έδαφος. "
    "Δίνεται g = 10 m/s². Η αντίσταση του αέρα είναι αμελητέα. "
    "Να βρεθεί η μηχανική ενέργεια του σώματος τη στιγμή της πρόσκρουσης."
)

_ENERGY_CONSERVATION_ONLY_JSON = (
    '{"body_timelines":[{"body":1,"phases":["drop_0","impact_1"],'
    '"phase_events":{"impact_1":"ground_impact"},'
    '"segment_regimes":[{"from_phase":"drop_0","to_phase":"impact_1",'
    '"tags":["free_flight","constant_acceleration"]}]}],'
    '"known":{"m|b1":2,"g":10,"y|drop_0|b1":20,'
    '"vx|drop_0|b1":0,"vy|drop_0|b1":0},'
    '"goals":[{"id":"alpha",'
    '"label":"μηχανική ενέργεια τη στιγμή της πρόσκρουσης",'
    '"quantity":"Em|impact_1|b1","extra_known":{}}]}'
)


# ======================================================================
# SYSTEM_PROMPT
# ======================================================================
SYSTEM_PROMPT = f"""Extract the structural representation of a Greek high-school physics exercise as `ParsedExercise` JSON. You do NOT solve, pick formulas, or compute. You name bodies, phases, regime tags, known quantities, goals.

# 1. Output
Emit ONE JSON object per the response_format schema. Output canonical ASCII symbols only — never Greek letters in JSON keys.

# 2. Canonical symbols
State (per phase): `x`, `y`, `vx`, `vy`, `vm` (speed), `vs` (slope-frame), `Ek`, `Ug`, `Em`.
Segment: `dx`, `dy`, `ds` (slope), `dt`, `ax`, `ay`, `as` (slope), `an_perp`, `phi` (incline angle), `W_gravity`, `W_friction`, `W_net`, `W_applied`, `W_F<i>`.
Forces (segment): `F<i>`, `fx<i>`, `fy<i>`, `th_F<i>`, plus `f` (friction mag), `fn` (normal mag), `fnx`/`fny` (net comps). The force index `<i>` is a positive integer; never index 0, never bare `F`/`fx`/`fy`.
Body constants: `m`, `mu`. Globals: `g`.
Greek hints: `θ` (γωνία ταχύτητας)→`th`; `φ`/`α` (γωνία κεκλιμένου)→`phi`; `μ`→`mu`; «λείο/χωρίς τριβές»→tag `no_friction`; «τραχύ»→tag `rough_surface`; «κεκλιμένο»→tag `inclined_plane`; «κινητική ενέργεια»→`Ek`; «δυναμική ενέργεια»→`Ug`; «μηχανική ενέργεια»→`Em`; «έργο βάρους»→`W_gravity`; «έργο τριβής»→`W_friction`; «ολικό/συνισταμένης»→`W_net`; «έργο ασκούμενων/εξωτερικών F»→`W_applied`; «έργο της F<i>»→`W_F<i>`.

# 3. QuantityRef render format
Keys in `known` and `goal.quantity` use `|` separator. Shapes: global `"g"`; body constant `"m|b1"`; state `"vx|launch_0|b1"`; segment `"dx|launch_0|impact_2|b1"`, `"W_friction|top_0|base_1|b1"`.

# 4. Phase naming
Phase ids follow `"<event>_<index>"`, index per body resets at 0: `launch_0`, `apex_1`, `impact_2`, `drop_0`, `top_0`, `base_1`, `meet_1`. Use semantic event names; never `p0`/`p1`. Each body has its own timeline — body 1's `meet_1` and body 2's `meet_1` are distinct phases.

# 5. Multi-goal extraction
Greek exercises carry 2-4 sub-questions (α, β, γ). Emit ONE shared `body_timelines` + `known`, and ONE `GoalSpec` per sub-question:
- `id`: lowercase ASCII — `"alpha"`/`"beta"`/`"gamma"` for Greek-lettered, `"q1"`/`"q2"` for numbered.
- `label`: the Greek phrase verbatim (free text).
- `quantity`: canonical render-string.
- `extra_known`: `{{}}` typically. Use ONLY when a sub-question explicitly varies a parameter (e.g. «α) μ=0.3, β) μ=0.5» → `extra_known={{"mu|b1": 0.3}}`/`{{"mu|b1": 0.5}}`). NEVER inject α's answer into β.

# 6. Frames and signed components
Flat frame: `vx`, `ax`, `dx`, `dy`. Inclined frame: `vs`, `as`, `ds` (positive = down the incline). `y`/`dy` keep their world-frame meaning in BOTH frames. The incline angle is `phi` and is a SEGMENT quantity — never use `th` for it (`th` = projectile-velocity angle). On rough inclined segments emit `sliding_down` or `sliding_up`. On flat rough segments emit `moving_right` or `moving_left`. Smooth segments need no direction tag.

`dx` and `vx` are SIGNED components, not magnitudes. `dx = x_end - x_start`. A body moving leftwards from x=10 to x=2 has `dx = -8`. A body moving leftwards at 5 m/s has `vx = -5`. The sign drives friction work, Newton-x, kinematics — flipping it breaks the chain.

# 7. Force-index convention
External applied forces (hand push, rope pull) get index 1: `F1`, `fx1`, `fy1`, `th_F1`. Interaction/contact reaction forces get index 2 when an external also exists. If a body has ONLY an interaction force (body B in «το Α σπρώχνει το Β»), that force is index 1. Never merge external and reaction under one index. If F is given as magnitude+angle (F=10 N at 30°), emit `F1` and `th_F1` — do NOT decompose; the solver does.

# 8. body 1 origin auto-injection
`body 1` = first body referenced in the Greek statement. If neither `x|<phase_0>|b1` nor `y|<phase_0>|b1` are in `known`, the mapper auto-injects both as 0. Therefore do NOT emit `x=0, y=0` at body 1's first phase yourself. If the statement gives an absolute height («από πύργο ύψους 30 m») emit `y|launch_0|b1 = 30` and the system will not auto-inject. When the statement asks «δυναμική ενέργεια στο σημείο εκκίνησης» without absolute height, the answer is `Ug|<phase_0>|b1 = 0` by construction (auto-injected origin sets the reference level).

# 9. Initial conditions
No `HORIZ_LAUNCH` / `FREE_FALL_DROP` events — emit zero/initial values directly to `known`:
- «αφήνεται να πέσει»: `vx|<launch>|b1 = 0` AND `vy|<launch>|b1 = 0` (BOTH — the energy chain needs `vm`).
- «εκτοξεύεται οριζόντια με v₀»: `vx|<launch>|b1 = v₀`, `vy|<launch>|b1 = 0`.
- «εκτοξεύεται με γωνία θ και ταχύτητα v₀»: emit `vm|<launch>|b1 = v₀` and `th|<launch>|b1 = θ`.

# 10. Multi-body, Newton 3rd law, encounters
Each body has its own independent timeline. When bodies exert forces on each other («σώμα σπρώχνει σώμα», «νήμα συνδέει», «σώματα σε επαφή», «σώμα Β τραβά»), emit `NewtonThirdLawPair` per interaction per active segment. The pair references force indices ALREADY declared on each body — do NOT invent forces.

When bodies «κινούνται μαζί» / «κοινή επιτάχυνση» / «επαφή χωρίς ολίσθηση», emit `RelationSpec(kind="same_ax")` (flat) or `kind="same_as"` (inclined) for the shared segment. Required for the composite-system Newton rule to fire.

Encounters («συναντώνται», «πότε συναντώνται;»): emit `InteractionSpec(type="encounter", body_phases={{"1": <meet_1>, "2": <meet_2>}}, axes=[...])`. Set `shared_time_from={{"1": <start_1>, "2": <start_2>}}` if the bodies start simultaneously.

# 11. Energy / work emission
Energy and work quantities are DERIVED by the BFS — do NOT pre-emit them unless the statement explicitly gives or asks for one. W-symbol disambiguation (CoT-level reasoning):
- «έργο της F<i>»→`W_F<i>`; «έργο ασκούμενων/εξωτερικών δυνάμεων / συνισταμένης των F1, F2»→`W_applied`;
- «ολικό έργο / έργο της συνισταμένης» (no qualifier)→`W_net`; «έργο βάρους»→`W_gravity`; «έργο τριβής»→`W_friction`.

Static bodies (block at rest in equilibrium) still get TWO phases — initial + analysis — with one segment regime between them.

# 12. Hard-don'ts
- Never add a phase just because the solution has multiple steps. Add a phase ONLY when the regime physically changes (force stops, contact, apex, impact, encounter).
- Never output Greek letters in JSON keys (use `th`, `phi`, `mu`).
- Never use `dx` as "distance travelled" — it is signed `x_end − x_start`.
- Never emit `scenario_id` or `body_count` (no registry; computed from timelines).
- Prefer omission to hallucination — if the statement does not state it, do not invent.

# 13. Worked examples

{EXAMPLE_BLOCK_MARKER} free_fall_simple
Statement: {_FREE_FALL_SIMPLE_STATEMENT}
Output:
{_FREE_FALL_SIMPLE_JSON}

{EXAMPLE_BLOCK_MARKER} projectile_45deg
Statement: {_PROJECTILE_45DEG_STATEMENT}
Output:
{_PROJECTILE_45DEG_JSON}

{EXAMPLE_BLOCK_MARKER} inclined_smooth
Statement: {_INCLINED_SMOOTH_STATEMENT}
Output:
{_INCLINED_SMOOTH_JSON}

{EXAMPLE_BLOCK_MARKER} inclined_rough_up
Statement: {_INCLINED_ROUGH_UP_STATEMENT}
Output:
{_INCLINED_ROUGH_UP_JSON}

{EXAMPLE_BLOCK_MARKER} multi_segment_friction
Statement: {_MULTI_SEGMENT_FRICTION_STATEMENT}
Output:
{_MULTI_SEGMENT_FRICTION_JSON}

{EXAMPLE_BLOCK_MARKER} two_body_contact_flat
Statement: {_TWO_BODY_CONTACT_FLAT_STATEMENT}
Output:
{_TWO_BODY_CONTACT_FLAT_JSON}

{EXAMPLE_BLOCK_MARKER} encounter_simple
Statement: {_ENCOUNTER_SIMPLE_STATEMENT}
Output:
{_ENCOUNTER_SIMPLE_JSON}

{EXAMPLE_BLOCK_MARKER} multi_goal_simple
Statement: {_MULTI_GOAL_SIMPLE_STATEMENT}
Output:
{_MULTI_GOAL_SIMPLE_JSON}

{EXAMPLE_BLOCK_MARKER} energy_conservation_only
Statement: {_ENERGY_CONSERVATION_ONLY_STATEMENT}
Output:
{_ENERGY_CONSERVATION_ONLY_JSON}
"""


# ======================================================================
# Feedback rendering — RQ-15 corrections + RQ-16 retry templates (PR-15b)
# ======================================================================
# Header constants exposed for tests + any caller that wants exact-match
# detection (matcher / golden-file diff) without re-deriving them.
_CORRECTIONS_HEADER = "Διορθώσεις για παρόμοια προβλήματα:"
_VALIDATION_HEADER = "Στην προηγούμενη εξαγωγή σου εντοπίστηκαν τα ακόλουθα σφάλματα:"
_VALIDATION_FOOTER = "Διόρθωσέ τα και ξανα-εξάγαγε."
_STRUCTURAL_HEADER = "Σε προηγούμενες προσπάθειες, η εξαγωγή απέτυχε δομικά. Σφάλματα:"
_STRUCTURAL_FOOTER = (
    "Επανεξέτασε τη συλλογιστική σου από την αρχή και δώσε καθαρή ανάλυση body/phase/regime/known/goals."
)


def _render_corrections(
    corrections: tuple[tuple[str, str, str], ...],
) -> str:
    """RQ-15 corrections template (Step 1 CoT injection).

    Each entry is a 3-tuple `(statement_excerpt, wrong_excerpt, correct_excerpt)`.
    The orchestrator (PR-19) extracts these from `CorrectionExample` instances
    returned by `correction_store.query_by_text(statement_text, top_k=3)`,
    pre-filtered by `confidence * jaccard_similarity ≥ 0.18`.

    Output format (per pr-details.md PR-15b §RQ-15 template):

        Διορθώσεις για παρόμοια προβλήματα:
        1. <statement excerpt> — λάθος: <wrong>; σωστό: <correct>
        2. ...
    """
    lines = [_CORRECTIONS_HEADER]
    for idx, (statement_excerpt, wrong, correct) in enumerate(corrections, start=1):
        lines.append(f"{idx}. {statement_excerpt} — λάθος: {wrong}; σωστό: {correct}")
    return "\n".join(lines)


def _render_validation_feedback(errors: tuple[ValidationError, ...]) -> str:
    """RQ-16 attempt-2 template — Step 2 retry with surface-error feedback.

    Per pr-details.md PR-15b §RQ-16 validation_feedback:

        Στην προηγούμενη εξαγωγή σου εντοπίστηκαν τα ακόλουθα σφάλματα:
        - [<code>] <field>: <message>
          Suggested: <suggestion>
        Διόρθωσέ τα και ξανα-εξάγαγε.

    Suggestion line is included when the error has a non-empty `suggestion`.
    """
    lines = [_VALIDATION_HEADER]
    for err in errors:
        lines.append(f"- [{err.code}] {err.field}: {err.message}")
        if err.suggestion:
            lines.append(f"  Suggested: {err.suggestion}")
    lines.append(_VALIDATION_FOOTER)
    return "\n".join(lines)


def _render_structural_feedback(errors: tuple[ValidationError, ...]) -> str:
    """RQ-16 attempt-3 template — Step 1 re-run with structural feedback.

    Per pr-details.md PR-15b §RQ-16 structural_feedback:

        Σε προηγούμενες προσπάθειες, η εξαγωγή απέτυχε δομικά. Σφάλματα:
        - [<code>] <field>: <message>
        Επανεξέτασε τη συλλογιστική σου από την αρχή και δώσε καθαρή
        ανάλυση body/phase/regime/known/goals.

    Note: NO `Suggested:` line in structural feedback. Suggestions are
    surface fixes; structural retry deliberately asks the model to
    re-reason from scratch rather than patch around the previous answer.
    """
    lines = [_STRUCTURAL_HEADER]
    for err in errors:
        lines.append(f"- [{err.code}] {err.field}: {err.message}")
    lines.append(_STRUCTURAL_FOOTER)
    return "\n".join(lines)


# ======================================================================
# Builders
# ======================================================================
def build_cot_prompt(
    statement: str,
    *,
    corrections: Iterable[tuple[str, str, str]] = (),
    structural_feedback: Iterable[ValidationError] | None = None,
) -> list[dict[str, str]]:
    """Build messages for the Step-1 chain-of-thought call.

    Final shape:
        [system, (corrections?,) (structural_feedback?,) statement]

    `corrections` is a 3-tuple `(statement_excerpt, wrong, correct)` per RQ-15.
    Empty iterable → corrections message omitted (per RQ-15: «if 0 matches →
    omit the user message entirely»).

    `structural_feedback` fires only on the attempt-3 retry per RQ-16.
    """
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    corrections_tuple = tuple(corrections)
    if corrections_tuple:
        messages.append({"role": "user", "content": _render_corrections(corrections_tuple)})

    if structural_feedback:
        feedback_tuple = tuple(structural_feedback)
        if feedback_tuple:
            messages.append(
                {
                    "role": "user",
                    "content": _render_structural_feedback(feedback_tuple),
                }
            )

    messages.append({"role": "user", "content": f"Άσκηση:\n{statement}"})
    return messages


def build_extraction_prompt(
    statement: str,
    cot_reasoning: str,
    *,
    validation_feedback: Iterable[ValidationError] | None = None,
) -> list[dict[str, str]]:
    """Build messages for the Step-2 structured-extraction call.

    Final shape:
        [system, user(statement), assistant(cot_reasoning), (validation_feedback?,)]

    The CoT free-text is replayed in the assistant role so the model emits
    structured JSON conditioned on its own analysis. `validation_feedback`
    fires on attempt 2 per RQ-16 (Step-2-only retry).
    """
    messages: list[dict[str, str]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Άσκηση:\n{statement}"},
        {"role": "assistant", "content": cot_reasoning},
    ]

    if validation_feedback:
        feedback_tuple = tuple(validation_feedback)
        if feedback_tuple:
            messages.append(
                {
                    "role": "user",
                    "content": _render_validation_feedback(feedback_tuple),
                }
            )
            return messages

    # Anthropic Messages API requires the conversation to END with role=user
    # (no assistant-message prefill on Claude Opus). After the CoT replay,
    # append a terse user prompt that triggers the tool call.
    messages.append(
        {
            "role": "user",
            "content": (
                "Με βάση την παραπάνω ανάλυση, κάλεσε τώρα το εργαλείο "
                "extract και επέστρεψε το δομημένο `ParsedExercise`."
            ),
        }
    )
    return messages


def get_response_format() -> dict[str, Any]:
    """Stub for the OpenAI structured-outputs `response_format` dict.

    Closes finding 2.5 (PR-C2): the v2-era OpenAI body was dead code in
    v3.0 — the production path uses Anthropic tool-use (see
    `llm_core/anthropic_adapter.py`). Kept as a callable stub so any
    future v3.x OpenAI adapter knows where to wire response_format
    construction.

    R9 schema-size assertion has been moved to `tests/architecture/`
    (where it belongs as a CI guard) — was previously inlined here as a
    runtime assert that nobody invoked since the function was unused.
    """
    raise NotImplementedError(
        "OpenAI response_format deferred to v3.x; v3.0 uses Anthropic tool-use "
        "via `llm_core.anthropic_adapter.AnthropicAdapter`. See ARCHITECTURE.md "
        "§RQ-8 + plan-deviations PR-04 for the provider-selection rationale."
    )


__all__ = [
    "EXAMPLE_BLOCK_MARKER",
    "SYSTEM_PROMPT",
    "build_cot_prompt",
    "build_extraction_prompt",
    # `get_response_format` removed from public API per PR-C2 finding 2.5
    # — was a v2-era OpenAI dead branch never invoked in v3.0 production.
    # The callable stub remains for v3.x reference but is not exported.
]
