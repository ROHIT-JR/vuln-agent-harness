"""Append-only audit log: one JSON line per tool request."""

import json
from datetime import UTC, datetime
from pathlib import Path


class AuditLog:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, **fields) -> None:
        entry = {"timestamp": datetime.now(UTC).isoformat(), **fields}
        # "a" = append only. We never rewrite earlier lines.
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def summarize_input(tool_input: dict, limit: int = 120) -> dict:
    """Shorten long values so the log stays readable."""
    out = {}
    for key, value in tool_input.items():
        text = value if isinstance(value, str) else json.dumps(value)
        out[key] = text if len(text) <= limit else text[:limit] + f"... ({len(text)} chars)"
    return out
