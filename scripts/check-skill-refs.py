#!/usr/bin/env python3
"""Check that catalog text names skills as `/10x:<skill>`.

Run: python3 scripts/check-skill-refs.py

Scope. The owned skill folders, README.md, and REFERENCES.md. Skill folders
another story still rewrites are not in scope.
Move a folder into OWNED_SKILLS when its story lands.

Rules, each reported as `path:line: message`:

1. Skill references. A catalog skill is named only as `/10x:<skill>`.
   - A retired name (10x-engineer, multi-agent-implement, code-review,
     ai-native-init, ai-native-upgrade, ship-ticket) is flagged everywhere,
     prefixed or not.
   - A name with a hyphen, and the two non-English names `tdd` and `wayfinder`,
     are flagged whenever the lowercase word appears without the `/10x:` prefix.
   - The plain English names (qa, research, prototype, handoff, implement,
     program, review, init, upgrade) are flagged only in command form: a
     backticked span that starts with the name (`implement KEY`), or a slash command (/qa). "do some
     research" and "the review order" pass, because a grep cannot tell them from
     the skill. Reviewers still read for them.
   - The old adapter form (/10x-grill-me) is a reference too, and is flagged.
   - The Skill tool takes the name without the slash, so `Skill(10x:<skill>)`
     and "skill `10x:<skill>`" are references too, and pass.
   - Not a reference, so allowed: a folder or file path (skills/tdd/SKILL.md,
     {root}/sprint-planning/README.md, research.md), the frontmatter `name:`
     line, and capitalised words (the headings "TDD", "Wayfinder").
2. Next command. Each phase-exit skill has a `## Next` section that names its
   next `/10x:` command(s), listed in PHASE_EXIT.
3. Retired folders. skills/10x-engineer, skills/code-review, skills/multi-agent-implement,
   skills/ai-native-init, skills/ai-native-upgrade and skills/ship-ticket must not exist.
4. Every file under an owned folder (bar __pycache__ and .DS_Store) is read as UTF-8.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import NamedTuple

PUBLIC = [
    "grill-me", "grill-me-with-docs", "write-a-prd", "to-issues", "wayfinder", "tdd",
    "prototype", "diagnosing-bugs", "qa", "research", "handoff",
    "sprint-planning", "init", "upgrade", "implement", "program", "review", "close-merged",
]
RETIRED = ["10x-engineer", "multi-agent-implement", "code-review", "ai-native-init", "ai-native-upgrade", "ship-ticket"]
RETIRED_FOLDERS = ["10x-engineer", "code-review", "multi-agent-implement", "ai-native-init", "ai-native-upgrade", "ship-ticket"]
# Plain English words: flagged only in command form (see the module docstring).
COMMAND_FORM_ONLY = {"qa", "research", "prototype", "handoff", "implement", "program", "review", "init", "upgrade"}

# Phase-exit skill -> the `/10x:` commands its `## Next` section must name.
PHASE_EXIT = {
    "grill-me": ["write-a-prd"],
    "grill-me-with-docs": ["write-a-prd"],
    "write-a-prd": ["to-issues"],
    "to-issues": ["implement", "program"],
    "wayfinder": ["write-a-prd"],
    "research": ["grill-me"],
    "prototype": ["handoff"],
    "diagnosing-bugs": ["review", "qa"],
    "qa": ["implement"],
    "sprint-planning": ["implement", "program"],
    "handoff": ["write-a-prd"],
}

OWNED_SKILLS = [
    "grill-me", "grill-me-with-docs", "write-a-prd", "to-issues", "wayfinder", "research",
    "prototype", "diagnosing-bugs", "qa", "sprint-planning", "handoff", "tdd", "review",
    "program", "program-plan", "implement", "close-merged",
]
OWNED_FILES = ["README.md", "REFERENCES.md"]

_PUBLIC_ALT = "|".join(sorted(PUBLIC, key=len, reverse=True))
NAME_RE = re.compile(
    r"(?<![\w-])(" + "|".join(sorted(PUBLIC + RETIRED, key=len, reverse=True)) + r")(?![\w-])"
)
# The old adapter form, /10x-grill-me. (10x-engineer is caught as a retired name.)
ADAPTER_RE = re.compile(r"(?<![\w-])10x-(" + _PUBLIC_ALT + r")(?![\w-])")
FRONTMATTER_NAME_RE = re.compile(r"^name:\s*\S+\s*$")
SKIP_DIRS = {"__pycache__"}
SKIP_NAMES = {".DS_Store"}


class Finding(NamedTuple):
    line: int
    name: str
    message: str


def frontmatter_lines(lines: list[str]) -> set[int]:
    """Zero-based indexes of the lines inside a leading `---` block."""
    if not lines or lines[0].strip() != "---":
        return set()
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return set(range(1, i))
    return set()


def _is_reference(name: str, before: str, after: str) -> str | None:
    """Why this occurrence of a public skill name is flagged, or None."""
    if before.endswith(("/10x:", "Skill(10x:", "skill `10x:")):
        return None
    path_segment = re.search(r"[\w.~)\]>}-]/$", before) is not None
    if re.match(r"\.\w", after) or after.startswith("/"):
        return None  # a file name or a folder
    if path_segment:
        return None  # a path segment, like skills/tdd
    if name not in COMMAND_FORM_ONLY:
        return f"`{name}` must be written `/10x:{name}`"
    slash = before.endswith("/")
    ticks = before.endswith("`") and re.match(r"(\s[^`]*)?`", after) is not None
    if slash or ticks:
        return f"`{name}` must be written `/10x:{name}`"
    return None


def ref_findings(text: str) -> list[Finding]:
    lines = text.split("\n")
    in_front = frontmatter_lines(lines)
    found = []
    for i, line in enumerate(lines):
        if i in in_front and FRONTMATTER_NAME_RE.match(line):
            continue
        for m in ADAPTER_RE.finditer(line):
            name = m.group(1)
            found.append(Finding(i + 1, name, f"`10x-{name}` is the old adapter form; write `/10x:{name}`"))
        for m in NAME_RE.finditer(line):
            name = m.group(1)
            if name in RETIRED:
                found.append(Finding(i + 1, name, f"`{name}` is retired and must not be named"))
                continue
            why = _is_reference(name, line[: m.start()], line[m.end():])
            if why:
                found.append(Finding(i + 1, name, why))
    return found


def next_findings(skill: str, text: str) -> list[str]:
    required = PHASE_EXIT.get(skill)
    if not required:
        return []
    m = re.search(r"^## Next[ \t]*$", text, re.M)
    if not m:
        return [f"{skill}: no `## Next` section"]
    rest = text[m.end():]
    end = re.search(r"^## ", rest, re.M)
    body = rest[: end.start()] if end else rest
    return [
        f"{skill}: `## Next` does not name `/10x:{cmd}`"
        for cmd in required
        if not re.search(rf"/10x:{re.escape(cmd)}(?![\w-])", body)
    ]


def _skipped(path: Path) -> bool:
    return path.name in SKIP_NAMES or any(part in SKIP_DIRS for part in path.parts)


def run(root: Path, owned: dict) -> int:
    problems: list[str] = []

    def scan(path: Path, text: str, skill: str | None = None) -> None:
        rel = path.relative_to(root)
        for f in ref_findings(text):
            problems.append(f"{rel}:{f.line}: {f.message}")
        if skill and path.name == "SKILL.md":
            problems.extend(f"{rel}: {msg}" for msg in next_findings(skill, text))

    for name in owned["skills"]:
        folder = root / "skills" / name
        if not folder.is_dir():
            problems.append(f"skills/{name}: owned skill folder is missing")
            continue
        for path in sorted(p for p in folder.rglob("*") if p.is_file() and not _skipped(p.relative_to(root))):
            scan(path, path.read_text(encoding="utf-8"), name)
    for name in owned["files"]:
        path = root / name
        scan(path, path.read_text(encoding="utf-8"))
    for name in RETIRED_FOLDERS:
        if (root / "skills" / name).exists():
            problems.append(f"skills/{name}: retired skill folder still exists")

    for line in problems:
        print(f"FAIL {line}")
    if not problems:
        print(f"ok: {len(owned['skills'])} skill folders and {', '.join(owned['files'])}")
    return 1 if problems else 0


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    return run(root, {"skills": OWNED_SKILLS, "files": OWNED_FILES})


if __name__ == "__main__":
    sys.exit(main())
