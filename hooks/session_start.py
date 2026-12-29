#!/usr/bin/env python3
"""SessionStart hook: print the context/INDEX.md front matter of the session's project, and name merged work.

The project is CLAUDE_PROJECT_DIR (the hook's cwd when it is unset), or the git
repo root above it.

Claude Code adds a SessionStart hook's stdout to the session context, so the
session starts already routed (phase, skill, ticket). Silent, exit 0, when the
file or its front matter is missing. This hook never fails a session start.

After the front matter it names the tickets whose work has merged and that are
still open, and the branches merged work left behind, so that the session runs
`10x:close-merged`. A merge usually happens on GitHub, where no session sees it.
The check is local git only (no fetch), in the user checkout only, and gives up
after a few seconds. It changes nothing itself.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

INDEX = Path("context") / "INDEX.md"
MERGED_SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "close-merged" / "scripts"
MERGED_BUDGET = 8  # seconds


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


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


def merged_note(start: Path) -> str:
    """What `10x:close-merged` has to do here, or empty."""
    sys.dont_write_bytecode = True  # the plugin folder is not ours to write in
    sys.path.insert(0, str(MERGED_SCRIPTS))
    import merged

    result = merged.find(start, MERGED_BUDGET)
    if result is None:
        return ""
    found = result[1]
    lines = [f"- {ticket.key} is merged and still open: {evidence}" for ticket, evidence in found.close]
    lines += [f"- {item.branch} is left behind: {item.evidence}" for item in found.leftovers]
    if not lines:
        return ""
    return "\n".join(
        [
            "Merged work to close:",
            *lines,
            "Run the `10x:close-merged` skill before other work, without asking, then go on with the user's request. "
            "Skip it when the request is `/10x:program run`.",
        ]
    )


def main() -> None:
    for directory in search_path(project_dir()):
        path = directory / INDEX
        if path.is_file():
            block = front_matter(path.read_text(encoding="utf-8", errors="replace"))
            if block:
                print(f"{INDEX.as_posix()} front matter:")
                print("\n".join(block), flush=True)
                note = merged_note(directory)
                if note:
                    print(f"\n{note}")
            return


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
