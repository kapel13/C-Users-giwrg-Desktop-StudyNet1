"""
Deterministic text normalization for student solution lines.

Converts unicode math notation to ASCII equivalents so that
regex patterns only need to match one canonical form.
"""

from __future__ import annotations

import re


def normalize_line(text: str) -> str:
    """Normalize a single line of student text.

    Operations (in order):
    1. Strip leading/trailing whitespace
    2. Unicode minus (−, U+2212) → ASCII hyphen-minus (-)
    3. Multiplication signs (·, ×) → *
    4. Superscript ² → ^2
    5. Subscript ₀ → 0
    6. Subscript ₁ → 1, ₂ → 2 (common subscripts)
    7. Collapse repeated whitespace to single space
    """
    s = text.strip()

    # Unicode minus → ASCII minus
    s = s.replace("\u2212", "-")   # − (minus sign)
    s = s.replace("\u2013", "-")   # – (en dash, sometimes used as minus)

    # Multiplication signs → *
    s = s.replace("\u00b7", "*")   # · (middle dot)
    s = s.replace("\u00d7", "*")   # × (multiplication sign)
    s = s.replace("\u22c5", "*")   # ⋅ (dot operator)

    # Superscript ² → ^2
    s = s.replace("\u00b2", "^2")

    # Subscript digits
    s = s.replace("\u2080", "0")   # ₀
    s = s.replace("\u2081", "1")   # ₁
    s = s.replace("\u2082", "2")   # ₂

    # Collapse repeated whitespace
    s = re.sub(r"\s+", " ", s)

    return s
