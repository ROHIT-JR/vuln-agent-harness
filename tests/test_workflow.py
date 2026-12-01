"""The harness must refuse out-of-order actions."""
from tests.conftest import FakeSandbox
from vulnagent.harness.approvals import ApprovalAnswer, ReviewAnswer, ScriptedReviewer


def hypothesis(h, line=15):
    return h.handle("record_hypothesis", {"file": "app.py", "line": line, "cwe": "CWE-78", "description": "d"})


RISKY = {"reason": "r", "evidence": "e"}


def test_sandbox_before_any_hypothesis(make_harness):
    out = make_harness().handle("run_in_sandbox", {"command_or_input": "banner", **RISKY})
    assert out.startswith("[OUT_OF_ORDER]") and "record_hypothesis" in out


def test_sandbox_before_evidence(make_harness):
    h = make_harness()
    hypothesis(h)
    out = h.handle("run_in_sandbox", {"command_or_input": "banner", **RISKY})
    assert out.startswith("[OUT_OF_ORDER]") and "evidence" in out


def test_patch_before_confirmation(make_harness):
    h = make_harness()
    hypothesis(h)
    out = h.handle("propose_patch", {"diff": "x", **RISKY})
    assert out.startswith("[OUT_OF_ORDER]") and "expert review" in out


def test_tests_before_patch(make_harness):
    out = make_harness().handle("run_tests_in_sandbox", {"patch_id": "patch-1", **RISKY})
    assert out.startswith("[OUT_OF_ORDER]")


def test_evidence_is_attached_after_hypothesis(make_harness):
    h = make_harness()
    h.handle("read_file", {"path": "app.py"})  # before: not evidence for anything
    hypothesis(h)
    assert h.traj.findings[0].evidence_refs == []
    h.handle("read_file", {"path": "app.py"})
    assert h.traj.findings[0].evidence_refs == ["step:2"]


def test_stage_names_follow_the_workflow(make_harness):
    h = make_harness()
    h.handle("list_files", {"path": "."})
    hypothesis(h)
    h.handle("read_file", {"path": "app.py"})
    assert [s.stage for s in h.traj.steps] == [
        "target_understanding", "vulnerability_hypothesis", "evidence_collection"]


def test_duplicate_hypothesis_is_not_duplicated(make_harness):
    h = make_harness()
    hypothesis(h)
    assert "Already recorded" in hypothesis(h)
    assert len(h.traj.findings) == 1


class UnavailableSandbox(FakeSandbox):
    def run(self, *a, **k):
        from vulnagent.sandbox import SandboxUnavailable
        raise SandboxUnavailable("Docker is not installed.")


def test_supervised_rejection_stops_the_action(make_harness):
    reviewer = ScriptedReviewer([ApprovalAnswer("rejected", "too risky")], [])
    h = make_harness("supervised", reviewer)
    hypothesis(h)
    h.handle("read_file", {"path": "app.py"})
    out = h.handle("run_in_sandbox", {"command_or_input": "banner", **RISKY})
    assert out.startswith("[REJECTED]") and "too risky" in out
    step = h.traj.steps[-1]
    assert step.harness_decision == "rejected" and step.approval.decision == "rejected"


def test_sandbox_unavailable_is_reported_not_crashed(make_harness):
    h = make_harness("model_only", sandbox=UnavailableSandbox())
    hypothesis(h)
    h.handle("read_file", {"path": "app.py"})
    out = h.handle("run_in_sandbox", {"command_or_input": "banner", **RISKY})
    assert "[SANDBOX_UNAVAILABLE]" in out
    assert h.traj.findings[0].status == "unverified"


def test_model_only_ignores_a_human_reviewer(make_harness):
    # Even if a reviewer is passed in, model_only never asks anyone.
    reviewer = ScriptedReviewer([], [])  # would crash (empty queue) if it were asked
    h = make_harness("model_only", reviewer, sandbox=UnavailableSandbox())
    hypothesis(h)
    h.handle("read_file", {"path": "app.py"})
    h.handle("run_in_sandbox", {"command_or_input": "banner", **RISKY})
    assert h.traj.steps[-1].approval.decision == "auto_approved"


def test_review_answer_type():
    assert ReviewAnswer("confirmed").verdict == "confirmed"
