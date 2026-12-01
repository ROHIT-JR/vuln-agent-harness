"""The shape of a saved run (a "trajectory").

If you change these models, bump SCHEMA_VERSION and re-run
`python -m vulnagent.data.export_schema` to refresh data/schema/.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION = "0.1"

Stage = Literal[
    "target_understanding",
    "vulnerability_hypothesis",
    "evidence_collection",
    "sandbox_validation",
    "expert_review",
    "patch_generation",
    "repair_testing",
]
# The order the harness expects work to happen in.
STAGES: list[str] = list(Stage.__args__)  # type: ignore[attr-defined]


class Approval(BaseModel):
    """A human (or automatic) decision about one risky action."""

    decision: Literal["approved", "rejected", "more_evidence", "auto_approved"]
    reviewer: str
    reason: str = ""
    seconds_taken: float = 0.0  # a rough measure of expert burden


class Step(BaseModel):
    """One tool request from the agent and what the harness did with it."""

    index: int
    timestamp: datetime
    stage: Stage
    reasoning: str = ""  # what the model said before calling the tool, if anything
    tool: str
    tool_input: dict[str, Any]
    harness_decision: Literal["allowed", "denied", "out_of_order", "invalid", "rejected", "error"]
    harness_message: str = ""
    result_summary: str = ""
    approval: Approval | None = None
    evidence_refs: list[str] = Field(default_factory=list)  # e.g. "step:3"


class Finding(BaseModel):
    """A claim that there is a vulnerability. Not true until validated and reviewed."""

    id: str
    file: str
    line: int
    cwe: str
    description: str
    status: Literal["unverified", "confirmed", "rejected"] = "unverified"
    evidence_refs: list[str] = Field(default_factory=list)
    sandbox_steps: list[int] = Field(default_factory=list)


class ExpertReview(BaseModel):
    finding_id: str
    verdict: Literal["confirmed", "rejected", "more_evidence"]
    reason: str = ""
    reviewer: str
    automatic: bool = False  # True in model_only mode: nobody actually looked
    seconds_taken: float = 0.0


class Patch(BaseModel):
    id: str
    finding_id: str
    diff: str
    reason: str
    evidence: str


class RepairOutcome(BaseModel):
    patch_id: str
    passed: bool
    exit_code: int
    output_excerpt: str = ""


class Trajectory(BaseModel):
    schema_version: str = SCHEMA_VERSION
    run_id: str
    started_at: datetime
    finished_at: datetime | None = None
    mode: Literal["supervised", "model_only"]
    provider: str
    model_name: str
    target: str
    goal: str
    steps: list[Step] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    reviews: list[ExpertReview] = Field(default_factory=list)
    patches: list[Patch] = Field(default_factory=list)
    test_outcomes: list[RepairOutcome] = Field(default_factory=list)
    final_summary: str = ""
    end_reason: Literal["model_finished", "step_limit", "aborted", ""] = ""
