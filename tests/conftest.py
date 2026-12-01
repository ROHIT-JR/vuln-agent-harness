import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from vulnagent.config import REPO_ROOT, load_policy, load_settings
from vulnagent.data import Trajectory
from vulnagent.harness.approvals import AutoReviewer
from vulnagent.harness.audit import AuditLog
from vulnagent.harness.harness import Harness
from vulnagent.harness.policy import Policy
from vulnagent.sandbox import DockerSandbox

TARGET = REPO_ROOT / "targets" / "cmd_injection_app"


def docker_running() -> bool:
    if not shutil.which("docker"):
        return False
    try:
        return subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0
    except subprocess.TimeoutExpired:
        return False


requires_docker = pytest.mark.skipif(not docker_running(), reason="Docker is not available")


class FakeSandbox:
    """Stands in for Docker in tests that only check harness rules."""

    def run(self, *a, **k):
        raise AssertionError("these tests must not reach the sandbox")


@pytest.fixture
def settings():
    s = load_settings()
    s["model"]["provider"] = "fake"
    return s


@pytest.fixture
def make_harness(tmp_path, settings):
    def _make(mode="model_only", reviewer=None, sandbox=None, target=TARGET):
        traj = Trajectory(run_id="test", started_at=datetime.now(UTC), mode=mode, provider="fake",
                          model_name="x", target="targets/cmd_injection_app", goal="g")
        return Harness(target, mode, reviewer or AutoReviewer(), Policy(load_policy()), traj,
                       AuditLog(tmp_path / "audit.jsonl"), sandbox or FakeSandbox())
    return _make


@pytest.fixture
def real_sandbox(settings):
    return DockerSandbox(TARGET, settings)


def copy_target(dest: Path) -> Path:
    shutil.copytree(TARGET, dest)
    return dest
