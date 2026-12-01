"""Command line entry point.

  python -m vulnagent.run --target targets/cmd_injection_app --provider fake --mode model_only
  python -m vulnagent.run --target targets/cmd_injection_app --mode supervised
  python -m vulnagent.run --replay data/runs/<id>.json
"""

import argparse
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

from vulnagent.agent.loop import run_agent
from vulnagent.agent.prompts import GOAL
from vulnagent.config import REPO_ROOT, load_policy, load_settings
from vulnagent.data import Trajectory, load_trajectory, save_trajectory
from vulnagent.harness.approvals import RecordedReviewer, TerminalReviewer
from vulnagent.harness.audit import AuditLog
from vulnagent.harness.harness import Harness
from vulnagent.harness.policy import Policy
from vulnagent.models import ModelError, provider_and_model
from vulnagent.sandbox import DockerSandbox


class RunError(Exception):
    pass


def check_target(target: str) -> Path:
    """The agent may only ever look at folders under targets/."""
    path = Path(target)
    path = (path if path.is_absolute() else Path.cwd() / path).resolve()
    allowed = (REPO_ROOT / "targets").resolve()
    if allowed not in path.parents or not path.is_dir():
        raise RunError(f"--target must be a folder inside {allowed}")
    return path


def make_harness(target_dir: Path, mode: str, reviewer, settings: dict, traj: Trajectory,
                 log_dir: Path) -> Harness:
    audit = AuditLog(log_dir / f"audit-{traj.run_id}.jsonl")
    return Harness(target_dir, mode, reviewer, Policy(load_policy()), traj, audit,
                   DockerSandbox(target_dir, settings))


def new_trajectory(target_dir: Path, mode: str, settings: dict) -> Trajectory:
    provider, model_name = provider_and_model(settings)
    now = datetime.now(UTC)
    rel = target_dir.relative_to(REPO_ROOT)
    return Trajectory(run_id=f"{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}", started_at=now, mode=mode,
                      provider=provider, model_name=model_name, target=str(rel), goal=GOAL)


def do_run(args, settings: dict) -> Path:
    target_dir = check_target(args.target)
    reviewer = TerminalReviewer(settings["reviewer"]["name"])
    traj = new_trajectory(target_dir, args.mode, settings)
    harness = make_harness(target_dir, args.mode, reviewer, settings, traj, Path(args.log_dir))
    print(f"run {traj.run_id}: mode={args.mode} provider={traj.provider} model={traj.model_name}")
    try:
        traj.final_summary, traj.end_reason = run_agent(harness, GOAL, settings["agent"]["max_steps"], settings)
    except KeyboardInterrupt:
        traj.final_summary, traj.end_reason = "Run aborted by the user.", "aborted"
    traj.finished_at = datetime.now(UTC)
    path = save_trajectory(traj, args.runs_dir)
    print_summary(traj, path)
    return path


def print_summary(traj: Trajectory, path: Path) -> None:
    print("\n--- steps ---")
    for s in traj.steps:
        print(f"{s.index:>2} [{s.stage}] {s.tool}: {s.harness_decision}")
    print("\n--- findings ---")
    for f in traj.findings:
        print(f"{f.id}: {f.file}:{f.line} {f.cwe} -> {f.status}")
    print(f"\nagent summary: {traj.final_summary}")
    print(f"saved: {path}")
    print("score it with: python -m vulnagent.eval " + str(path))


def do_replay(path: str, settings: dict, log_dir: Path) -> bool:
    """Re-run the recorded tool calls (not the model) and compare the outcome."""
    old = load_trajectory(path)
    target_dir = check_target(old.target)
    new = Trajectory(run_id=old.run_id + "-replay", started_at=datetime.now(UTC), mode=old.mode,
                     provider=old.provider, model_name=old.model_name, target=old.target, goal=old.goal)
    harness = make_harness(target_dir, old.mode, RecordedReviewer(old), settings, new, log_dir)
    for step in old.steps:
        if step.tool != "expert_review":  # reviews are triggered by the harness itself
            harness.handle(step.tool, step.tool_input, step.reasoning)
    checks = {
        "step decisions": [s.harness_decision for s in old.steps] == [s.harness_decision for s in new.steps],
        "finding statuses": [(f.id, f.status) for f in old.findings] == [(f.id, f.status) for f in new.findings],
        "test outcomes": [(o.patch_id, o.passed) for o in old.test_outcomes] ==
                         [(o.patch_id, o.passed) for o in new.test_outcomes],
    }
    for name, same in checks.items():
        print(f"{'MATCH   ' if same else 'DIFFERENT'} {name}")
    return all(checks.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vulnagent.run", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", help="folder under targets/")
    parser.add_argument("--provider", choices=["fake", "ollama", "api"], help="overrides config/settings.yaml")
    parser.add_argument("--mode", choices=["supervised", "model_only"], default="supervised")
    parser.add_argument("--replay", metavar="TRAJECTORY.json", help="re-run recorded tool calls")
    parser.add_argument("--runs-dir", default=str(REPO_ROOT / "data" / "runs"))
    parser.add_argument("--log-dir", default=str(REPO_ROOT / "logs"))
    args = parser.parse_args(argv)
    settings = load_settings()
    if args.provider:
        settings["model"]["provider"] = args.provider
    try:
        if args.replay:
            return 0 if do_replay(args.replay, settings, Path(args.log_dir)) else 1
        if not args.target:
            parser.error("--target is required (or use --replay)")
        do_run(args, settings)
    except (RunError, ModelError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
