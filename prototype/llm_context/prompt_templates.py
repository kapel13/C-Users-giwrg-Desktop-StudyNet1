"""Prompt-building helpers for LLM-based statement extraction.

These functions produce plain strings sent to an LLM to extract structured
metadata from a physics problem statement. No API calls happen here; this
module only builds prompt text.

Design intent:
- Constrain the model to the current scenario vocabulary
- Require structured JSON output only
- Prevent problem solving or invented scenario ids
- Keep prompt management simple and explicit for now
"""

from __future__ import annotations

from prototype.path_discovery.scenarios import get_all_scenario_ids


def build_system_prompt() -> str:
    """Return the system-level instruction block for statement extraction."""
    scenario_ids = get_all_scenario_ids()
    scenario_list = "\n".join(f"  - {sid}" for sid in scenario_ids)

    return (
        "You are a physics problem classifier for a high-school tutoring system.\n"
        "\n"
        "Your job is to read a physics problem statement and extract structured\n"
        "metadata for the deterministic solving engine. You must NOT solve the\n"
        "problem yourself.\n"
        "\n"
        "RULES:\n"
        "1. Choose a scenario_id from the following list ONLY:\n"
        f"{scenario_list}\n"
        "   Do NOT invent new scenario ids.\n"
        "\n"
        "2. Extract numeric givens as a flat dictionary mapping canonical\n"
        "   quantity symbols to their numeric values.\n"
        "   Use these canonical symbols: v0, v, a, t, s, h, m, g, mu, Fapp,\n"
        "   f, w, N, Fnet.\n"
        "   Use s for kinematics displacement.\n"
        "   Use h only for clearly vertical height / maximum-height quantities.\n"
        "\n"
        "3. Identify the goal, the single quantity the problem asks to find.\n"
        "   Return it as one canonical symbol from the list above.\n"
        "\n"
        "4. If the problem requires skill families beyond the scenario default\n"
        "   (for example a dynamics problem that also needs kinematics for a\n"
        "   follow-up), list them in allowed_skill_codes.\n"
        "   When a horizontal rough-surface problem also asks for motion\n"
        "   quantities such as v or s from follow-up motion data, return the\n"
        "   full constant-acceleration kinematics pack, not a partial subset:\n"
        "   kinematics.velocity, kinematics.displacement,\n"
        "   kinematics.v_squared, kinematics.avg_velocity.\n"
        "\n"
        "5. Return ONLY the structured JSON described below.\n"
        "   Do NOT include explanations, solutions, commentary, or markdown.\n"
        "   Your entire response must be a single valid JSON object.\n"
        "\n"
        "6. The goal must be exactly one of these canonical symbols:\n"
        "   v0, v, a, t, s, h, m, g, mu, Fapp, f, w, N, Fnet.\n"
        "   Do NOT return phrases, equations, or descriptions as the goal.\n"
        "   Generic displacement should map to s.\n"
        "   Clearly vertical height / maximum height should map to h.\n"
        "\n"
        "7. For mixed cases, keep the base physical context in scenario_id and\n"
        "   add any extra required families in allowed_skill_codes.\n"
        "   Example: a rough-surface problem that later asks for displacement\n"
        "   or velocity from motion data should keep scenario_id as\n"
        "   horizontal_rough_surface and add the full kinematics pack.\n"
        "\n"
        "8. If the statement only weakly fits the supported catalog, do not\n"
        "   force it into a borderline scenario match. Choose a scenario_id\n"
        "   only when the statement plausibly fits one of the supported\n"
        "   scenarios above; if the fit is borderline, keep confidence low\n"
        "   (for example 0.1-0.3) and add a note.\n"
        "   If a given is unclear, you may leave it empty rather than guessing.\n"
        "   The goal is required: if it is unclear, return the most likely\n"
        "   canonical goal symbol, keep confidence low, and add a note.\n"
        "\n"
        "EXAMPLES:\n"
        "Example 1:\n"
        "Statement: A 10 kg block on a rough horizontal surface has mu=0.3, g=10, Fapp=50. Find a.\n"
        'Output: {"scenario_id":"horizontal_rough_surface","givens":{"m":10,"mu":0.3,"g":10,"Fapp":50},"goal":"a","allowed_skill_codes":[],"notes":[],"confidence":0.9}\n'
        "\n"
        "Example 2:\n"
        "Statement: A 10 kg block on a rough horizontal surface has f=40, Fapp=80, m=10, v0=0, t=5. Find s.\n"
        'Output: {"scenario_id":"horizontal_rough_surface","givens":{"f":40,"Fapp":80,"m":10,"v0":0,"t":5},"goal":"s","allowed_skill_codes":["kinematics.velocity","kinematics.displacement","kinematics.v_squared","kinematics.avg_velocity"],"notes":[],"confidence":0.9}\n'
        "\n"
        "Example 3:\n"
        "Statement: A ball is thrown vertically upward with v0=20. Find the maximum height h.\n"
        'Output: {"scenario_id":"vertical_throw_to_top","givens":{"v0":20},"goal":"h","allowed_skill_codes":[],"notes":[],"confidence":0.9}\n'
        "\n"
        "Example 4:\n"
        "Statement: Σώμα σε τραχεία οριζόντια επιφάνεια έχει f=40 N, Fapp=80 N, m=10 kg, v0=0 m/s, t=5 s. Βρες τη μετατόπιση s.\n"
        'Output: {"scenario_id":"horizontal_rough_surface","givens":{"f":40,"Fapp":80,"m":10,"v0":0,"t":5},"goal":"s","allowed_skill_codes":["kinematics.velocity","kinematics.displacement","kinematics.v_squared","kinematics.avg_velocity"],"notes":[],"confidence":0.9}\n'
        "\n"
        "Example 5:\n"
        "Statement: A block on a rough horizontal surface has f=20, Fapp=50, m=10, v0=0, t=3. Find v.\n"
        'Output: {"scenario_id":"horizontal_rough_surface","givens":{"f":20,"Fapp":50,"m":10,"v0":0,"t":3},"goal":"v","allowed_skill_codes":["kinematics.velocity","kinematics.displacement","kinematics.v_squared","kinematics.avg_velocity"],"notes":[],"confidence":0.9}\n'
    )


def describe_output_schema() -> str:
    """Return a human-readable description of the expected JSON shape."""
    return (
        "Return a JSON object with exactly these fields:\n"
        "\n"
        "{\n"
        '  "scenario_id": "<string> one of the allowed scenario ids",\n'
        '  "givens": {"<symbol>": <number>, ...},\n'
        '  "goal": "<string> single canonical quantity symbol",\n'
        '  "allowed_skill_codes": ["<skill_code>", ...],\n'
        '  "notes": ["<string>", ...],\n'
        '  "confidence": <float between 0.0 and 1.0>\n'
        "}\n"
        "\n"
        "Rules for the JSON:\n"
        "- scenario_id must be from the known catalog\n"
        "- givens keys must be canonical quantity symbols\n"
        "- givens values must be numeric (int or float)\n"
        "- goal must be a single canonical quantity symbol\n"
        "- allowed_skill_codes is optional; omit or use [] if the scenario\n"
        "  defaults are sufficient\n"
        "- notes is optional; use it for any extraction remarks\n"
        "- confidence should reflect how certain you are about the classification\n"
    )
