"""Quick visual check — run discovery on all exercises and print results."""

import sys
import io

from prototype.path_discovery.debug_utils import print_tree
from prototype.path_discovery.engine import discover_paths
from prototype.path_discovery.exercises import get_all_exercises
from prototype.path_discovery.skill_rules import get_all_skill_variants


def main():
    # Force UTF-8 output on Windows
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace"
    )

    variants = get_all_skill_variants()

    for ex in get_all_exercises():
        print(f"\n{'='*60}")
        print(f"  Exercise: {ex.id}")
        print(f"{'='*60}")
        tree = discover_paths(ex.givens, ex.goal, variants)
        print_tree(tree)


if __name__ == "__main__":
    main()
