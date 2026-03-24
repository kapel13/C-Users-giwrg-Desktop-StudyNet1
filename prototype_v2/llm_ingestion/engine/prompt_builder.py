"""Prompt builders for statement-to-structured-context extraction."""

from __future__ import annotations

from prototype_v2.subject_modules.physics.domain.scenario import SCENARIOS


def _registered_scenarios_text() -> str:
    return ", ".join(sorted(SCENARIOS))


def build_statement_ingestion_prompt(
    statement_text: str,
    *,
    restrict_to_registered_scenarios: bool = True,
) -> str:
    """Build a strict prompt for extracting scenario/givens/goal hints."""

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
            "If none fits confidently, you may return a short descriptive scenario hint instead of forcing a registered id.\n"
        )
        uncertainty_rule = (
            "- If the scenario is unclear, prefer an empty scenario_id or a short descriptive hint over an invented registered id.\n"
        )

    return (
        "Read the physics exercise statement and return JSON only.\n\n"
        "Required JSON shape:\n"
        '{\n'
        '  "scenario_id": "",\n'
        '  "body_count": 1,\n'
        '  "phase_count": 0,\n'
        '  "givens": [],\n'
        '  "goal": ""\n'
        '}\n\n'
        "Field rules:\n"
        f"{scenario_rule}"
        "- body_count: conservative integer estimate; default to 1 when unclear.\n"
        "- phase_count: conservative integer estimate; default to 0 when unclear.\n"
        '- givens: array of symbols or objects like {"symbol":"y0","value":20,"unit":"m"}. '
        "Prefer objects when numeric values or units are explicitly present.\n"
        '- goal: plain symbol string such as "t", "x", "dy", or "vy". Use an empty string when missing.\n\n'
        "Extraction rules:\n"
        "- Preserve the teacher-facing symbol text instead of rewriting it into scoped canonical ids.\n"
        "- Extract numeric values and units only when explicitly present in the statement.\n"
        "- If a value or unit is missing, leave it missing instead of guessing.\n"
        "- When a launch statement gives an initial height, prefer the school symbol y0 over free-form labels like height.\n"
        f"{uncertainty_rule}"
        "- Do not infer givens or goals that are not stated.\n"
        "- Prefer weak extraction over hallucinated completeness.\n\n"
        "Example:\n"
        '{"scenario_id":"horizontal_launch","body_count":1,"phase_count":2,'
        '"givens":[{"symbol":"y0","value":20,"unit":"m"},{"symbol":"g","value":10,"unit":"m/s^2"}],'
        '"goal":"t"}\n\n'
        f"Statement:\n{statement_text.strip()}"
    )
