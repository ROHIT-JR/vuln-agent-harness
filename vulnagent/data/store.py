"""Save and load trajectories as one JSON file per run."""

from pathlib import Path

from vulnagent.data.models import Trajectory


def save_trajectory(traj: Trajectory, directory: str | Path) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{traj.run_id}.json"
    path.write_text(traj.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def load_trajectory(path: str | Path) -> Trajectory:
    return Trajectory.model_validate_json(Path(path).read_text(encoding="utf-8"))
