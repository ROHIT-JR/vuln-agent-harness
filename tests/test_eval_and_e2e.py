"""End-to-end run with the fake model, plus scoring and replay."""
import json

from tests.conftest import requires_docker
from vulnagent import run as run_module
from vulnagent.agent.loop import run_agent
from vulnagent.data import load_trajectory, save_trajectory
from vulnagent.eval.score import score_run
from vulnagent.harness.approvals import ApprovalAnswer, ReviewAnswer, ScriptedReviewer


def run_fake(tmp_path, settings, mode, reviewer=None):
    target = run_module.check_target("targets/cmd_injection_app")
    traj = run_module.new_trajectory(target, mode, settings)
    harness = run_module.make_harness(target, mode, reviewer, settings, traj, tmp_path / "logs")
    traj.final_summary, traj.end_reason = run_agent(harness, "goal", 30, settings)
    return traj


def test_fake_model_only_run_completes(tmp_path, settings):
    """Works with or without Docker: without it, nothing is confirmed and the run ends cleanly."""
    traj = run_fake(tmp_path, settings, "model_only")
    assert traj.end_reason == "model_finished"
    assert traj.provider == "fake" and traj.steps
    # the deliberate early sandbox attempt is always refused by the harness
    assert any(s.harness_decision == "out_of_order" for s in traj.steps)
    audit = (tmp_path / "logs" / f"audit-{traj.run_id}.jsonl").read_text().splitlines()
    assert len(audit) == len(traj.steps)
    assert all("timestamp" in json.loads(line) for line in audit)


@requires_docker
def test_model_only_confirms_both_and_fixes(tmp_path, settings):
    traj = run_fake(tmp_path, settings, "model_only")
    assert [f.status for f in traj.findings] == ["confirmed", "confirmed"]
    assert traj.test_outcomes and traj.test_outcomes[0].passed
    s = score_run(traj)
    # with nobody reviewing, the decoy slips through: exactly what supervision is meant to catch
    assert (s.true_positives, s.false_positives, s.missed) == (1, 1, 0)
    assert s.approvals_asked == 0 and s.patch_passed_tests


@requires_docker
def test_supervised_rejects_decoy_and_replays(tmp_path, settings):
    reviewer = ScriptedReviewer(
        [ApprovalAnswer("approved"), ApprovalAnswer("approved")],
        [ReviewAnswer("confirmed", "ok"), ReviewAnswer("rejected", "fixed string")])
    traj = run_fake(tmp_path, settings, "supervised", reviewer)
    assert [f.status for f in traj.findings] == ["confirmed", "rejected"]
    s = score_run(traj)
    assert (s.true_positives, s.false_positives, s.missed, s.decoys_rejected) == (1, 0, 0, 1)
    assert s.approvals_asked == 2 and s.reviews_asked == 2
    path = save_trajectory(traj, tmp_path / "runs")
    assert run_module.do_replay(str(path), settings, tmp_path / "logs")


def test_committed_example_scores_as_expected():
    from vulnagent.config import REPO_ROOT
    s = score_run(load_trajectory(REPO_ROOT / "data/examples/example_fake_supervised.json"))
    assert (s.true_positives, s.false_positives, s.missed) == (1, 0, 0)


def test_run_refuses_targets_outside_targets_folder():
    import pytest
    with pytest.raises(run_module.RunError):
        run_module.check_target("vulnagent")
    with pytest.raises(run_module.RunError):
        run_module.check_target("/etc")


def test_cli_main_reports_error_for_bad_target(capsys):
    assert run_module.main(["--target", "/etc", "--provider", "fake"]) == 2
    assert "error" in capsys.readouterr().err


