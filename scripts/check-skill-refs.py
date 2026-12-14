#!/usr/bin/env python3
"""Check that catalog text speaks Claude Code and names skills as `/10x:<skill>`.

Run: python3 scripts/check-skill-refs.py          (the files CP-05 owns)
     python3 scripts/check-skill-refs.py --all    (every skill folder, to see what is left)

Scope. The owned skill folders, README.md (the `## Install` section is skipped,
it belongs to the install story), and REFERENCES.md. Skill folders another story
still rewrites (ai-native-init, ai-native-upgrade) are not in the default scope.
Move a folder into OWNED_SKILLS when its story lands.

Rules, each reported as `path:line: message`:

1. Cursor terms. The inventory regex (the first command in
   context/features/claude-port/inventory.md) finds nothing.
2. Skill references. A catalog skill is named only as `/10x:<skill>`.
   - A retired name (10x-engineer, multi-agent-implement, code-review) is flagged
     everywhere, prefixed or not.
   - A name with a hyphen, and the two non-English names `tdd` and `wayfinder`,
     are flagged whenever the lowercase word appears without the `/10x:` prefix.
   - The plain English names (qa, research, prototype, handoff, implement,
     program, review) are flagged only in command form: a backticked span that
     starts with the name (`implement KEY`), or a slash command (/qa). "do some
     research" and "the review order" pass, because a grep cannot tell them from
     the skill. Reviewers still read for them.
   - Names joined by slashes (grill-me/wayfinder) and the old adapter form
     (/10x-grill-me) are references too, and are flagged.
   - Not a reference, so allowed: a folder or file path (skills/tdd/SKILL.md,
     {root}/sprint-planning/README.md, research.md), the frontmatter `name:`
     line, and capitalised words (the headings "TDD", "Wayfinder").
3. Next command. Each phase-exit skill has a `## Next` section that names its
   next `/10x:` command(s), listed in PHASE_EXIT.
4. Retired folders. skills/10x-engineer, skills/code-review and
   skills/multi-agent-implement must not exist.
5. Every file is read. Each file under an owned folder (bar __pycache__ and
   .DS_Store) is read as UTF-8. A file that does not decode, or an owned file
   that is missing, fails the check by name.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import NamedTuple

# The exact regex on the first command line of context/features/claude-port/inventory.md.
CURSOR_PATTERN = r"cursor|\.mdc|alwaysApply|Agent mode|Plan mode|IDE|new chat|fresh chat|Task\b"
CURSOR_RE = re.compile(CURSOR_PATTERN)

PUBLIC = [
    "grill-me", "grill-me-with-docs", "write-a-prd", "to-issues", "wayfinder", "tdd",
    "prototype", "diagnosing-bugs", "qa", "research", "handoff", "ship-ticket",
    "sprint-planning", "ai-native-init", "ai-native-upgrade", "implement", "program", "review",
]
RETIRED = ["10x-engineer", "multi-agent-implement", "code-review"]
RETIRED_FOLDERS = ["10x-engineer", "code-review", "multi-agent-implement"]
# Plain English words: flagged only in command form (see the module docstring).
COMMAND_FORM_ONLY = {"qa", "research", "prototype", "handoff", "implement", "program", "review"}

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
    "ship-ticket": ["implement"],
    "sprint-planning": ["implement", "program"],
    "handoff": ["write-a-prd"],
}

OWNED_SKILLS = [
    "grill-me", "grill-me-with-docs", "write-a-prd", "to-issues", "wayfinder", "research",
    "prototype", "diagnosing-bugs", "qa", "ship-ticket", "sprint-planning", "handoff", "tdd", "review",
    "program", "program-plan", "implement",
]
OWNED_FILES = ["README.md", "REFERENCES.md"]

_PUBLIC_ALT = "|".join(sorted(PUBLIC, key=len, reverse=True))
NAME_RE = re.compile(
    r"(?<![\w-])(" + "|".join(sorted(PUBLIC + RETIRED, key=len, reverse=True)) + r")(?![\w-])"
)
# The old adapter form, /10x-grill-me. (10x-engineer is caught as a retired name.)
ADAPTER_RE = re.compile(r"(?<![\w-])10x-(" + _PUBLIC_ALT + r")(?![\w-])")
# Skill names joined by slashes, grill-me/wayfinder: the run of names before or
# after this one, with nothing path-like (skills/, {root}/, .md) around it.
JOINED_BEFORE_RE = re.compile(r"(?:^|[^\w./{}~:)\]>-])/?(?:(?:" + _PUBLIC_ALT + r")/)+$")
JOINED_AFTER_RE = re.compile(r"^(?:/(?:" + _PUBLIC_ALT + r"))+(?![\w./-])")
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


def blank_install_section(text: str) -> str:
    """Empty the lines of README's `## Install` section, keeping line numbers."""
    lines = text.split("\n")
    out, inside = [], False
    for line in lines:
        if line.startswith("## "):
            inside = line.strip() == "## Install"
            out.append(line)
        else:
            out.append("" if inside else line)
    return "\n".join(out)


