"""Quick manual test script for the path discovery engine.

Usage:
    python run_engine.py v0=2 a=3 t=4 goal=v
    python run_engine.py v0=20 a=-10 v=0 goal=s
    python run_engine.py v0=15 g=10 goal=s
"""

import sys

from prototype.path_discovery.debug_utils import print_tree
from prototype.path_discovery.engine import discover_paths
from prototype.path_discovery.skill_rules import get_all_skill_variants


def main():
    if len(sys.argv) < 3:
        print("Usage: python run_engine.py v0=2 a=3 t=4 goal=v")
        sys.exit(1)

    givens = {}
    goal = None

    for arg in sys.argv[1:]:
        key, value = arg.split("=")
        if key == "goal":
            goal = value
        else:
            givens[key] = float(value)

    if goal is None:
        print("Error: missing goal=<quantity>")
        sys.exit(1)

    tree = discover_paths(givens, goal, get_all_skill_variants())
    print_tree(tree)


if __name__ == "__main__":
    main()
