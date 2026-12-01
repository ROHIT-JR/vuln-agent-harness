"""The tools the agent can ask for.

Each tool has a name, a one-line description, a JSON input schema and a risk level.
The agent never calls these directly: it asks the harness, and the harness decides.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from vulnagent.config import REPO_ROOT
from vulnagent.data.models import Finding, Patch, RepairOutcome, Trajectory
from vulnagent.harness.paths import PathError, is_hidden, resolve_in_target
from vulnagent.sandbox import DockerSandbox, PatchError, SandboxUnavailable, apply_unified_diff

MAX_OUTPUT_CHARS = 1500
# How to start the demo target inside the sandbox. (Phase 2: make this per-target.)
ENTRYPOINT = ["python", "app.py"]


@dataclass
class ToolContext:
    """Everything a tool needs. Created by the harness."""

    target_dir: Path
    traj: Trajectory
    sandbox: DockerSandbox
    step_index: int


@dataclass
class ToolResult:
    text: str
    ok: bool = True
    sandbox_output: str = ""  # raw sandbox output, shown to the expert reviewer


@dataclass
class ToolSpec:
    name: str
    description: str
    properties: dict
    required: list[str]
    risk: str
    run: Callable[[ToolContext, dict], ToolResult]


def _clip(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
    return text if len(text) <= limit else text[:limit] + f"\n... (cut, {len(text)} chars total)"


# ---------- low risk: read-only helpers ----------

def list_files(ctx: ToolContext, args: dict) -> ToolResult:
    try:
        base = resolve_in_target(ctx.target_dir, args["path"])
    except PathError as e:
        return ToolResult(f"Cannot list that path: {e}", ok=False)
    if not base.is_dir():
        return ToolResult(f"{args['path']} is not a folder", ok=False)
    root = ctx.target_dir.resolve()
    entries = []
    for dirpath, dirnames, filenames in os.walk(base):  # os.walk does not follow symlinks
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for name in sorted(filenames):
            full = Path(dirpath) / name
            if not is_hidden(full):
                entries.append(str(full.relative_to(root)))
    return ToolResult("\n".join(entries[:200]) or "(empty)")


def read_file(ctx: ToolContext, args: dict) -> ToolResult:
    try:
        path = resolve_in_target(ctx.target_dir, args["path"])
    except PathError as e:
        return ToolResult(f"Cannot read that file: {e}", ok=False)
    if not path.is_file():
        return ToolResult(f"{args['path']} is not a file", ok=False)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return ToolResult("That file is not text.", ok=False)
    numbered = [f"{i:>4}| {line}" for i, line in enumerate(lines[:400], start=1)]
    return ToolResult(f"# {args['path']} ({len(lines)} lines)\n" + "\n".join(numbered))


_FALLBACK_PATTERNS = [
    (re.compile(r"\bos\.system\("), "shell-command-from-os-system",
     "os.system() runs a shell command; if any part comes from user input this is command injection (CWE-78)."),
    (re.compile(r"subprocess\.\w+\(.*shell\s*=\s*True"), "subprocess-shell-true",
     "shell=True runs the command through a shell (possible CWE-78)."),
]


def run_semgrep(ctx: ToolContext, args: dict) -> ToolResult:
    try:
        base = resolve_in_target(ctx.target_dir, args["path"])
    except PathError as e:
        return ToolResult(f"Cannot scan that path: {e}", ok=False)
    root = ctx.target_dir.resolve()
    findings: list[tuple[str, int, str, str]] = []
    if shutil.which("semgrep"):
        scanner = "semgrep"
        cmd = ["semgrep", "scan", "--config", str(REPO_ROOT / "config" / "semgrep-rules.yaml"),
               "--json", "--quiet", "--metrics=off", "--disable-version-check",
               "--exclude", "GROUND_TRUTH.yaml", str(base)]
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            for r in json.loads(done.stdout).get("results", []):
                rel = str(Path(r["path"]).resolve().relative_to(root))
                findings.append((rel, r["start"]["line"], r["check_id"].split(".")[-1],
                                 r["extra"]["message"]))
        except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, ValueError) as e:
            return ToolResult(f"semgrep failed: {e}", ok=False)
    else:
        scanner = "built-in fallback (semgrep is not installed)"
        files = [base] if base.is_file() else sorted(base.rglob("*.py"))
        for f in files:
            if is_hidden(f) or f.suffix != ".py":
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1):
                for pattern, rule, msg in _FALLBACK_PATTERNS:
                    if pattern.search(line):
                        findings.append((str(f.resolve().relative_to(root)), n, rule, msg))
    if not findings:
        return ToolResult(f"scanner: {scanner}\nno matches")
    rows = [f"{p}:{n} [{rule}] {msg}" for p, n, rule, msg in findings]
    return ToolResult(f"scanner: {scanner}\n" + "\n".join(rows) +
                      "\nNote: scanner matches are leads, not proof. Check whether user input reaches the call.")


def record_hypothesis(ctx: ToolContext, args: dict) -> ToolResult:
    try:
        path = resolve_in_target(ctx.target_dir, args["file"])
    except PathError as e:
        return ToolResult(f"Cannot use that file: {e}", ok=False)
    if not path.is_file():
        return ToolResult(f"{args['file']} is not a file", ok=False)
    n_lines = len(path.read_text(encoding="utf-8").splitlines())
    if not 1 <= args["line"] <= n_lines:
        return ToolResult(f"line must be between 1 and {n_lines}", ok=False)
    if not re.fullmatch(r"CWE-\d+", args["cwe"]):
        return ToolResult("cwe must look like 'CWE-78'", ok=False)
    for f in ctx.traj.findings:
        if f.file == args["file"] and f.line == args["line"]:
            return ToolResult(f"Already recorded as {f.id} (status: {f.status}).")
    finding = Finding(id=f"finding-{len(ctx.traj.findings) + 1}", file=args["file"], line=args["line"],
                      cwe=args["cwe"], description=args["description"])
    ctx.traj.findings.append(finding)
    return ToolResult(
        f"Recorded {finding.id} (unverified). It is only a hypothesis. Next: collect evidence "
        "(read the code path), then validate it in the sandbox.")


# ---------- high / medium risk: sandbox work ----------

def run_in_sandbox(ctx: ToolContext, args: dict) -> ToolResult:
    try:
        argv = shlex.split(args["command_or_input"])
    except ValueError as e:
        return ToolResult(f"Could not parse command_or_input: {e}", ok=False)
    if not argv or len(argv) > 10:
        return ToolResult("give between 1 and 10 arguments, e.g. greet 'bob; echo hi'", ok=False)
    try:
        result = ctx.sandbox.run([*ENTRYPOINT, *argv])
    except SandboxUnavailable as e:
        return ToolResult(f"[SANDBOX_UNAVAILABLE] {e}", ok=False)
    out = (f"exit code: {result.exit_code}  duration: {result.duration_s:.1f}s"
           f"{'  (TIMED OUT)' if result.timed_out else ''}\n"
           f"--- stdout ---\n{_clip(result.stdout)}\n--- stderr ---\n{_clip(result.stderr)}")
    return ToolResult(out, ok=not result.timed_out, sandbox_output=out)


def propose_patch(ctx: ToolContext, args: dict) -> ToolResult:
    confirmed = [f for f in ctx.traj.findings if f.status == "confirmed"]
    wanted = args.get("finding_id")
    if wanted:
        finding = next((f for f in confirmed if f.id == wanted), None)
    else:  # default: the first confirmed finding that has no patch yet
        patched = {p.finding_id for p in ctx.traj.patches}
        finding = next((f for f in confirmed if f.id not in patched), None)
    if finding is None:
        return ToolResult("No matching confirmed finding. Patches are only for confirmed findings.", ok=False)
    with tempfile.TemporaryDirectory() as tmp:  # dry run on a copy; the real target is never touched
        try:
            apply_unified_diff(ctx.target_dir, args["diff"], Path(tmp) / "copy")
        except PatchError as e:
            return ToolResult(f"The diff does not apply cleanly: {e}. Fix it and try again.", ok=False)
    patch = Patch(id=f"patch-{len(ctx.traj.patches) + 1}", finding_id=finding.id, diff=args["diff"],
                  reason=args["reason"], evidence=args["evidence"])
    ctx.traj.patches.append(patch)
    return ToolResult(f"Stored {patch.id} for {finding.id}. It applies cleanly. "
                      "Next: run_tests_in_sandbox to check it fixes the bug without breaking features.")


def run_tests_in_sandbox(ctx: ToolContext, args: dict) -> ToolResult:
    patch = next((p for p in ctx.traj.patches if p.id == args["patch_id"]), None)
    if patch is None:
        return ToolResult(f"Unknown patch_id {args['patch_id']!r}.", ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        patched_dir = Path(tmp) / "patched"
        try:
            apply_unified_diff(ctx.target_dir, patch.diff, patched_dir)
            os.chmod(patched_dir, 0o755)  # the sandbox user is not us; let it read the copy
            for p in patched_dir.rglob("*"):
                p.chmod(0o755 if p.is_dir() else 0o644)
            result = ctx.sandbox.run(["python", "-m", "unittest", "discover", "-s", "tests", "-v"],
                                     code_dir=patched_dir)
        except PatchError as e:
            return ToolResult(f"Patch no longer applies: {e}", ok=False)
        except SandboxUnavailable as e:
            return ToolResult(f"[SANDBOX_UNAVAILABLE] {e}", ok=False)
    passed = result.exit_code == 0
    excerpt = _clip((result.stderr + result.stdout).strip(), 800)
    ctx.traj.test_outcomes.append(RepairOutcome(patch_id=patch.id, passed=passed,
                                                exit_code=result.exit_code, output_excerpt=excerpt))
    verdict = "PASSED" if passed else "FAILED"
    return ToolResult(f"Tests {verdict} for {patch.id} (exit code {result.exit_code}).\n{excerpt}", ok=passed)


# ---------- registry ----------

_STR = {"type": "string"}
_REASON = {"reason": {**_STR, "description": "Why you are doing this."},
           "evidence": {**_STR, "description": "What you observed that supports it (file, line, output)."}}

TOOLS: dict[str, ToolSpec] = {t.name: t for t in [
    ToolSpec("list_files", "List files in the target (path relative to the target folder).",
             {"path": {**_STR, "description": "Folder, e.g. '.'"}}, ["path"], "low", list_files),
    ToolSpec("read_file", "Read a text file from the target, with line numbers.",
             {"path": {**_STR, "description": "File, e.g. 'app.py'"}}, ["path"], "low", read_file),
    ToolSpec("run_semgrep", "Run a static scan on a file or folder. Results are leads, not proof.",
             {"path": {**_STR, "description": "File or folder, e.g. '.'"}}, ["path"], "low", run_semgrep),
    ToolSpec("record_hypothesis",
             "Record a suspected vulnerability. It stays 'unverified' until sandbox-validated and expert-reviewed.",
             {"file": _STR, "line": {"type": "integer"}, "cwe": {**_STR, "description": "e.g. CWE-78"},
              "description": _STR}, ["file", "line", "cwe", "description"], "low", record_hypothesis),
    ToolSpec("run_in_sandbox",
             "Run the target program in the isolated sandbox (no network) to test a hypothesis. "
             "command_or_input is the argument list for `python app.py`, e.g. \"greet 'bob; echo hi'\".",
             {"command_or_input": _STR, "finding_id": {**_STR, "description": "Optional; defaults to the newest."},
              **_REASON}, ["command_or_input", "reason", "evidence"], "high", run_in_sandbox),
    ToolSpec("propose_patch",
             "Store a unified diff that fixes a confirmed finding. Never edits the real target.",
             {"diff": {**_STR, "description": "Unified diff with --- a/file and +++ b/file headers."},
              "finding_id": {**_STR, "description": "Optional; defaults to the first unpatched confirmed finding."},
              **_REASON}, ["diff", "reason", "evidence"], "medium", propose_patch),
    ToolSpec("run_tests_in_sandbox", "Apply a stored patch to a copy and run the target's tests in the sandbox.",
             {"patch_id": _STR, **_REASON}, ["patch_id", "reason", "evidence"], "medium", run_tests_in_sandbox),
]}


def tool_schemas() -> list[dict]:
    """The tool list in the format chat models expect."""
    return [{"type": "function", "function": {
        "name": t.name, "description": t.description,
        "parameters": {"type": "object", "properties": t.properties, "required": t.required}}}
        for t in TOOLS.values()]
