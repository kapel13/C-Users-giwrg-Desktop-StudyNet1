"""Application-level path-tree generation tests."""

from __future__ import annotations

from prototype_v2.exercise.fixtures import get_fixture_exercise
from prototype_v2.path_discovery.application.use_cases.generate_path_tree import (
    generate_path_tree,
)


def test_generate_path_tree_use_case_builds_teacher_paths_for_fixture():
    exercise = get_fixture_exercise("oblique_at_time_find_dy")

    path_tree = generate_path_tree(exercise)

    assert len(path_tree.paths) > 0
    assert any(
        path.signature == "proj_decomp_y_p0 -> oblique_time_constraint_ay_free_flight_p0_p1 -> proj_disp_update_y_p0_p1"
        for path in path_tree.paths
    )
