"""Prompt-building helpers for future LLM-based statement extraction.

These functions produce plain strings that will eventually be sent to
an LLM to extract structured metadata from a physics problem statement.
No API calls happen here — this is purely template construction.

Design intent:
- Strongly constrain the future model to use only the current scenario
  vocabulary and return structured JSON
- Prevent the model from solving the problem or inventing new scenario ids
- Keep prompt management simple and explicit for now
"""

from __future__ import annotations

from prototype.path_discovery.scenarios import get_all_scenario_ids


def build_system_prompt() -> str:
    """Return the system-level instruction block for statement extraction.

    This prompt constrains the LLM to:
    - classify into known scenarios only
    - return structured JSON only
    - not solve the physics problem
    - not invent new scenario ids or quantity symbols
    """
    scenario_ids = get_all_scenario_ids()
    scenario_list = "\n".join(f"  - {sid}" for sid in scenario_ids)

    return (
        "You are a physics problem classifier for a high-school tutoring system.\n"
        "\n"
        "Your job is to read a physics problem statement and extract structured\n"
        "metadata for the deterministic solving engine.  You must NOT solve the\n"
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
        "3. Identify the goal — the single quantity the problem asks to find.\n"
        "   Return it as one canonical symbol from the list above.\n"
        "\n"
        "4. If the problem requires skill families beyond the scenario default\n"
        "   (e.g. a dynamics problem that also needs kinematics for a follow-up),\n"
        "   list them in allowed_skill_codes.\n"
        "\n"
        "5. Return ONLY the structured JSON described below.\n"
        "   Do NOT include explanations, solutions, or commentary.\n"
        "\n"
        "6. If you cannot confidently classify the problem, set confidence\n"
        "   to a low value (e.g. 0.1–0.3) and use the closest scenario.\n"
    )


def describe_output_schema() -> str:
    """Return a human-readable description of the expected JSON output shape.

    This is intended to be appended to the system prompt or included in
    the user message to guide the LLM's structured output.
    """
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