def cursor_findings(text: str) -> list[tuple[int, str]]:
    return [
        (n, line.strip())
        for n, line in enumerate(text.split("\n"), 1)
        if CURSOR_RE.search(line)
    ]


def _is_reference(name: str, before: str, after: str) -> str | None:
    """Why this occurrence of a public skill name is flagged, or None."""
    if before.endswith("/10x:"):
        return None
    path_segment = re.search(r"[\w.~)\]>}-]/$", before) is not None
    names_before = JOINED_BEFORE_RE.search(before) is not None
    names_after = JOINED_AFTER_RE.match(after) is not None
    ends_token = not re.match(r"/|\.\w", after)
    if (names_after and (names_before or not path_segment)) or (names_before and ends_token):
        return f"`{name}` must be written `/10x:{name}` (names joined by `/`)"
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


def _read(path: Path) -> str:
    """The file as UTF-8. Raises OSError or UnicodeDecodeError."""
    return path.read_text(encoding="utf-8")


def run(root: Path, owned: dict) -> int:
    problems: list[str] = []

    def scan(path: Path, text: str, skill: str | None = None) -> None:
        rel = path.relative_to(root)
        for n, snippet in cursor_findings(text):
            problems.append(f"{rel}:{n}: Cursor term: {snippet[:100]}")
        for f in ref_findings(text):
            problems.append(f"{rel}:{f.line}: {f.message}")
        if skill and path.name == "SKILL.md":
            problems.extend(f"{rel}: {msg}" for msg in next_findings(skill, text))

    def read(path: Path) -> str | None:
        try:
            return _read(path)
        except UnicodeDecodeError as e:
            problems.append(f"{path.relative_to(root)}: not UTF-8 text, so it was not checked ({e.reason} at byte {e.start})")
        except OSError as e:
            problems.append(f"{path.relative_to(root)}: could not be read ({e.strerror or e})")
        return None

    for name in owned["skills"]:
        folder = root / "skills" / name
        if not folder.is_dir():
            problems.append(f"skills/{name}: owned skill folder is missing")
            continue
        for path in sorted(p for p in folder.rglob("*") if p.is_file() and not _skipped(p.relative_to(root))):
            text = read(path)
            if text is not None:
                scan(path, text, name)
    for name in owned["files"]:
        path = root / name
        text = read(path)
        if text is not None:
            scan(path, blank_install_section(text) if name == "README.md" else text)
    for name in RETIRED_FOLDERS:
        if (root / "skills" / name).exists():
            problems.append(f"skills/{name}: retired skill folder still exists")

    for line in problems:
        print(f"FAIL {line}")
    if not problems:
        print(f"ok: {len(owned['skills'])} skill folders and {', '.join(owned['files'])}")
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    root = Path(__file__).resolve().parents[1]
    if "--all" in argv:
        skills = sorted(p.name for p in (root / "skills").iterdir() if p.is_dir())
    else:
        skills = OWNED_SKILLS
    return run(root, {"skills": skills, "files": OWNED_FILES})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
