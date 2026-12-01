"""The harness: every tool request from the agent passes through Harness.handle().

Order of checks (the first failure stops the request and the agent is told why):
  1. policy      is the tool known and allowed at all?
  2. arguments   are required fields present? (reason + evidence for risky tools)
  3. workflow    is this action allowed at this point of the 7-stage workflow?
  4. approval    does a human need to say yes?
  5. execute     run the tool, then record everything.
"""

import time
from datetime import UTC, datetime
from pathlib import Path

from vulnagent.agent.tools import TOOLS, ToolContext, ToolResult
from vulnagent.data.models import Approval, ExpertReview, Step, Trajectory
from vulnagent.harness.approvals import ApprovalRequest, AutoReviewer, Reviewer, ReviewRequest
from vulnagent.harness.audit import AuditLog, summarize_input
from vulnagent.harness.policy import Policy

TYPE_NAMES = {"string": str, "integer": int}
RISKY = {"medium", "high"}


class Harness:
    def __init__(self, target_dir: Path, mode: str, reviewer: Reviewer, policy: Policy,
                 traj: Trajectory, audit: AuditLog, sandbox):
        self.target_dir = Path(target_dir)
        self.mode = mode
        # model_only means no human is involved, whatever reviewer was passed in.
        self.reviewer = AutoReviewer() if mode == "model_only" else reviewer
        self.policy = policy
        self.traj = traj
        self.audit = audit
        self.sandbox = sandbox

    # ---------- public ----------

    def handle(self, tool: str, args: dict, reasoning: str = "") -> str:
        """Process one tool request and return the text the agent will see."""
        index = len(self.traj.steps)
        step = Step(index=index, timestamp=datetime.now(UTC), stage=self._stage_for(tool),
                    reasoning=reasoning, tool=tool, tool_input=args, harness_decision="allowed")
        spec, rule = TOOLS.get(tool), self.policy.rule_for(tool)

        if spec is None or rule.action == "deny":
            return self._stop(step, "denied", "[DENIED] This tool is not allowed by the policy.")

        problem = self._check_args(spec, args)
        if problem:
            return self._stop(step, "invalid", f"[INVALID] {problem}")

        problem = self._check_order(tool, args)
        if problem:
            return self._stop(step, "out_of_order", f"[OUT_OF_ORDER] {problem}")

        if rule.action == "require_approval":
            blocked = self._get_approval(step, args)
            if blocked:
                return blocked

        ctx = ToolContext(self.target_dir, self.traj, self.sandbox, index)
        result = spec.run(ctx, args)
        text = result.text
        if not result.ok:
            step.harness_decision = "error"
            text = f"[ERROR] {text}" if not text.startswith("[") else text
        else:
            text = f"[OK] {text}"
            self._after_success(step, tool, args, result)
            if tool == "run_in_sandbox":
                self._record(step, text)
                return text + "\n" + self._expert_review(step, args, result)
        return self._record(step, text)

    # ---------- checks ----------

    def _stage_for(self, tool: str) -> str:
        return {
            "record_hypothesis": "vulnerability_hypothesis",
            "run_in_sandbox": "sandbox_validation",
            "propose_patch": "patch_generation",
            "run_tests_in_sandbox": "repair_testing",
        }.get(tool, "evidence_collection" if self.traj.findings else "target_understanding")

    def _check_args(self, spec, args: dict) -> str | None:
        if not isinstance(args, dict):
            return "arguments must be a JSON object."
        missing = [k for k in spec.required if args.get(k) in (None, "")]
        if missing:
            extra = " High- and medium-risk tools must explain themselves." if spec.risk in RISKY else ""
            return f"Missing required field(s): {', '.join(missing)}.{extra}"
        for key, value in args.items():
            want = TYPE_NAMES.get(spec.properties.get(key, {}).get("type"))
            if want and not isinstance(value, want):
                return f"Field '{key}' must be of type {spec.properties[key]['type']}."
        return None

    def _check_order(self, tool: str, args: dict) -> str | None:
        findings = self.traj.findings
        if tool == "run_in_sandbox":
            finding = self._pick_finding(args.get("finding_id"))
            if finding is None:
                return ("No hypothesis to validate yet. Stage 2 comes first: call record_hypothesis "
                        "(and collect evidence) before using the sandbox.")
            if finding.status != "unverified":
                return f"{finding.id} was already reviewed (status: {finding.status})."
            if not finding.evidence_refs:
                return (f"No evidence collected for {finding.id} yet. Stage 3 first: read the code path "
                        "(read_file / run_semgrep) after recording the hypothesis, then validate it.")
        elif tool == "propose_patch":
            if not any(f.status == "confirmed" for f in findings):
                return ("Patches are only allowed after a finding was validated in the sandbox AND "
                        "approved in expert review. No finding is confirmed yet.")
        elif tool == "run_tests_in_sandbox":
            if not self.traj.patches:
                return "There is no patch to test yet. Call propose_patch first."
        return None

    def _pick_finding(self, finding_id: str | None):
        if finding_id:
            return next((f for f in self.traj.findings if f.id == finding_id), None)
        return self.traj.findings[-1] if self.traj.findings else None

    # ---------- approval and review ----------

    def _get_approval(self, step: Step, args: dict) -> str | None:
        """Returns text for the agent if the action must NOT run, else None."""
        started = time.monotonic()
        req = ApprovalRequest(step.tool, args, args.get("reason", ""), args.get("evidence", ""), step.stage)
        answer = self.reviewer.approve_action(req)
        automatic = self.reviewer.automatic
        step.approval = Approval(
            decision="auto_approved" if automatic else answer.decision,
            reviewer=self.reviewer.name, reason=answer.reason,
            seconds_taken=round(time.monotonic() - started, 2))
        if answer.decision == "approved":
            return None
        what = "wants more evidence before approving" if answer.decision == "more_evidence" else "rejected this action"
        return self._stop(step, "rejected", f"[REJECTED] The reviewer {what}: {answer.reason}")

    def _expert_review(self, sandbox_step: Step, args: dict, result: ToolResult) -> str:
        """Stage 5: after sandbox validation an expert decides whether the finding is real."""
        finding = self._pick_finding(args.get("finding_id"))
        finding.sandbox_steps.append(sandbox_step.index)
        started = time.monotonic()
        req = ReviewRequest(finding.id, finding.description, f"{finding.file}:{finding.line}",
                            result.sandbox_output)
        answer = self.reviewer.review_finding(req)
        automatic = self.reviewer.automatic
        self.traj.reviews.append(ExpertReview(
            finding_id=finding.id, verdict=answer.verdict, reason=answer.reason,
            reviewer=self.reviewer.name, automatic=automatic,
            seconds_taken=round(time.monotonic() - started, 2)))
        if answer.verdict != "more_evidence":
            finding.status = answer.verdict
        finding.evidence_refs.append(f"step:{sandbox_step.index}")  # the sandbox run is evidence too
        label = {"confirmed": "REVIEW_CONFIRMED", "rejected": "REVIEW_REJECTED",
                 "more_evidence": "REVIEW_NEEDS_MORE_EVIDENCE"}[answer.verdict]
        who = "automatic (no expert in model_only mode)" if automatic else self.reviewer.name
        text = f"Expert review of {finding.id}: {label} by {who}. {answer.reason}".strip()
        review_step = Step(
            index=len(self.traj.steps), timestamp=datetime.now(UTC), stage="expert_review",
            tool="expert_review", tool_input={"finding_id": finding.id},
            harness_decision="allowed", harness_message="review requested by harness",
            evidence_refs=[f"step:{sandbox_step.index}"])
        self._record(review_step, text)
        return text

    # ---------- bookkeeping ----------

    def _after_success(self, step: Step, tool: str, args: dict, result: ToolResult) -> None:
        # Reading code after a hypothesis exists counts as evidence for that hypothesis.
        if tool in {"read_file", "run_semgrep"}:
            for f in self.traj.findings:
                if f.status == "unverified" and (tool == "run_semgrep" or args["path"] == f.file):
                    f.evidence_refs.append(f"step:{step.index}")
                    step.evidence_refs.append(f.id)

    def _stop(self, step: Step, decision: str, text: str) -> str:
        step.harness_decision = decision  # type: ignore[assignment]
        step.harness_message = text
        return self._record(step, text)

    def _record(self, step: Step, text: str) -> str:
        step.result_summary = text if len(text) <= 1200 else text[:1200] + "..."
        if step.harness_decision == "allowed" and not step.harness_message:
            step.harness_message = "allowed by policy"
        self.traj.steps.append(step)
        self.audit.write(
            run_id=self.traj.run_id, step=step.index, tool=step.tool,
            input=summarize_input(step.tool_input), decision=step.harness_decision,
            approval=step.approval.decision if step.approval else None,
            outcome=text.splitlines()[0][:200] if text else "")
        return text
