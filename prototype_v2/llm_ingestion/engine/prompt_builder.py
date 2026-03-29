"""Prompt builders for statement-to-structured-context extraction."""

from __future__ import annotations

from prototype_v2.llm_ingestion.engine.correction_store import (
    find_relevant_corrections,
    format_correction_for_prompt,
)
from prototype_v2.subject_modules.physics.domain.scenario import SCENARIOS

_ALLOWED_EVENTS = (
    "launch", "after_given_time", "apex", "impact",
    "same_level_return", "lower_landing", "contact_start", "contact_end",
    "encounter",
)

_ALLOWED_REGIME_TAGS = (
    "free_flight", "constant_acceleration", "uniform_velocity",
    "contact", "rough_surface", "no_friction",
    "constant_acceleration_shared",
)

_ALLOWED_SCOPE_KINDS = ("global", "body_constant", "state", "segment")


def _registered_scenarios_text() -> str:
    return ", ".join(sorted(SCENARIOS))


def build_statement_ingestion_prompt(
    statement_text: str,
    *,
    restrict_to_registered_scenarios: bool = True,
    scenario_hint: str = "",
    regime_tag_hints: tuple[str, ...] = (),
    max_corrections: int = 2,
    correction_store_path: str | None = None,
) -> str:
    """Build a strict prompt for extracting physical structure from a statement."""

    if restrict_to_registered_scenarios:
        scenario_rule = (
            f"- scenario_id: use one registered scenario id only when justified by the statement. "
            f"Registered scenario ids: {_registered_scenarios_text()}.\n"
        )
        uncertainty_rule = (
            "- If the scenario is unclear, leave scenario_id empty instead of inventing one.\n"
        )
    else:
        scenario_rule = (
            "- scenario_id: use a registered scenario id when clearly justified. "
            "If none fits confidently, you may return a short descriptive scenario hint "
            "instead of forcing a registered id.\n"
        )
        uncertainty_rule = (
            "- If the scenario is unclear, prefer an empty scenario_id or a short "
            "descriptive hint over an invented registered id.\n"
        )

    events_list = ", ".join(_ALLOWED_EVENTS)
    tags_list = ", ".join(_ALLOWED_REGIME_TAGS)
    scope_kinds_list = ", ".join(_ALLOWED_SCOPE_KINDS)

    return (
        "Read the physics exercise statement and return JSON only.\n"
        "Your job is to describe the PHYSICAL STRUCTURE of the exercise.\n"
        "Do NOT solve the exercise. Do NOT select equations. Do NOT output formulas.\n"
        "Output only: checkpoints, regimes between checkpoints, given quantities with "
        "scope, and the goal quantity with scope.\n\n"

        "Required JSON shape:\n"
        "{\n"
        '  "scenario_id": "",\n'
        '  "body_count": 1,\n'
        '  "phase_events": [],\n'
        '  "regime_segments": [],\n'
        '  "givens": [],\n'
        '  "goal": {},\n'
        '  "interactions": []\n'
        "}\n\n"

        "=== Field rules ===\n\n"

        f"{scenario_rule}"
        "- body_count: conservative integer estimate; default to 1 when unclear.\n"
        "  For single-body statements, use body: 1 on state, segment, and body_constant quantities.\n\n"

        "- phase_events: array of checkpoints where the physical state changes.\n"
        f"  Allowed event values: {events_list}.\n"
        "  Create a new phase event ONLY when the physical state actually changes.\n"
        "  Phase ids must be sequential: p0, p1, p2, ...\n"
        '  Shape: {{"phase_id": "p0", "event": "launch"}}\n\n'

        "- regime_segments: array describing the physical regime between two "
        "consecutive checkpoints.\n"
        f"  Allowed tag values: {tags_list}.\n"
        "  Each segment connects two consecutive phase_events.\n"
        "  Tags describe what physics applies in that interval.\n"
        '  Shape: {{"from_phase": "p0", "to_phase": "p1", '
        '"tags": ["free_flight", "constant_acceleration"]}}\n\n'

        "- givens: array of scoped quantity objects.\n"
        "  Each given must specify what physical quantity it is and WHERE it applies.\n"
        f"  scope_kind must be one of: {scope_kinds_list}.\n"
        "  - global: no phase/body needed (e.g. gravity g).\n"
        "  - body_constant: needs body (e.g. mass m of body 1).\n"
        "  - state: a quantity at a specific checkpoint. Needs phase, body.\n"
        "  - segment: a quantity over an interval. Needs from_phase, to_phase, body.\n"
        '  Shape: {{"symbol": "vy", "scope_kind": "state", "phase": "p0", '
        '"body": 1, "value": 20, "unit": "m/s"}}\n'
        '  Shape: {{"symbol": "dt", "scope_kind": "segment", "from_phase": "p0", '
        '"to_phase": "p1", "body": 1}}\n'
        '  Shape: {{"symbol": "g", "scope_kind": "global", '
        '"value": 10, "unit": "m/s^2"}}\n\n'

        "- goal: ONE scoped quantity object describing what the exercise asks to find.\n"
        "  Same scope_kind rules as givens, but without value/unit.\n"
        '  Shape: {{"symbol": "dt", "scope_kind": "segment", '
        '"from_phase": "p0", "to_phase": "p2", "body": 1}}\n\n'

        "- interactions: optional array of cross-body interactions (default empty).\n"
        "  Only include when the statement describes two or more bodies meeting, "
        "overtaking, or encountering each other at the same position.\n"
        "  Allowed type values: encounter, overtake.\n"
        "  axes: position coordinates shared at interaction. "
        'Use ["x"] for 1D motion, ["y"] for vertical, ["x","y"] for 2D.\n'
        "  Do not add interactions for single-body exercises or when no interaction "
        "is described in the statement.\n"
        '  Shape: {{"type": "encounter", "phase": "p1", '
        '"bodies": [1, 2], "axes": ["x"]}}\n\n'

        "=== Extraction rules ===\n\n"
        "- These teacher statements are primarily written in Greek school terminology.\n"
        "- Prioritize Greek wording such as 'λείο οριζόντιο δάπεδο', 'χωρίς τριβές', "
        "'τριβή', 'τραχύ δάπεδο', 'συνισταμένη δύναμη', 'κανονική δύναμη', and 'βάρος'.\n"
        "- English words are secondary helpers; do not ignore explicit Greek surface/friction wording.\n"
        "- Preserve the teacher-facing symbol text (v0, theta, y0, etc.) — "
        "do NOT rewrite symbols into canonical ids.\n"
        "- Extract numeric values and units only when explicitly present.\n"
        "- If a value or unit is missing, omit it instead of guessing.\n"
        "- When a launch statement gives an initial height, prefer the school "
        "symbol y0 over free-form labels like height.\n"
        "- x and x0 are POSITIONS at a checkpoint -> use scope_kind: \"state\" with a phase.\n"
        "- dx is DISPLACEMENT over an interval -> use scope_kind: \"segment\" with from_phase and to_phase.\n"
        "- Similarly: y and y0 are positions (state), dy is vertical displacement (segment).\n"
        "- Never confuse position (where the body IS) with displacement (how far it MOVED).\n"
        "- If the statement says 'starts at position x=...' or 'is at x=...', emit x/x0 "
        "as scope_kind: 'state', never as dx.\n"
        "- If the statement gives a HEIGHT or a vertical LOCATION (e.g. 'from height 30 m', "
        "'at height 10 m', 'reaches the ground'), prefer y/y0 as state quantities, not dy.\n"
        "- For statements like 'falls from height 30 m to the ground', emit y0=30 at p0 and "
        "use an impact checkpoint; do NOT encode the 30 m as dy=+30.\n"
        "- If the statement says the body has descended or fallen some vertical distance and you "
        "must encode it as dy, respect the platform sign convention: downward dy is negative.\n"
        "- Platform convention: if a single-body statement does not specify an initial position, "
        "assume body 1 starts at the axes origin and emit x0=0 and y0=0 at p0.\n"
        "- In a horizontal launch the launch velocity is purely horizontal -> "
        "use symbol \"vx\" (or \"v0\"), NOT \"vm\". "
        "\"vm\" is only for the magnitude of a velocity that has both x and y components "
        "(e.g. at impact in oblique/horizontal launch).\n"
        "- In purely vertical single-body motion (free fall, vertical throw), "
        "when the statement asks for the body's velocity at a checkpoint, use "
        "\"vy\", NOT \"vm\".\n"
        "- Reserve \"vm\" for statements that explicitly ask for the magnitude/speed "
        "(e.g. 'speed', 'magnitude', Greek 'metron taxytitas') or for cases where "
        "both x and y velocity components are present.\n"
        "- Example: 'find the velocity after it has fallen 10 m' -> use vy at that "
        "checkpoint. Example: 'find the magnitude of the impact speed' -> use vm.\n"
        "- Force components (fx, fny, fnx) are INTERVAL quantities -> "
        "use scope_kind: \"segment\" with from_phase and to_phase. "
        "A force acts over a time interval, it is NOT a body property.\n"
        "- Distinguish force roles carefully in horizontal-force / friction problems.\n"
        "- Use \"fx\" for an applied horizontal force on the body.\n"
        "- Use \"f\" for the friction force magnitude.\n"
        "- Use \"fnx\" for the net/resultant horizontal force on the body.\n"
        "- Never rewrite an applied force \"fx\" into a net/resultant force \"fnx\".\n"
        "- If the statement says a horizontal force is applied, emit fx as a segment given.\n"
        "- If the statement says friction has magnitude 5 N, emit f as a segment given.\n"
        "- If the statement asks for the net/resultant force, emit fnx as the goal, "
        "not fx and not a generic F.\n"
        "- If the statement asks for the friction force, emit f as the goal, "
        "not a generic F.\n"
        "- If the statement gives MULTIPLE collinear forces on the same body, keep them as separate "
        "segment givens using indexed symbols f1, f2, f3, ... in consecutive order.\n"
        "- For Greek wording like 'δύο αντίθετες δυνάμεις F1 και F2 στην ίδια ευθεία', "
        "encode signed collinear terms: choose the first named force as positive, and encode the opposite "
        "force with a negative value (example: f1=+18, f2=-8).\n"
        "- For wording like 'στην ίδια κατεύθυνση', keep the indexed force terms with the same sign.\n"
        "- Do NOT collapse multiple named forces into one generic F. Preserve the separate signed force terms.\n"
        "- If the statement says 'λείο οριζόντιο δάπεδο', 'λεία επιφάνεια', or "
        "'χωρίς τριβές', treat the contact regime as no_friction, NOT rough_surface.\n"
        "- If the statement mentions 'τριβή', 'τραχύ/τραχεία επιφάνεια', or a "
        "coefficient of friction, treat the contact regime as rough_surface, NOT no_friction.\n"
        "- Do NOT classify a smooth-floor statement as rough_surface just because "
        "a horizontal force acts on the body.\n"
        "- In mixed force+motion statements, separate FORCE ANALYSIS from MOTION ANALYSIS "
        "as reasoning layers, but keep them on the SAME physical segment when the forces and "
        "the motion happen over the same time interval.\n"
        "- Do NOT invent an extra checkpoint just because a human solution would first find "
        "the net force and then use Newton/kinematics.\n"
        "- Add a new phase ONLY if the statement describes a real regime change: the force "
        "stops, friction changes, contact changes, acceleration changes, the body loses "
        "contact, or a new event such as impact/apex/encounter happens.\n"
        "- Example: 'force 20 N, friction 5 N, find the velocity after 4 s' should use one "
        "segment p0->p1 with fx, f, m, dt, v0 and goal vx at p1; do NOT split it into one "
        "force segment and then a separate motion segment if the interval is the same.\n"
        "- Mass (m) is a body property -> use scope_kind: \"body_constant\" with body.\n"
        f"{uncertainty_rule}"
        "- Do not infer givens or goals that are not stated, except for the default single-body origin convention above.\n"
        "- Prefer weak extraction over hallucinated completeness.\n"
        "- Do NOT output equations or useful formulas.\n"
        "- Use 'constant_acceleration_shared' ONLY when the statement explicitly says "
        "the acceleration is constant/uniform across the ENTIRE motion (all segments). "
        "Do NOT use it when different segments have different accelerations. "
        "When used, it must appear in ALL regime_segments that share the acceleration.\n\n"

        "=== Examples ===\n\n"

        "Example 1 — Horizontal launch (2 phases):\n"
        "Statement: \"A body is launched horizontally from height 45 m with "
        "velocity 20 m/s. g = 10 m/s^2. Find the horizontal distance (range).\"\n"
        '{"scenario_id":"horizontal_launch","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"impact"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["free_flight","constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,'
        '"value":45,"unit":"m"},'
        '{"symbol":"vx","scope_kind":"state","phase":"p0","body":1,'
        '"value":20,"unit":"m/s"},'
        '{"symbol":"g","scope_kind":"global",'
        '"value":10,"unit":"m/s^2"}],'
        '"goal":{"symbol":"dx","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 2 — Oblique launch full flight (3 phases):\n"
        "Statement: \"A projectile is launched at 20 m/s at 45 degrees. "
        "g = 10 m/s^2. Find the total time of flight.\"\n"
        '{"scenario_id":"oblique_launch","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"apex"},'
        '{"phase_id":"p2","event":"same_level_return"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["free_flight","constant_acceleration"]},'
        '{"from_phase":"p1","to_phase":"p2",'
        '"tags":["free_flight","constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,'
        '"value":20,"unit":"m/s"},'
        '{"symbol":"theta","scope_kind":"state","phase":"p0","body":1,'
        '"value":45,"unit":"deg"},'
        '{"symbol":"g","scope_kind":"global",'
        '"value":10,"unit":"m/s^2"}],'
        '"goal":{"symbol":"dt","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p2","body":1}}\n\n'

        "Example 3 — 1D kinematics constant acceleration (2 phases):\n"
        "Statement: \"A car starts from rest and accelerates at 5 m/s^2 "
        "for 10 s. Find the displacement.\"\n"
        '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,'
        '"value":0,"unit":"m/s"},'
        '{"symbol":"a","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"m/s^2"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":10,"unit":"s"}],'
        '"goal":{"symbol":"dx","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 4 — 1D uniform motion (constant velocity, 2 phases):\n"
        "Statement: \"A car moves at constant velocity 20 m/s "
        "for 5 s. Find the displacement.\"\n"
        '{"scenario_id":"kinematics_1d_uniform","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["uniform_velocity"]}],'
        '"givens":['
        '{"symbol":"v","scope_kind":"state","phase":"p0","body":1,'
        '"value":20,"unit":"m/s"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"s"}],'
        '"goal":{"symbol":"dx","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 5 — Free fall (drop from height, 2 phases):\n"
        "Statement: \"A body is dropped from rest at height 20 m with "
        "g = 10 m/s^2. Find the time to hit the ground.\"\n"
        '{"scenario_id":"free_fall","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"impact"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["free_flight","constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"y0","scope_kind":"state","phase":"p0","body":1,'
        '"value":20,"unit":"m"},'
        '{"symbol":"vy0","scope_kind":"state","phase":"p0","body":1,'
        '"value":0,"unit":"m/s"},'
        '{"symbol":"g","scope_kind":"global",'
        '"value":10,"unit":"m/s^2"}],'
        '"goal":{"symbol":"dt","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 6 — 1D kinematics with constant acceleration across multiple intervals (3 phases):\n"
        "Statement: \"A body moves with constant acceleration. At t=5s its velocity "
        "is 15 m/s, and after another 5s it becomes 25 m/s. Find the initial velocity.\"\n"
        '{"scenario_id":"","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"},'
        '{"phase_id":"p2","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["constant_acceleration","constant_acceleration_shared"]},'
        '{"from_phase":"p1","to_phase":"p2",'
        '"tags":["constant_acceleration","constant_acceleration_shared"]}],'
        '"givens":['
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"s"},'
        '{"symbol":"v","scope_kind":"state","phase":"p1","body":1,'
        '"value":15,"unit":"m/s"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p1",'
        '"to_phase":"p2","body":1,"value":5,"unit":"s"},'
        '{"symbol":"v","scope_kind":"state","phase":"p2","body":1,'
        '"value":25,"unit":"m/s"}],'
        '"goal":{"symbol":"v0","scope_kind":"state",'
        '"phase":"p0","body":1}}\n\n'

        "Example 7 — 1D kinematics with initial position (2 phases):\n"
        "Statement: \"A body starts at position x=100 m with velocity 5 m/s "
        "and constant acceleration 2 m/s^2. After 10 s, find its position.\"\n"
        '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"x0","scope_kind":"state","phase":"p0","body":1,'
        '"value":100,"unit":"m"},'
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,'
        '"value":5,"unit":"m/s"},'
        '{"symbol":"a","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":2,"unit":"m/s^2"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":10,"unit":"s"}],'
        '"goal":{"symbol":"x","scope_kind":"state",'
        '"phase":"p1","body":1}}\n\n'

        "Example 8 — 1D dynamics with force (Newton's 2nd law, 2 phases):\n"
        "Statement: \"A body starts from rest and a constant force Fx=4 N "
        "is applied. Its mass is m=2 kg. Find the velocity after 5 s.\"\n"
        '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,'
        '"value":0,"unit":"m/s"},'
        '{"symbol":"fx","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":4,"unit":"N"},'
        '{"symbol":"m","scope_kind":"body_constant","body":1,'
        '"value":2,"unit":"kg"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"s"}],'
        '"goal":{"symbol":"v","scope_kind":"state",'
        '"phase":"p1","body":1}}\n\n'

        "Example 8b — Rough surface resultant force (2 phases):\n"
        "Statement: \"Σε σώμα μάζας 5 kg ασκείται οριζόντια δύναμη 20 N σε τραχύ "
        "οριζόντιο δάπεδο. Η τριβή έχει μέτρο 5 N. Να βρεθεί η συνισταμένη δύναμη "
        "που ασκείται στο σώμα.\"\n"
        '{"scenario_id":"horizontal_rough_surface","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"start"},'
        '{"phase_id":"p1","event":"end"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["contact","rough_surface"]}],'
        '"givens":['
        '{"symbol":"m","scope_kind":"body_constant","body":1,'
        '"value":5,"unit":"kg"},'
        '{"symbol":"fx","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":20,"unit":"N"},'
        '{"symbol":"f","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"N"}],'
        '"goal":{"symbol":"fnx","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 8c — Mixed force and motion on the same segment (2 phases):\n"
        "Statement: \"Ένα σώμα ξεκινά από την ηρεμία σε τραχύ οριζόντιο δάπεδο. "
        "Ασκείται πάνω του οριζόντια δύναμη 20 N, η τριβή έχει μέτρο 5 N "
        "και η μάζα του είναι 5 kg. Να βρεθεί η ταχύτητα μετά από 4 s.\"\n"
        '{"scenario_id":"horizontal_rough_surface","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"start"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["contact","rough_surface","constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,'
        '"value":0,"unit":"m/s"},'
        '{"symbol":"m","scope_kind":"body_constant","body":1,'
        '"value":5,"unit":"kg"},'
        '{"symbol":"fx","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":20,"unit":"N"},'
        '{"symbol":"f","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"N"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":4,"unit":"s"}],'
        '"goal":{"symbol":"vx","scope_kind":"state",'
        '"phase":"p1","body":1}}\n\n'

        "Example 8d — Smooth horizontal floor in Greek wording (2 phases):\n"
        "Statement: \"Σε σώμα μάζας 2 kg ασκείται οριζόντια σταθερή δύναμη F=10 N. "
        "Το σώμα κινείται σε λείο οριζόντιο δάπεδο. Να βρεθεί η επιτάχυνση του σώματος.\"\n"
        '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["contact","no_friction","constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"m","scope_kind":"body_constant","body":1,'
        '"value":2,"unit":"kg"},'
        '{"symbol":"fx","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":10,"unit":"N"}],'
        '"goal":{"symbol":"ax","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 8e — Opposite collinear forces in Greek wording (2 phases):\n"
        "Statement: \"Σε σώμα μάζας 5 kg ασκούνται στην ίδια ευθεία δύο αντίθετες "
        "δυνάμεις F1=18 N και F2=8 N. Να βρεθεί η επιτάχυνση του σώματος.\"\n"
        '{"scenario_id":"kinematics_1d_const_accel","body_count":1,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"after_given_time"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["constant_acceleration","no_friction"]}],'
        '"givens":['
        '{"symbol":"m","scope_kind":"body_constant","body":1,'
        '"value":5,"unit":"kg"},'
        '{"symbol":"f1","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":18,"unit":"N"},'
        '{"symbol":"f2","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":-8,"unit":"N"}],'
        '"goal":{"symbol":"ax","scope_kind":"segment",'
        '"from_phase":"p0","to_phase":"p1","body":1}}\n\n'

        "Example 9 — Two-body encounter (1D, 2 phases):\n"
        "Statement: \"Two bodies start simultaneously. Body 1 starts from rest "
        "with acceleration 5 m/s^2. Body 2 starts with velocity 20 m/s and "
        "acceleration 2 m/s^2. After 10 s they are at the same position. "
        "Find body 2's velocity at that time.\"\n"
        '{"scenario_id":"kinematics_1d_const_accel","body_count":2,'
        '"phase_events":['
        '{"phase_id":"p0","event":"launch"},'
        '{"phase_id":"p1","event":"encounter"}],'
        '"regime_segments":['
        '{"from_phase":"p0","to_phase":"p1",'
        '"tags":["constant_acceleration"]}],'
        '"givens":['
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":1,'
        '"value":0,"unit":"m/s"},'
        '{"symbol":"a","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":5,"unit":"m/s^2"},'
        '{"symbol":"dt","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":1,"value":10,"unit":"s"},'
        '{"symbol":"v0","scope_kind":"state","phase":"p0","body":2,'
        '"value":20,"unit":"m/s"},'
        '{"symbol":"a","scope_kind":"segment","from_phase":"p0",'
        '"to_phase":"p1","body":2,"value":2,"unit":"m/s^2"}],'
        '"goal":{"symbol":"v","scope_kind":"state",'
        '"phase":"p1","body":2},'
        '"interactions":['
        '{"type":"encounter","phase":"p1",'
        '"bodies":[1,2],"axes":["x"]}]}\n\n'

        f"{_build_corrections_section(scenario_hint, regime_tag_hints, max_corrections, correction_store_path)}"
        f"Statement:\n{statement_text.strip()}"
    )


def _build_corrections_section(
    scenario_hint: str,
    regime_tag_hints: tuple[str, ...],
    max_corrections: int,
    correction_store_path: str | None,
) -> str:
    """Build the dynamic corrections section, or empty string if none apply."""
    if max_corrections <= 0:
        return ""

    relevant = find_relevant_corrections(
        scenario_id=scenario_hint,
        regime_tags=regime_tag_hints,
        max_results=max_corrections,
        store_path=correction_store_path,
    )
    if not relevant:
        return ""

    correction_blocks = "\n\n".join(
        format_correction_for_prompt(c) for c in relevant
    )
    return (
        "=== Common mistakes to avoid ===\n\n"
        "The following are real mistakes from previous extractions. "
        "Study them and avoid making the same errors.\n\n"
        f"{correction_blocks}\n\n"
    )
