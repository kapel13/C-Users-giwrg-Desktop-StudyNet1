"""Physics statement ingestion prompt builder (PR-15a core).

Per ARCHITECTURE.md §"prompt_builder.py" + pr-details PR-15a.

Public API
----------
SYSTEM_PROMPT
    Static, cacheable Greek+English system prompt — identical in Step 1 (CoT)
    and Step 2 (structured extraction). Sized < 4K tokens. Carries:
    Greek-terminology table, canonical-symbol contract (kinematic + energy/work),
    force-index/phase-naming conventions, multi-goal extraction rules, signed
    dx/vx discipline, body-1 origin auto-injection, inclined-plane frame
    (phi/vs/as/ds, motion-direction tags), Newton-3rd-law pair rules,
    same_ax/same_as relation rules, and 3 worked examples
    (free_fall_simple, projectile_45deg, inclined_smooth).

build_cot_prompt(statement, *, corrections=(), structural_feedback=None)
    Construct messages for the Step-1 chain-of-thought call. PR-15a renders
    `corrections` and `structural_feedback` minimally (plain concatenation);
    PR-15b replaces these with the full RQ-15 / RQ-16 Greek templates.

build_extraction_prompt(statement, cot_reasoning, *, validation_feedback=None)
    Construct messages for the Step-2 structured-extraction call. The Step-1
    CoT free-text reasoning is replayed in the assistant role so the model
    produces JSON conditioned on its own analysis.

get_response_format()
    Build the OpenAI `response_format` dict from `ParsedExercise`'s Pydantic
    JSON Schema. Asserts the serialized schema is < 30 KB (R9 risk mitigation
    — if this ever fires, refactor `RelationSpec.kind` enum into `$defs`).

PR-15a does NOT make live LLM calls. Wiring into `ingest_statement.py` is
PR-19's job. This module is a pure prompt-construction utility.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from prototype_v3.subject_modules.physics.domain.parsed_exercise import (
    ParsedExercise,
    ValidationError,
)

# ----------------------------------------------------------------------
# Markers
# ----------------------------------------------------------------------
EXAMPLE_BLOCK_MARKER = "### Example:"

# Cap on the JSON-Schema serialized size (R9). Refactor the schema if this
# fires. PR-23 will add a CI guard around this same threshold.
_SCHEMA_SIZE_CAP_BYTES = 30 * 1024


# ----------------------------------------------------------------------
# Worked-example JSON payloads (3 in PR-15a; PR-15b adds 6 more)
# ----------------------------------------------------------------------
_FREE_FALL_SIMPLE_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να πέσει από ύψος 30 m πάνω από το έδαφος. "
    "Να υπολογιστεί η ταχύτητά του τη στιγμή της πρόσκρουσης. "
    "Δίνεται g = 10 m/s². Η αντίσταση του αέρα είναι αμελητέα."
)

_FREE_FALL_SIMPLE_JSON = """{
  "body_timelines": [
    {
      "body": 1,
      "phases": ["drop_0", "impact_1"],
      "phase_events": {"impact_1": "ground_impact"},
      "segment_regimes": [
        {"from_phase": "drop_0", "to_phase": "impact_1", "tags": ["free_flight", "constant_acceleration"]}
      ]
    }
  ],
  "known": {"m|b1": 2, "g": 10, "y|drop_0|b1": 30, "vx|drop_0|b1": 0, "vy|drop_0|b1": 0},
  "goals": [
    {"id": "alpha", "label": "ταχύτητα τη στιγμή της πρόσκρουσης",
     "quantity": "vy|impact_1|b1", "extra_known": {}}
  ],
  "interactions": [], "relations": [], "newton_third_law_pairs": []
}"""

_PROJECTILE_45DEG_STATEMENT = (
    "Σώμα μάζας 2 kg εκτοξεύεται από το έδαφος υπό γωνία 45° με αρχική ταχύτητα 20 m/s. "
    "Δίνεται g = 10 m/s². α) Βεληνεκές. β) Χρόνος πτήσης. γ) Μέγιστο ύψος."
)

_PROJECTILE_45DEG_JSON = """{
  "body_timelines": [
    {
      "body": 1,
      "phases": ["launch_0", "apex_1", "impact_2"],
      "phase_events": {"apex_1": "apex", "impact_2": "same_level"},
      "segment_regimes": [
        {"from_phase": "launch_0", "to_phase": "apex_1",
         "tags": ["projectile_launch", "free_flight", "constant_acceleration"]},
        {"from_phase": "apex_1", "to_phase": "impact_2",
         "tags": ["free_flight", "constant_acceleration"]}
      ]
    }
  ],
  "known": {"m|b1": 2, "g": 10, "y|launch_0|b1": 0,
            "vm|launch_0|b1": 20, "th|launch_0|b1": 45},
  "goals": [
    {"id": "alpha", "label": "βεληνεκές", "quantity": "dx|launch_0|impact_2|b1", "extra_known": {}},
    {"id": "beta",  "label": "χρόνος πτήσης", "quantity": "dt|launch_0|impact_2|b1", "extra_known": {}},
    {"id": "gamma", "label": "μέγιστο ύψος", "quantity": "y|apex_1|b1", "extra_known": {}}
  ],
  "interactions": [], "relations": [], "newton_third_law_pairs": []
}"""

_INCLINED_SMOOTH_STATEMENT = (
    "Σώμα μάζας 2 kg αφήνεται να ολισθήσει από την κορυφή λείου κεκλιμένου επιπέδου "
    "γωνίας 30°. Το μήκος του κεκλιμένου είναι 4 m. Δίνεται g = 10 m/s². "
    "Να βρεθεί η ταχύτητα στη βάση."
)

_INCLINED_SMOOTH_JSON = """{
  "body_timelines": [
    {
      "body": 1,
      "phases": ["top_0", "base_1"],
      "phase_events": {},
      "segment_regimes": [
        {"from_phase": "top_0", "to_phase": "base_1",
         "tags": ["inclined_plane", "no_friction", "constant_acceleration", "sliding_down"]}
      ]
    }
  ],
  "known": {"m|b1": 2, "g": 10, "phi|top_0|base_1|b1": 30,
            "ds|top_0|base_1|b1": 4, "vs|top_0|b1": 0,
            "y|top_0|b1": 2, "y|base_1|b1": 0},
  "goals": [
    {"id": "alpha", "label": "ταχύτητα στη βάση του κεκλιμένου",
     "quantity": "vs|base_1|b1", "extra_known": {}}
  ],
  "interactions": [], "relations": [], "newton_third_law_pairs": []
}"""


# ----------------------------------------------------------------------
# SYSTEM_PROMPT
# ----------------------------------------------------------------------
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

Encounters («συναντώνται», «πότε συναντώνται;»): emit `InteractionSpec(interaction_type="encounter", body_phases={{1: <meet_1>, 2: <meet_2>}}, axes=[...])`. Set `shared_time_from={{1: <start_1>, 2: <start_2>}}` if the bodies start simultaneously.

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
"""


