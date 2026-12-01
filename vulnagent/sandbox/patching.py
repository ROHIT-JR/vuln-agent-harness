"""Apply a unified diff to a COPY of the target (never to the real folder)."""

import re
import shutil
from pathlib import Path

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class PatchError(Exception):
    """The diff is malformed or does not match the files."""


def _clean_path(raw: str) -> str:
    raw = raw.split("\t")[0].strip()
    for prefix in ("a/", "b/"):
        if raw.startswith(prefix):
            raw = raw[2:]
    if raw.startswith("/") or ".." in Path(raw).parts:
        raise PatchError(f"unsafe path in diff: {raw}")
    return raw


def apply_unified_diff(source_dir: Path, diff: str, dest_dir: Path) -> list[str]:
    """Copy source_dir to dest_dir, apply diff there, return the files changed."""
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    shutil.copytree(
        source_dir, dest_dir, ignore=shutil.ignore_patterns("GROUND_TRUTH.yaml", "__pycache__")
    )
    lines = diff.splitlines()
    changed: list[str] = []
    i = 0
    while i < len(lines):
        if not (lines[i].startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ ")):
            i += 1
            continue
        rel = _clean_path(lines[i + 1][4:])
        target = dest_dir / rel
        if not target.is_file():
            raise PatchError(f"{rel} does not exist in the target (only edits are supported)")
        old = target.read_text(encoding="utf-8").split("\n")
        i += 2
        out: list[str] = []
        pos = 0  # next unread line in `old`
        while i < len(lines) and (m := HUNK.match(lines[i])):
            start = int(m.group(1)) - 1 if int(m.group(2) or 1) else int(m.group(1))
            out.extend(old[pos:start])
            pos = start
            i += 1
            while i < len(lines) and (lines[i] == "" or lines[i][:1] in (" ", "-", "+", "\\")):
                if lines[i].startswith("--- ") and lines[i + 1 : i + 2] and lines[i + 1].startswith("+++ "):
                    break  # start of the next file's header
                tag, text = (lines[i][:1], lines[i][1:]) if lines[i] else (" ", "")
                if tag == " " or tag == "-":
                    if pos >= len(old) or old[pos] != text:
                        raise PatchError(f"{rel}: line {pos + 1} does not match the diff: {text!r}")
                    if tag == " ":
                        out.append(text)
                    pos += 1
                elif tag == "+":
                    out.append(text)
                i += 1
        out.extend(old[pos:])
        target.write_text("\n".join(out), encoding="utf-8")
        changed.append(rel)
    if not changed:
        raise PatchError("no files found in the diff; expected '--- a/file' and '+++ b/file' headers")
    return changed
