"""Run code in a throwaway Docker container with no network.

Everything risky the agent does (running exploit input, running tests on a
patch) goes through here.
"""

import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path


class SandboxUnavailable(Exception):
    """Docker is missing or not running. The message is written for beginners."""


@dataclass
class SandboxResult:
    stdout: str
    stderr: str
    exit_code: int
    duration_s: float
    timed_out: bool = False


def _docker(args: list[str], timeout: float, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout, **kw)


class DockerSandbox:
    def __init__(self, target_dir: Path, settings: dict):
        self.target_dir = Path(target_dir)
        self.cfg = settings["sandbox"]
        self.image = f"vulnagent-{self.target_dir.name.replace('_', '-')}:latest"
        self._built = False

    def check_available(self) -> None:
        if shutil.which("docker") is None:
            raise SandboxUnavailable(
                "Docker is not installed. Install Docker Desktop (Windows/macOS) or Docker Engine "
                "(Linux), then try again. Everything except sandbox steps works without it."
            )
        try:
            info = _docker(["info"], timeout=20)
        except subprocess.TimeoutExpired:
            info = None
        if info is None or info.returncode != 0:
            raise SandboxUnavailable(
                "Docker is installed but not running. Start Docker Desktop (or "
                "`sudo systemctl start docker` on Linux) and try again."
            )

    def build_image(self) -> None:
        """Build the target's Dockerfile. The build step may use the network (to fetch the
        base image); running the container never does."""
        self.check_available()
        if self._built:
            return
        result = _docker(["build", "-q", "-t", self.image, str(self.target_dir)], timeout=600)
        if result.returncode != 0:
            raise SandboxUnavailable(f"Could not build the sandbox image:\n{result.stderr[-800:]}")
        self._built = True

    def run(self, command: list[str], code_dir: Path | None = None) -> SandboxResult:
        """Run `command` in a fresh container. If code_dir is given it is mounted read-only
        at /app instead of the code baked into the image (used to test patches)."""
        self.build_image()
        name = f"vulnagent-{uuid.uuid4().hex[:10]}"
        args = [
            "run", "--rm", "--name", name,
            "--network", "none",                         # no internet, no local network
            "--memory", str(self.cfg["memory"]),
            "--cpus", str(self.cfg["cpus"]),
            "--pids-limit", str(self.cfg["pids_limit"]),
            "--read-only",                               # container filesystem is read-only
            "--tmpfs", "/tmp:rw,size=16m",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--user", "10001",                           # not root
        ]
        if code_dir is not None:
            args += ["-v", f"{Path(code_dir).resolve()}:/app:ro"]
        args += [self.image, *command]
        timeout = float(self.cfg["timeout_seconds"])
        start = time.monotonic()
        try:
            done = _docker(args, timeout=timeout)
            return SandboxResult(done.stdout, done.stderr, done.returncode, time.monotonic() - start)
        except subprocess.TimeoutExpired:
            _docker(["kill", name], timeout=20)
            return SandboxResult("", f"killed after {timeout:.0f}s timeout", -1,
                                 time.monotonic() - start, timed_out=True)
