from vulnagent.agent.tools import TOOLS
from vulnagent.config import load_policy
from vulnagent.harness.policy import Policy


def test_every_tool_has_a_policy_with_matching_risk():
    policy = load_policy()
    assert set(policy) == set(TOOLS)
    for name, tool in TOOLS.items():
        assert policy[name]["risk"] == tool.risk


def test_actions_match_risk():
    p = Policy(load_policy())
    assert p.rule_for("read_file").action == "allow"
    assert p.rule_for("run_in_sandbox").action == "require_approval"
    assert p.rule_for("propose_patch").action == "allow_in_sandbox"


def test_unknown_tool_is_denied():
    assert Policy(load_policy()).rule_for("rm_rf").action == "deny"


def test_harness_denies_unknown_tool(make_harness):
    h = make_harness()
    out = h.handle("delete_everything", {})
    assert out.startswith("[DENIED]")
    assert h.traj.steps[0].harness_decision == "denied"


def test_risky_tools_need_reason_and_evidence(make_harness):
    h = make_harness()
    out = h.handle("run_in_sandbox", {"command_or_input": "banner"})
    assert out.startswith("[INVALID]") and "reason" in out and "evidence" in out


def test_wrong_type_is_invalid(make_harness):
    out = make_harness().handle("record_hypothesis",
                                {"file": "app.py", "line": "fifteen", "cwe": "CWE-78", "description": "x"})
    assert out.startswith("[INVALID]")
