"""CLI entrypoint for prototype_v2 path-tree generation."""

from __future__ import annotations

import argparse

from prototype_v2.exercise.fixtures import get_fixture_exercise, list_fixture_exercises
from prototype_v2.path_discovery.application.use_cases.generate_path_tree import (
    generate_path_tree,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a teacher path tree for one fixture exercise.")
    parser.add_argument("exercise_id", help="Fixture exercise id")
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Maximum number of path signatures to print",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        exercise = get_fixture_exercise(args.exercise_id)
    except ValueError as exc:
        parser.error(str(exc))

    path_tree = generate_path_tree(exercise)
    print(f"Exercise: {exercise.id}")
    print(f"Scenario: {exercise.scenario_id}")
    print(f"Paths: {len(path_tree.paths)}")
    for path in path_tree.paths[: args.limit]:
        print(path.signature)
    if len(path_tree.paths) > args.limit:
        print(f"... ({len(path_tree.paths) - args.limit} more paths)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
