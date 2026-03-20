"""Pytest configuration for path discovery tests.

Adds --show-paths flag: prints detailed path info as a summary after all tests.

Usage:
    pytest prototype/path_discovery/ --show-paths
    pytest prototype/path_discovery/ --show-paths -k vertical_throw
"""

import pytest

from prototype.path_discovery.debug_utils import print_tree
from prototype.path_discovery.engine import discover_exercise_paths
from prototype.path_discovery.exercises import get_all_exercises
from prototype.path_discovery.skill_rules import get_all_skill_variants


def pytest_addoption(parser):
    parser.addoption(
        "--show-paths",
        action="store_true",
        default=False,
        help="Print detailed path info (method, formulas, steps) after tests",
    )


def pytest_terminal_summary(terminalreporter, config):
    if not config.getoption("--show-paths"):
        return

    variants = get_all_skill_variants()
    exercises = get_all_exercises()

    terminalreporter.section("Path Discovery — Detailed Paths")
    for ex in exercises:
        tree = discover_exercise_paths(ex, variants)
        terminalreporter.write(f"\n{'=' * 70}\n")
        terminalreporter.write(f"Exercise: {ex.id}\n")
        print_tree(tree, writer=terminalreporter.write)
