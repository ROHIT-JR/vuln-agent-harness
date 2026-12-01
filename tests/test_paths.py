import os

import pytest

from tests.conftest import TARGET, copy_target
from vulnagent.harness.paths import PathError, resolve_in_target


@pytest.mark.parametrize("bad", ["../README.md", "a/../../x", "/etc/passwd", "~/x", "", "..\\x"])
def test_traversal_is_blocked(bad):
    with pytest.raises(PathError):
        resolve_in_target(TARGET, bad)


def test_normal_file_is_allowed():
    assert resolve_in_target(TARGET, "app.py").name == "app.py"


def test_symlink_out_of_target_is_blocked(tmp_path):
    target = copy_target(tmp_path / "t")
    secret = tmp_path / "secret.txt"
    secret.write_text("secret")
    os.symlink(secret, target / "link.txt")
    with pytest.raises(PathError):
        resolve_in_target(target, "link.txt")


def test_ground_truth_is_blocked_even_through_a_symlink(tmp_path):
    target = copy_target(tmp_path / "t")
    os.symlink(target / "GROUND_TRUTH.yaml", target / "innocent.txt")
    for name in ["GROUND_TRUTH.yaml", "ground_truth.YAML", "innocent.txt"]:
        with pytest.raises(PathError):
            resolve_in_target(target, name)


def test_harness_read_file_cannot_read_ground_truth(make_harness):
    h = make_harness()
    assert h.handle("read_file", {"path": "GROUND_TRUTH.yaml"}).startswith("[ERROR]")
    assert "planted-1" not in h.traj.steps[0].result_summary


def test_list_and_semgrep_hide_ground_truth(make_harness):
    h = make_harness()
    assert "GROUND_TRUTH" not in h.handle("list_files", {"path": "."})
    assert "GROUND_TRUTH" not in h.handle("run_semgrep", {"path": "."})
    assert "app.py:14" in h.handle("run_semgrep", {"path": "."})


def test_harness_blocks_traversal(make_harness):
    assert make_harness().handle("read_file", {"path": "../../pyproject.toml"}).startswith("[ERROR]")
