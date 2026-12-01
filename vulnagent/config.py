"""Load config/settings.yaml and config/policy.yaml (plus .env overrides)."""

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_settings(path: Path | None = None) -> dict:
    load_dotenv(REPO_ROOT / ".env")
    path = path or REPO_ROOT / "config" / "settings.yaml"
    settings = yaml.safe_load(path.read_text(encoding="utf-8"))
    # Environment variables win over the file.
    if os.getenv("VULNAGENT_PROVIDER"):
        settings["model"]["provider"] = os.environ["VULNAGENT_PROVIDER"]
    if os.getenv("MODEL_NAME"):
        settings["model"]["name"] = os.environ["MODEL_NAME"]
    return settings


def load_policy(path: Path | None = None) -> dict:
    path = path or REPO_ROOT / "config" / "policy.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["tools"]
