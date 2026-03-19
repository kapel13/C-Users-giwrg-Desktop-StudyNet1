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
        "   Use these canonical symbols: v0, v, a, t, s, m, g, mu, Fapp,\n"
        "   f, w, N, Fnet.\n"
        "\n"
        "3. Identify the goal, the single quantity the problem asks to find.\n"
        "   Return it as one canonical symbol from the list above.\n"
        "\n"
        "4. If the problem requires skill families beyond the scenario default\n"
        "   (for example a dynamics problem that also needs kinematics for a\n"
        "   follow-up), list them in allowed_skill_codes.\n"
        "\n"
        "5. Return ONLY the structured JSON described below.\n"
        "   Do NOT include explanations, solutions, commentary, or markdown.\n"
        "   Your entire response must be a single valid JSON object.\n"
        "\n"
        "6. The goal must be exactly one of these canonical symbols:\n"
        "   v0, v, a, t, s, m, g, mu, Fapp, f, w, N, Fnet.\n"
        "   Do NOT return phrases, equations, or descriptions as the goal.\n"
        "\n"
        "7. If you cannot confidently classify the problem, still choose one\n"
        "   scenario_id from the list above, set confidence to a low value\n"
        "   (for example 0.1-0.3), and do NOT invent aliases or substitute ids.\n"
        "   If a given or goal is unclear, leave it empty rather than guessing.\n"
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
