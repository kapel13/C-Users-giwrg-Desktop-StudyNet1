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
    assert "Contract version: submission_evaluation.v1" in captured.out
    assert "Match kind: exact" in captured.out
    assert "Outcome code: correct_complete" in captured.out
    assert "συμπυκνώνει" in captured.out
    assert "Trace blocks:" in captured.out
    assert "Anchor 2 [matched/composed/correct_composed]" in captured.out
