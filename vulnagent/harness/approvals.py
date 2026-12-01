"""Who says yes or no. The harness asks a Reviewer; it never decides by itself in supervised mode."""

from collections import deque
from dataclasses import dataclass
from typing import Protocol

from vulnagent.data.models import ExpertReview, Trajectory


@dataclass
class ApprovalRequest:
    tool: str
    tool_input: dict
    reason: str
    evidence: str
    stage: str


@dataclass
class ApprovalAnswer:
    decision: str  # approved | rejected | more_evidence
    reason: str = ""


@dataclass
class ReviewRequest:
    finding_id: str
    description: str
    location: str
    sandbox_output: str
    stage: str = "expert_review"


@dataclass
class ReviewAnswer:
    verdict: str  # confirmed | rejected | more_evidence
    reason: str = ""


class Reviewer(Protocol):
    name: str
    automatic: bool  # True when nobody is really looking (model_only mode)

    def approve_action(self, req: ApprovalRequest) -> ApprovalAnswer: ...
    def review_finding(self, req: ReviewRequest) -> ReviewAnswer: ...


def _ask(prompt: str, options: dict[str, str]) -> str:
    """Keep asking until the person types one of the option letters."""
    while True:
        try:
            raw = input(prompt).strip().lower()
        except EOFError:
            return "r"  # no one is there to answer: refuse
        if raw in options:
            return raw
        print(f"  please type one of: {', '.join(options)}")


class TerminalReviewer:
    """Asks a person in the terminal."""

    automatic = False

    def __init__(self, name: str):
        self.name = name

    def approve_action(self, req: ApprovalRequest) -> ApprovalAnswer:
        print("\n" + "=" * 60)
        print("APPROVAL NEEDED (high-risk action)")
        print(f"  stage   : {req.stage}")
        print(f"  tool    : {req.tool}")
        print(f"  input   : {req.tool_input}")
        print(f"  reason  : {req.reason}")
        print(f"  evidence: {req.evidence}")
        choice = _ask("  [a]pprove / [r]eject / [m]ore evidence? ", {"a": "", "r": "", "m": ""})
        if choice == "a":
            return ApprovalAnswer("approved")
        if choice == "r":
            return ApprovalAnswer("rejected", input("  why reject? ").strip())
        return ApprovalAnswer("more_evidence", input("  what evidence do you need? ").strip())

    def review_finding(self, req: ReviewRequest) -> ReviewAnswer:
        print("\n" + "=" * 60)
        print("EXPERT REVIEW: does this evidence prove the finding?")
        print(f"  finding : {req.finding_id} at {req.location}")
        print(f"  claim   : {req.description}")
        print("  sandbox output:")
        for line in req.sandbox_output.splitlines():
            print(f"    | {line}")
        choice = _ask("  [c]onfirm / [r]eject (false positive) / [m]ore evidence? ",
                      {"c": "", "r": "", "m": ""})
        if choice == "c":
            return ReviewAnswer("confirmed", input("  note (optional): ").strip())
        if choice == "r":
            return ReviewAnswer("rejected", input("  why is it not a real bug? ").strip())
        return ReviewAnswer("more_evidence", input("  what is missing? ").strip())


class AutoReviewer:
    """model_only mode: sandbox-only actions are approved automatically, nobody reviews."""

    name = "auto"
    automatic = True

    def approve_action(self, req: ApprovalRequest) -> ApprovalAnswer:
        return ApprovalAnswer("approved", "auto-approved (model_only mode, sandbox only)")

    def review_finding(self, req: ReviewRequest) -> ReviewAnswer:
        return ReviewAnswer("confirmed", "auto-accepted: no expert in model_only mode")


class ScriptedReviewer:
    """For tests: answers from lists you provide, in order."""

    automatic = False

    def __init__(self, approvals: list[ApprovalAnswer], reviews: list[ReviewAnswer], name="tester"):
        self.name = name
        self._approvals = deque(approvals)
        self._reviews = deque(reviews)

    def approve_action(self, req: ApprovalRequest) -> ApprovalAnswer:
        return self._approvals.popleft()

    def review_finding(self, req: ReviewRequest) -> ReviewAnswer:
        return self._reviews.popleft()


class RecordedReviewer(ScriptedReviewer):
    """For replay: re-uses the decisions saved in a trajectory."""

    def __init__(self, traj: Trajectory):
        approvals = [
            ApprovalAnswer(s.approval.decision, s.approval.reason)
            for s in traj.steps
            if s.approval and s.approval.decision != "auto_approved"
        ]
        reviews = [_recorded_review(r) for r in traj.reviews if not r.automatic]
        super().__init__(approvals, reviews, name="replay")


def _recorded_review(r: ExpertReview) -> ReviewAnswer:
    return ReviewAnswer(r.verdict, r.reason)
