"""Generic parsed-submission contract."""

from __future__ import annotations

from dataclasses import dataclass, field

from prototype_v2.shared_kernel.contracts.student_step import StudentStep


@dataclass(frozen=True)
class ParsedSubmission:
    """Submission split into normalized student steps."""

    steps: tuple[StudentStep, ...] = field(default_factory=tuple)
