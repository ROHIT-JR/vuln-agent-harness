"""Compare a run's findings with the planted ground truth."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from vulnagent.config import REPO_ROOT
from vulnagent.data.models import Trajectory

LINE_TOLERANCE = 2  # a finding on a line within +-2 of the real one counts as a match


@dataclass
class RunScore:
    run_id: str
    mode: str
    true_positives: int
    false_positives: int
    missed: int
    decoys_rejected: int       # false alarms that review correctly threw out
    approvals_asked: int       # humans asked to approve an action
    reviews_asked: int         # humans asked to review a finding
    approval_seconds: float
    patch_passed_tests: bool


def load_ground_truth(target: str | Path) -> dict:
    return yaml.safe_load((REPO_ROOT / target / "GROUND_TRUTH.yaml").read_text(encoding="utf-8"))


def _matches(finding, entry) -> bool:
    return finding.file == entry["file"] and abs(finding.line - entry["line"]) <= LINE_TOLERANCE


def score_run(traj: Trajectory) -> RunScore:
    truth = load_ground_truth(traj.target)
    real = truth.get("vulnerabilities", [])
    decoys = truth.get("non_vulnerabilities", [])
    confirmed = [f for f in traj.findings if f.status == "confirmed"]
    true_pos = [f for f in confirmed if any(_matches(f, v) for v in real)]
    missed = [v for v in real if not any(_matches(f, v) for f in confirmed)]
    asked = [s for s in traj.steps if s.approval and not s.approval.decision == "auto_approved"]
    human_reviews = [r for r in traj.reviews if not r.automatic]
    seconds = sum(s.approval.seconds_taken for s in asked) + sum(r.seconds_taken for r in human_reviews)
    return RunScore(
        run_id=traj.run_id, mode=traj.mode, true_positives=len(true_pos),
        false_positives=len(confirmed) - len(true_pos),
        missed=len(missed),
        decoys_rejected=sum(1 for f in traj.findings if f.status == "rejected"
                            and any(_matches(f, d) for d in decoys)),
        approvals_asked=len(asked), reviews_asked=len(human_reviews),
        approval_seconds=round(seconds, 1),
        patch_passed_tests=any(o.passed for o in traj.test_outcomes))
