"""Small CLI for manual recognizer checks.

Usage examples:

PowerShell / CMD:
    python prototype\recognizer\run_recognizer.py --text "v = v0 + a*t`nv = 30"

From a file:
    python prototype\recognizer\run_recognizer.py --file sample_solution.txt

Interactive mode:
    python prototype\recognizer\run_recognizer.py
    Paste lines, then finish with Ctrl+Z and Enter on Windows.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from prototype.recognizer.recognizer import SkillRecognizer


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the StudyNet recognizer on student solution text."
    )
    parser.add_argument(
        "--text",
        help="Inline multiline text. Use \\n between lines when typing in the shell.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        help="Path to a UTF-8 text file containing the student solution.",
    )
    return parser.parse_args()


def _load_text(args: argparse.Namespace) -> str:
    if args.text and args.file:
        raise SystemExit("Use either --text or --file, not both.")

    if args.text:
        return args.text.replace("\\n", "\n")

    if args.file:
        return args.file.read_text(encoding="utf-8")

    if not sys.stdin.isatty():
        return sys.stdin.read()

    print("Paste student solution text. Finish with Ctrl+Z then Enter on Windows.")
    return sys.stdin.read()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = _parse_args()
    text = _load_text(args).strip()

    if not text:
        print("No input provided.")
        return 1

    result = SkillRecognizer().recognize_text(text)

    print("Steps:")
    for step in result.steps:
        print(
            f"- line {step.line_no}: kind={step.kind}, status={step.status}, "
            f"variant_id={step.variant_id}, produced={step.produced}, "
            f"linked_to_line={step.linked_to_line}"
        )
        print(f"  raw: {step.raw_text}")
        print(f"  normalized: {step.normalized_text}")
        if step.notes:
            print(f"  notes: {step.notes}")

    print()
    print(f"variant_chain = {result.variant_chain}")
    print(f"unknown_lines = {result.unknown_lines}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