# ----------------------------------------------------------------------
# Helpers — minimal feedback rendering (PR-15a: plain text;
# PR-15b will replace these with the full RQ-15 / RQ-16 Greek templates).
# ----------------------------------------------------------------------
def _render_corrections(corrections: Iterable[tuple[str, str]]) -> str:
    """PR-15a minimal corrections rendering. Replaced by PR-15b template."""
    lines = ["Διορθώσεις από παρόμοια προβλήματα:"]
    for i, (wrong, correct) in enumerate(corrections, start=1):
        lines.append(f"{i}. λάθος: {wrong} ; σωστό: {correct}")
    return "\n".join(lines)


def _render_validation_errors(errors: Iterable[ValidationError], header: str) -> str:
    """PR-15a minimal validation/structural feedback rendering."""
    lines = [header]
    for err in errors:
        line = f"- [{err.code}] {err.field}: {err.message}"
        if err.suggestion:
            line += f"\n  Suggested: {err.suggestion}"
        lines.append(line)
    return "\n".join(lines)


# ----------------------------------------------------------------------
# Builders
# ----------------------------------------------------------------------
def build_cot_prompt(
    statement: str,
    *,
    corrections: Iterable[tuple[str, str]] = (),
    structural_feedback: Iterable[ValidationError] | None = None,
) -> list[dict[str, str]]:
    """Build messages for the Step-1 chain-of-thought call.

    Final shape (PR-15a renders feedback minimally; PR-15b adds full templates):
        [system, (corrections?,) (structural_feedback?,) statement]
    `corrections` is omitted when empty. `structural_feedback` is omitted
    when None or empty (it only fires on the attempt-3 retry per RQ-16).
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
                    "content": _render_validation_errors(
                        feedback_tuple,
                        header="Δομικά σφάλματα από προηγούμενη προσπάθεια:",
                    ),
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
                    "content": _render_validation_errors(
                        feedback_tuple,
                        header="Στην προηγούμενη εξαγωγή σου εντοπίστηκαν τα ακόλουθα σφάλματα:",
                    ),
                }
            )

    return messages


def get_response_format() -> dict[str, Any]:
    """Build the OpenAI structured-outputs `response_format` dict.

    Asserts the serialized schema is < 30 KB (R9). If this fires, refactor
    the schema (RelationSpec.kind enum into $defs is the most likely lever).
    """
    schema = ParsedExercise.model_json_schema()
    fmt: dict[str, Any] = {
        "type": "json_schema",
        "json_schema": {
            "name": "ParsedExercise",
            "strict": True,
            "schema": schema,
        },
    }
    size = len(json.dumps(fmt, ensure_ascii=False).encode("utf-8"))
    assert size < _SCHEMA_SIZE_CAP_BYTES, (
        f"ParsedExercise response_format is {size} bytes — exceeds R9 cap of "
        f"{_SCHEMA_SIZE_CAP_BYTES} bytes. Refactor RelationSpec.kind enum into $defs."
    )
    return fmt


__all__ = [
    "EXAMPLE_BLOCK_MARKER",
    "SYSTEM_PROMPT",
    "build_cot_prompt",
    "build_extraction_prompt",
    "get_response_format",
]
