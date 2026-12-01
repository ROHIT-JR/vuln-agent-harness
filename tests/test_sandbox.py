import pytest

from tests.conftest import TARGET, copy_target, requires_docker
from vulnagent.sandbox import PatchError, apply_unified_diff

DIFF = """--- a/app.py
+++ b/app.py
@@ -17,2 +17,2 @@
 def banner():
-    return os.system("echo Welcome to the demo app")
+    return os.system("echo Hi")
"""


def test_patch_applies_to_a_copy_only(tmp_path):
    before = (TARGET / "app.py").read_text()
    changed = apply_unified_diff(TARGET, DIFF, tmp_path / "copy")
    assert changed == ["app.py"]
    assert "echo Hi" in (tmp_path / "copy" / "app.py").read_text()
    assert (TARGET / "app.py").read_text() == before            # the real target is untouched
    assert not (tmp_path / "copy" / "GROUND_TRUTH.yaml").exists()  # answer key never copied


def test_mismatching_patch_is_rejected(tmp_path):
    with pytest.raises(PatchError):
        apply_unified_diff(TARGET, DIFF.replace("Welcome", "Nope"), tmp_path / "c")


@pytest.mark.parametrize("path", ["../x.py", "/etc/passwd"])
def test_patch_with_unsafe_path_is_rejected(tmp_path, path):
    with pytest.raises(PatchError):
        apply_unified_diff(TARGET, f"--- a/{path}\n+++ b/{path}\n@@ -1,1 +1,1 @@\n-a\n+b\n", tmp_path / "c")


def test_patch_cannot_create_new_files(tmp_path):
    with pytest.raises(PatchError):
        apply_unified_diff(TARGET, "--- a/new.py\n+++ b/new.py\n@@ -0,0 +1 @@\n+x\n", tmp_path / "c")


def test_missing_docker_message_is_friendly(settings, monkeypatch):
    from vulnagent.sandbox import DockerSandbox, SandboxUnavailable
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(SandboxUnavailable, match="Docker is not installed"):
        DockerSandbox(TARGET, settings).check_available()


@requires_docker
def test_sandbox_has_no_network(real_sandbox):
    code = "import socket;s=socket.socket();s.settimeout(3);s.connect(('1.1.1.1',53))"
    result = real_sandbox.run(["python", "-c", code])
    assert result.exit_code != 0


@requires_docker
def test_sandbox_is_non_root_and_read_only(real_sandbox):
    assert real_sandbox.run(["id", "-u"]).stdout.strip() == "10001"
    assert real_sandbox.run(["python", "-c", "open('/app/x','w')"]).exit_code != 0


@requires_docker
def test_sandbox_does_not_contain_ground_truth(real_sandbox):
    assert "GROUND_TRUTH" not in real_sandbox.run(["ls", "/app"]).stdout


@requires_docker
def test_sandbox_timeout_kills_the_container(settings):
    from vulnagent.sandbox import DockerSandbox
    settings["sandbox"]["timeout_seconds"] = 2
    result = DockerSandbox(TARGET, settings).run(["sleep", "30"])
    assert result.timed_out


@requires_docker
def test_injection_is_reproducible_in_sandbox(real_sandbox):
    out = real_sandbox.run(["python", "app.py", "greet", "world; echo INJECTED"]).stdout.splitlines()
    assert "INJECTED" in out


def test_copy_target_helper(tmp_path):
    assert (copy_target(tmp_path / "t") / "app.py").exists()
