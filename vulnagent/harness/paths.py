"""Path safety: the agent may only look inside the target folder."""

import os
from pathlib import Path

# Files the agent must never see (the answer key for our evaluation).
HIDDEN_NAMES = {"ground_truth.yaml"}


class PathError(Exception):
    """The requested path is not allowed. The message is shown to the agent."""


def is_hidden(path: Path) -> bool:
    return path.name.lower() in HIDDEN_NAMES


def resolve_in_target(root: Path, user_path: str) -> Path:
    """Turn a path from the agent into a real path inside `root`, or raise PathError."""
    if not isinstance(user_path, str) or not user_path or "\x00" in user_path:
        raise PathError("path must be a non-empty string")
    if os.path.isabs(user_path) or user_path.startswith(("~", "\\")):
        raise PathError("use a path relative to the target folder, like 'app.py'")
    if ".." in Path(user_path.replace("\\", "/")).parts:
        raise PathError("'..' is not allowed in paths")

    root_real = root.resolve()
    candidate = root_real / user_path
    real = candidate.resolve()  # follows symlinks, so a link pointing outside is caught below
    if real != root_real and root_real not in real.parents:
        raise PathError("that path is outside the target folder")
    # Check both the name the agent typed and where a symlink really leads.
    if is_hidden(candidate) or is_hidden(real):
        raise PathError("that file is not available to the agent")
    return real
