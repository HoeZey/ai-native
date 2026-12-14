#!/usr/bin/env python3
"""Fail when the catalog's text still names Cursor.

Run: python3 scripts/check-cursor-terms.py

Scope. Every file under skills/, plus README.md and REFERENCES.md, read as UTF-8.
The pattern is the exact regex on the first command line of
context/features/claude-port/inventory.md (PRD Success criteria, Package).

Exempt, and nothing else: upgrade's migration code, which has to name the Cursor
files it deletes.

- skills/ai-native-upgrade/scripts/upgrade.py, the whole file.
- skills/ai-native-upgrade/legacy/, the old Cursor templates upgrade compares against.
- In skills/ai-native-upgrade/SKILL.md, the six backticked paths it names as deleted
  (DELETED_PATHS, the same six scripts/test_consumer_roundtrip.py pins). The same
  line is still checked outside those spans, so prose naming Cursor fails there.

A file that does not decode, or README.md or REFERENCES.md missing, fails by name.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# The exact regex on the first command line of context/features/claude-port/inventory.md.
CURSOR_PATTERN = r"cursor|\.mdc|alwaysApply|Agent mode|Plan mode|IDE|new chat|fresh chat|Task\b"
CURSOR_RE = re.compile(CURSOR_PATTERN)

DOCS = ["README.md", "REFERENCES.md"]
EXEMPT_FILES = {"skills/ai-native-upgrade/scripts/upgrade.py"}
EXEMPT_DIRS = ("skills/ai-native-upgrade/legacy/",)
# Files where only a backticked path of DELETED_PATHS is exempt.
PATH_SPAN_FILES = {"skills/ai-native-upgrade/SKILL.md"}
DELETED_PATHS = (
    ".cursor/rules/<slug>-ai-native-engineering.mdc",
    ".cursor/rules/<slug>-project.mdc",
    ".cursor/rules/graft.mdc",
    ".cursorignore",
    ".cursor/skills/10x-<slug>/",
    ".cursor/mcp.json",
)
CURSOR_PATH_SPAN_RE = re.compile("|".join(f"`{re.escape(p)}`" for p in DELETED_PATHS))
SKIP_DIRS = {"__pycache__"}
SKIP_NAMES = {".DS_Store"}


def cursor_lines(text: str, path_spans_exempt: bool = False) -> list[tuple[int, str]]:
    """(line number, stripped line) for each line the pattern matches."""
    found = []
    for n, line in enumerate(text.split("\n"), 1):
        checked = CURSOR_PATH_SPAN_RE.sub("", line) if path_spans_exempt else line
        if CURSOR_RE.search(checked):
            found.append((n, line.strip()))
    return found


def is_exempt_file(rel: str) -> bool:
    return rel in EXEMPT_FILES or rel.startswith(EXEMPT_DIRS)


def run(root: Path) -> int:
    problems: list[str] = []

    def scan(path: Path) -> None:
        rel = path.relative_to(root).as_posix()
        if is_exempt_file(rel):
            return
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as e:
            problems.append(f"{rel}: not UTF-8 text, so it was not checked ({e.reason} at byte {e.start})")
            return
        except OSError as e:
            problems.append(f"{rel}: could not be read ({e.strerror or e})")
            return
        for n, snippet in cursor_lines(text, rel in PATH_SPAN_FILES):
            problems.append(f"{rel}:{n}: Cursor term: {snippet[:100]}")

    skills = root / "skills"
    if not skills.is_dir():
        problems.append("skills: folder is missing")
    else:
        files = (
            p for p in skills.rglob("*")
            if p.is_file() and p.name not in SKIP_NAMES and not SKIP_DIRS & set(p.relative_to(root).parts)
        )
        for path in sorted(files):
            scan(path)
    for name in DOCS:
        path = root / name
        if path.is_file():
            scan(path)
        else:
            problems.append(f"{name}: file is missing")

    for line in problems:
        print(f"FAIL {line}")
    if not problems:
        print(f"ok: no Cursor term in skills/, {', '.join(DOCS)} (upgrade's migration code exempt)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(run(Path(__file__).resolve().parents[1]))
