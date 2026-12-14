#!/usr/bin/env python3
"""SessionStart hook: print the context/INDEX.md front matter of the session's project.

The project is the directory the session started in, or the git repo root above it.

Claude Code adds a SessionStart hook's stdout to the session context, so the
session starts already routed (phase, skill, ticket). Silent, exit 0, when the
file or its front matter is missing. This hook never fails a session start.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

INDEX = Path("context") / "INDEX.md"


def project_dir() -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    try:
        cwd = json.load(sys.stdin).get("cwd")
    except (ValueError, AttributeError, OSError):
        cwd = None
    return Path(cwd or os.getcwd())


def search_path(start: Path) -> list[Path]:
    """The start directory and its parents up to the enclosing git repo's root.

    Outside a git repo only the start directory counts, so an unrelated
    context/INDEX.md higher up is never picked up.
    """
    chain: list[Path] = []
    for directory in (start, *start.parents):
        chain.append(directory)
        if (directory / ".git").exists():
            return chain
    return [start]


def front_matter(text: str) -> list[str] | None:
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() in ("---", "..."):
            return lines[: end + 1]
    return None


def main() -> None:
    for directory in search_path(project_dir()):
        path = directory / INDEX
        if path.is_file():
            block = front_matter(path.read_text(encoding="utf-8", errors="replace"))
            if block:
                print(f"{INDEX.as_posix()} front matter:")
                print("\n".join(block))
            return


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
