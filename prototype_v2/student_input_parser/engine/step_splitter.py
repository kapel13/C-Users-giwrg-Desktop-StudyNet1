"""Split raw submission text into normalized student steps."""

from __future__ import annotations

from prototype_v2.shared_kernel.contracts.parsed_submission import ParsedSubmission
from prototype_v2.shared_kernel.contracts.student_step import StudentStep


def normalize_step_text(text: str) -> str:
    """Normalize a student line into a small deterministic matching form."""

    normalized = text.strip().lower()
    for source, target in (
        ("\\theta", "theta"),
        ("θ", "theta"),
        ("Î¸", "theta"),
        ("Ï‘", "theta"),
        ("ÃŽÂ¸", "theta"),
        ("μ", "mu"),
        ("µ", "mu"),
        ("₀", "0"),
        ("²", "^2"),
        ("δx", "dx"),
        ("δy", "dy"),
        ("δt", "dt"),
        ("·", "*"),
        ("⋅", "*"),
        ("×", "*"),
        ("Ã‚Â·", "*"),
    ):
        normalized = normalized.replace(source, target)
    normalized = normalized.replace("{", "")
    normalized = normalized.replace("}", "")
    normalized = normalized.replace(" ", "")
    return normalized


def split_submission_steps(submission_text: str) -> ParsedSubmission:
    """Split a multiline submission into non-empty normalized steps."""

    steps: list[StudentStep] = []
    for index, raw_line in enumerate(submission_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        steps.append(
            StudentStep(
                index=index,
                raw_text=stripped,
                normalized_text=normalize_step_text(stripped),
            )
        )

    return ParsedSubmission(steps=tuple(steps))
