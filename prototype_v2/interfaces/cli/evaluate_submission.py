"""CLI entrypoint for prototype_v2 submission evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path

from prototype_v2.exercise.fixtures import get_fixture_exercise, list_fixture_exercises
from prototype_v2.path_discovery.application.use_cases.generate_path_tree import (
    generate_path_tree,
)
from prototype_v2.shared_kernel.contracts.exercise_context import ExerciseContext
from prototype_v2.submission_evaluation.application.use_cases.evaluate_submission import (
    evaluate_submission,
)


def _support_role_label(role: str) -> str:
    labels = {
        "solve_trail": "ενδιάμεσο βήμα επίλυσης",
        "result_expression": "τελική λυμένη μορφή",
        "result_numeric": "τελικό αριθμητικό αποτέλεσμα",
    }
    return labels.get(role, role)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate one student submission against a fixture exercise.")
    parser.add_argument("exercise_id", help="Fixture exercise id")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--submission-text", help="Inline submission text")
    group.add_argument("--submission-file", help="Path to a UTF-8 text file with the submission")
    return parser


def _read_submission(args: argparse.Namespace) -> str:
    if args.submission_text is not None:
        return args.submission_text
    return Path(args.submission_file).read_text(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        exercise = get_fixture_exercise(args.exercise_id)
    except ValueError as exc:
        parser.error(str(exc))

    submission_text = _read_submission(args)
    path_tree = generate_path_tree(exercise)
    context = ExerciseContext(
        scenario_id=exercise.scenario_id,
        body_count=exercise.scenario.body_count,
        phase_count=exercise.scenario.phase_count,
    )
    feedback = evaluate_submission(submission_text, context, path_tree)

    print(f"Exercise: {exercise.id}")
    print(f"Scenario: {exercise.scenario_id}")
    print(f"Contract version: {feedback.contract_version}")
    print(f"Match kind: {feedback.match_kind}")
    print(f"Outcome code: {feedback.outcome_code}")
    print(f"Matched: {feedback.matched}")
    print(f"Summary: {feedback.summary}")
    for line in feedback.line_feedback:
        print(f"{line.index}. [{line.status}/{line.outcome_code}] {line.message}")
        print(f"   {line.raw_text}")
    if feedback.trace_blocks:
        print("Trace blocks:")
        for block in feedback.trace_blocks:
            print(
                "- Anchor "
                f"{block.anchor_index} [{block.status}/{block.kind}/{block.outcome_code}] {block.summary}"
            )
            print(f"  Base: {block.anchor_raw_text}")
            if block.solve_trail_lines:
                support_indexes = ", ".join(str(item.index) for item in block.solve_trail_lines)
                print(f"  Solve trail: {support_indexes}")
            if block.result_line is not None:
                print(
                    "  Result line: "
                    f"{block.result_line.index} "
                    f"[{_support_role_label(block.result_line.role)}/{block.result_line.outcome_code}]"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
