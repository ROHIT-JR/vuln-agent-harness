import json
from pathlib import Path

import pytest

from vulnagent.config import REPO_ROOT
from vulnagent.data import Trajectory, load_trajectory
from vulnagent.data.export_schema import build_schema
from vulnagent.data.models import SCHEMA_VERSION


def test_committed_schema_is_up_to_date():
    committed = json.loads((REPO_ROOT / "data/schema/trajectory.schema.json").read_text())
    assert committed == build_schema(), "run: python -m vulnagent.data.export_schema"


def test_examples_validate_against_the_models():
    examples = sorted(Path(REPO_ROOT / "data/examples").glob("*.json"))
    assert examples, "commit one example trajectory"
    for path in examples:
        traj = load_trajectory(path)
        assert traj.schema_version == SCHEMA_VERSION


def test_bad_data_is_rejected():
    with pytest.raises(ValueError):
        Trajectory.model_validate({"run_id": "x"})


def test_ground_truth_lines_match_the_target():
    import yaml
    truth = yaml.safe_load((REPO_ROOT / "targets/cmd_injection_app/GROUND_TRUTH.yaml").read_text())
    lines = (REPO_ROOT / "targets/cmd_injection_app/app.py").read_text().splitlines()
    for entry in truth["vulnerabilities"] + truth["non_vulnerabilities"]:
        assert "os.system(" in lines[entry["line"] - 1]
