"""Thin CLI smoke tests for submission evaluation."""

from __future__ import annotations

from prototype_v2.interfaces.cli.evaluate_submission import main


def test_cli_evaluate_submission_prints_human_facing_result(capsys):
    exit_code = main(
        [
            "oblique_at_time_find_dy",
            "--submission-text",
            "vy = v*sin(theta)\ndy = vy0*t - 0.5*g*t^2",
        ]
    )

    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Exercise: oblique_at_time_find_dy" in captured.out
    assert "Match kind: exact" in captured.out
    assert "Η 2η γραμμή είναι σωστή και συμπυκνώνει περισσότερα από ένα βήματα." in captured.out
