#!/usr/bin/env python3
"""Upgrade a consumer repo to the current pack. Commits and stages nothing.

1. Refresh the pack-owned protocol (`CLAUDE.10x.md`, `{root}/README.md`, `TOOLS.md`),
   re-add the import line if it is gone, and migrate `.ai-native.yml`.
2. If the repo still has the Cursor layout an older pack generated, move its project
   notes into the user-owned instructions file, delete each file that still holds what
   the pack wrote, and list every other file left under `.cursor/` (and a kept
   `.cursorignore`).
3. If the repo has the layout somebody ported by hand to `.claude/` (the engineering
   rule, the `10x-<slug>` adapter, copies of catalog skills), do the same: move the
   adapter's project notes, delete what is recognisably the pack's or the catalog's,
   and list every other file under `.claude/`.

Preserves project-owned settings and unknown config keys. Does not rewrite ticket
trees or INDEX current/phase/ticket.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
INIT_SCRIPTS = HERE.parents[2] / "ai-native-init" / "scripts"
# Verbatim copies of the templates the old init rendered (commit 091e288; always-apply.v1 from v1.2.0).
LEGACY = HERE.parents[1] / "legacy"
# Every engineering-rule template a release shipped, newest first: v2.0.0 (3884f50),
# then v1.0.0-v1.2.0 (b4fe1b8). graft.mdc and .cursorignore never changed in a release.
ENGINEERING_RULES = ("always-apply.mdc.tmpl", "always-apply.v1.mdc.tmpl")

# --- The Cursor layout an older pack generated (decision Q7) -------------------------
ADAPTER_NOTES_BEGIN = "<!-- ai-native:project:begin -->"
ADAPTER_NOTES_END = "<!-- ai-native:project:end -->"
OLD_GITIGNORE_HEADER = "# AI-native (generated graph + session notes)"
MOVED_HEADER = "# AI-native (moved from .gitignore)"

# --- The layout ported by hand to .claude/ (PRD "Upgrade") ----------------------------
# Every skill name the catalog has ever shipped, retired ones included: the folder names of
# `git log --diff-filter=A --name-only -- 'skills/*/SKILL.md'` (v1.0.0 to now). A fixed list, not the
# folder this script sits in: a copy of the script can sit next to a repo's own skills.
# scripts/test_consumer_roundtrip.py fails when a skill under skills/ is missing from it.
CATALOG_SKILLS = (
    "10x-engineer",  # retired
    "ai-native-init",
    "ai-native-upgrade",
    "code-review",  # retired
    "diagnosing-bugs",
    "grill-me",
    "grill-me-with-docs",
    "handoff",
    "implement",
    "long-running",  # v1.0.0-v1.2.0
    "multi-agent-implement",  # retired by /10x:program run
    "program",
    "program-plan",
    "prototype",
    "qa",
    "research",
    "review",
    "scrum-master",  # v1.0.0
    "ship-ticket",
    "sprint-planning",
    "tdd",
    "to-issues",
    "wayfinder",
    "write-a-prd",
)
# The line a kept catalog-named folder gets in the review file. Later runs carry it over while the folder is there.
KEPT_COPY = re.compile(r"^- (`\.claude/skills/([^/`]+)/` is named like the catalog skill `\2`, .*)$")
# Folders under .claude/ that can hold whole checkouts: listed as one entry, never walked.
CLAUDE_UNWALKED = ("worktrees",)


def load(name: str, path: Path):
    if not path.is_file():
        sys.exit(f"ai-native-init not next to this skill ({path}). Install the full catalog.")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        sys.exit(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rel(target: Path, path: Path) -> str:
    return path.relative_to(target).as_posix()


# --- Protocol and config ------------------------------------------------------------


def find_pack_path(target: Path) -> Path | None:
    for name in ("context", "docs"):
        path = target / name / ".ai-native.yml"
        if path.is_file():
            return path
    return None


def write_review(root: Path, lines: list[str]) -> None:
    path = root / "upgrade-review.md"
    body = "# AI-native upgrade review\n\n" + "\n".join(f"- {line}" for line in lines) + "\n"
    path.write_text(body)
    print(f"review: {path}")


def clear_review(root: Path) -> None:
    path = root / "upgrade-review.md"
    if path.is_file():
        path.unlink()


def drop_tool_row(text: str, tool_id: str) -> str:
    """TOOLS.md without the `- id: <tool_id>` row: the dash line and the lines indented under it."""
    out: list[str] = []
    dash_indent = -1
    for line in text.split("\n"):
        if dash_indent >= 0:
            if line.strip() and len(line) - len(line.lstrip()) > dash_indent:
                continue
            dash_indent = -1
        row = re.match(rf"^(\s*)- id: {re.escape(tool_id)}\s*$", line)
        if row:
            dash_indent = len(row.group(1))
            continue
        out.append(line)
    return "\n".join(out)


def refresh_protocol(init, profile, target: Path, data: dict) -> None:
    root = target / data["root"]
    kw = init.render_kw(data)
    init.install_instructions(target, data, kw, force=True)
    tools_path = root / "TOOLS.md"

    def catalog() -> str:
        tools = profile.live_tools(data.get("tools", []))
        return init.tools_yaml(tools, data.get("github_repo", ""), data["default_branch"])

    if "github_repo" in data or not tools_path.is_file():
        init.write(tools_path, catalog(), force=True)
    else:
        print(f"kept {tools_path} (profile has no github_repo; not rewriting it)")
        kept = init.read_text_bytes(tools_path)
        text = kept
        for tool in sorted(profile.RETIRED_TOOLS):
            text = drop_tool_row(text, tool)
        if text != kept:
            # A file that held only a retired row has nothing left to keep.
            text = text if re.search(r"^\s*- id: ", text, re.M) else catalog()
            tools_path.write_bytes(text.encode("utf-8", "surrogateescape"))
            print(f"dropped the retired {', '.join(sorted(profile.RETIRED_TOOLS))} row from {tools_path}")
    init.write(root / "README.md", init.render("protocol/README.md.tmpl", **kw), force=True)


# --- Cursor layout ------------------------------------------------------------------


def adapter_notes(text: str) -> str | None:
    """The adapter's project region, or None when its markers are not intact."""
    if text.count(ADAPTER_NOTES_BEGIN) != 1 or text.count(ADAPTER_NOTES_END) != 1:
        return None
    start = text.index(ADAPTER_NOTES_BEGIN) + len(ADAPTER_NOTES_BEGIN)
    stop = text.index(ADAPTER_NOTES_END)
    return text[start:stop].strip() if start <= stop else None


def legacy_text(name: str, data: dict) -> str:
    """A template the old init wrote, rendered the way it rendered it."""
    root, slug = data["root"], data["slug"]
    kw = {
        "root": root,
        "slug": slug,
        "slug_title": slug.replace("-", " ").replace("_", " ").title(),
        "adapter": f"10x-{slug}",
        "default_branch": data["default_branch"],
        "jira_line": (
            f"This repo has no Jira. Product, PM, and engineering contract live under `{root}/`."
            if data["board"] == "markdown"
            else f"Jira is the product tracker. `{root}/` is the engineering contract. Point, don't paste Jira bodies."
        ),
        "memory_commit": (
            f"`{root}/` is committed working memory."
            if data["clone"] == "personal"
            else f"`{root}/` is gitignored working memory; `.cursorignore` re-includes it."
        ),
    }
    text = (LEGACY / name).read_text(encoding="utf-8")
    for key, value in kw.items():
        text = text.replace("${" + key + "}", value)
    return text


def flat(text: str) -> str:
    """Text for comparing: LF line endings, no trailing whitespace on a line or at the end."""
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).rstrip()


def pack_wrote(init, path: Path, template: str) -> bool:
    """True when the file is a plain file that still holds what the pack wrote."""
    return path.is_file() and not path.is_symlink() and flat(init.read_text_bytes(path)) == flat(template)


def added_notes(init, path: Path, template: str) -> str | None:
    """The text after the pack's ("" when there is none), or None when the pack's text was changed."""
    if path.is_symlink():
        return None
    text, pack = flat(init.read_text_bytes(path)), flat(template)
    if text == pack:
        return ""
    return text[len(pack) :].strip() if text.startswith(pack + "\n") else None


def contained(base: Path, slug: str, paths: dict[str, Path]) -> dict[str, Path] | None:
    """The paths, or None when the slug would make one of them leave `base`."""
    root = os.path.normpath(base)
    for path in paths.values():
        name = os.path.normpath(path)
        if "\0" in slug or name == root or os.path.commonpath([root, name]) != root:
            return None
    return paths


def slug_paths(cursor: Path, slug: str) -> dict[str, Path] | None:
    """The files the old init named after the slug, or None when a name would leave `.cursor/`."""
    rules = cursor / "rules"
    return contained(
        cursor,
        slug,
        {
            "engineering": rules / f"{slug}-ai-native-engineering.mdc",
            "project_rule": rules / f"{slug}-project.mdc",
            "adapter_dir": cursor / "skills" / f"10x-{slug}",
        },
    )


def drop_front_matter(text: str) -> str:
    """The text without a leading `---` block (LF line endings). A block that never closes is not removed."""
    body = text.replace("\r\n", "\n")
    lines = body.split("\n")
    if lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "\n".join(lines[i + 1 :])
    return body


def rule_notes(text: str, slug: str, slug_title: str) -> str:
    """The body of a project rule, minus its front matter and the template text the pack wrote."""
    body = drop_front_matter(text)
    template = (
        f"# {slug_title} project notes\n\n"
        f"Freeform conventions live here. Pack workflows stay in `/10x-engineer` and `/10x-{slug}`.\n"
        "Do not copy those workflows into this rule."
    )
    body = body.strip()
    return body[len(template) :].strip() if body.startswith(template) else body


def append_block(init, path: Path, block: str) -> bool:
    """Append the block after a blank line, in the file's own line ending. False if its lines are already there."""
    existing = init.read_text_bytes(path)
    block = block.replace("\r\n", "\n")
    flat = existing.replace("\r\n", "\n")
    if f"\n{block}\n" in f"\n{flat}\n":
        return False
    eol = "\r\n" if "\r\n" in existing else "\n"
    body, trailing = existing, 0
    while trailing < 2 and body.endswith(eol):
        body = body[: -len(eol)]
        trailing += 1
    prefix = eol * (2 - trailing) if existing.strip() else ""
    path.write_bytes((existing + prefix + block.replace("\n", eol) + eol).encode("utf-8", "surrogateescape"))
    return True


def move_gitignore_entries(init, target: Path, root_name: str) -> list[str]:
    """Take the block the old init appended out of .gitignore and put its entries in .git/info/exclude."""
    path = target / ".gitignore"
    if not path.is_file():
        return []
    entries = ["graft/", ".handoff/", ".ignore", f"{root_name}/", ".cursorignore"]
    lines = init.read_text_bytes(path).split("\n")
    header = next((i for i, line in enumerate(lines) if line.strip() == OLD_GITIGNORE_HEADER), None)
    if header is None:
        return []
    stop = header + 1
    while stop < len(lines) and lines[stop].strip() in entries:
        stop += 1
    moved = [line.strip() for line in lines[header + 1 : stop]]
    start = header - 1 if header > 0 and not lines[header - 1].strip() else header
    # The excludes first: a run that stops before .gitignore is rewritten finds the block again.
    exclude = init.git_exclude_path(target)
    have = init.present_lines(init.read_text_bytes(exclude))
    missing = [entry for entry in moved if entry not in have]
    if missing:
        init.add_missing_lines(exclude, [MOVED_HEADER, *missing])
    path.write_bytes("\n".join(lines[:start] + lines[stop:]).encode("utf-8", "surrogateescape"))
    return moved


def drop_graft_server(path: Path) -> str:
    """Remove the graft entry from .cursor/mcp.json.

    Returns none, removed, deleted, not-json (no graft text in it), or unreadable (it may still hold graft).
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return "unreadable"
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        return "unreadable" if b"graft" in raw else "not-json"
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(servers, dict) or "graft" not in servers:
        return "none"
    del servers["graft"]
    if not servers:
        del data["mcpServers"]
    if not data:
        path.unlink()
        return "deleted"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return "removed"


def prune_empty_dirs(target: Path, start: Path) -> None:
    """rmdir start and its parents while they are empty, up to (not including) the repo root."""
    folder = start
    while folder != target and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def files_under(folder: Path, unwalked: tuple[Path, ...] = ()) -> list[Path]:
    """Every file and symlink under the folder. A folder in `unwalked` is listed as itself, not walked."""
    found: list[Path] = []
    for here, dirs, names in os.walk(folder):
        found += [Path(here) / name for name in names]
        found += [Path(here) / name for name in dirs if (Path(here) / name).is_symlink()]
        skipped = [name for name in dirs if Path(here) / name in unwalked and not (Path(here) / name).is_symlink()]
        found += [Path(here) / name for name in skipped]
        dirs[:] = [name for name in dirs if name not in skipped]
    return sorted(found)


def move_notes(init, target: Path, user_file: Path, sources: list[tuple[Path, str | None]]) -> None:
    """Append each source's notes to the user's file, once. A rerun does not add them twice."""
    for source, notes in sources:
        if notes and append_block(init, user_file, notes):
            print(f"moved the project notes in {rel(target, source)} to {user_file.name}, under {init.IMPORT_LINE}")


def migrate_cursor_layout(init, target: Path, data: dict) -> list[str]:
    """Move the Cursor layout onto CLAUDE.10x.md. Returns the lines that need a human.

    A file is deleted only while it holds what the pack wrote (Q7: never a file the pack did not write).
    """
    slug, clone = data["slug"], data["clone"]
    cursor = target / ".cursor"
    graft_rule = cursor / "rules" / "graft.mdc"
    cursor_ignore = target / ".cursorignore"
    mcp = cursor / "mcp.json"
    user_name = init.user_file(clone)
    review: list[str] = []

    # The files named after the slug. Without .cursor/ there are none, so the slug is never a path.
    named = slug_paths(cursor, slug) if cursor.is_dir() else None
    if cursor.is_dir() and named is None:
        rules = cursor / "rules"
        shown = [
            os.path.relpath(os.path.normpath(path), target)
            for path in (
                rules / f"{slug}-project.mdc",
                cursor / "skills" / f"10x-{slug}" / "SKILL.md",
                rules / f"{slug}-ai-native-engineering.mdc",
            )
        ]
        review.append(
            f"The slug {slug!r} in `.ai-native.yml` makes the old pack's file names point outside `.cursor/`, "
            f"so upgrade did not look for them. Do this by hand: move your notes from `{shown[0]}` and from the project "
            f"region of `{shown[1]}` into `{user_name}` under `{init.IMPORT_LINE}`, then delete those two files "
            f"and `{shown[2]}`."
        )

    # 1. Notes first, so a failure later never loses them. A rerun does not add them twice.
    sources: list[tuple[Path, str | None]] = []
    doomed: list[Path] = []
    if named:
        engineering, project_rule = named["engineering"], named["project_rule"]
        adapter_dir = named["adapter_dir"]
        adapter = adapter_dir / "SKILL.md"
        if adapter.is_file():
            notes = adapter_notes(init.read_text_bytes(adapter))
            if notes is None:
                review.append(
                    f"`{rel(target, adapter)}` has no intact project region ({ADAPTER_NOTES_BEGIN} ... {ADAPTER_NOTES_END}). "
                    f"Move its project notes into `{user_name}` by hand, then delete `{rel(target, adapter_dir)}/`."
                )
            else:
                doomed.append(adapter)
            sources.append((adapter, notes))
        if project_rule.is_file():
            sources.append((project_rule, rule_notes(init.read_text_bytes(project_rule), slug, init.slug_title(slug))))
            doomed.append(project_rule)
        if engineering.is_file() or engineering.is_symlink():
            found = (added_notes(init, engineering, legacy_text(name, data)) for name in ENGINEERING_RULES)
            notes = next((text for text in found if text is not None), None)
            if notes is None:
                review.append(
                    f"`{rel(target, engineering)}` was changed since the pack wrote it (it matches no released version "
                    f"of the rule), so it was kept. Move anything in it you still want into `{user_name}` under "
                    f"`{init.IMPORT_LINE}`, then delete it."
                )
            else:
                sources.append((engineering, notes))
                doomed.append(engineering)
    move_notes(init, target, target / user_name, sources)

    # 2. Work clone: init's old .gitignore entries become local excludes.
    if clone == "work":
        moved = move_gitignore_entries(init, target, data["root"])
        if moved:
            print(f"moved from .gitignore to .git/info/exclude: {', '.join(moved)}")

    # 3. The graft entry in .cursor/mcp.json.
    if mcp.is_file():
        outcome = drop_graft_server(mcp)
        if outcome == "removed":
            print(f"removed the graft entry from {rel(target, mcp)}; its other servers stay")
        elif outcome == "deleted":
            print(f"deleted {rel(target, mcp)}: only the graft entry was in it")
            prune_empty_dirs(target, mcp.parent)
        elif outcome == "not-json":
            print(f"left {rel(target, mcp)} alone: it is not plain JSON, and has no graft entry")
        elif outcome == "unreadable":
            review.append(
                f"`{rel(target, mcp)}` is not plain JSON (or could not be read), so its `graft` entry was not removed. "
                "Delete the `graft` entry under `mcpServers` by hand, and delete the file if nothing else is left in it."
            )

    # 4. Delete what the pack generated, while it still holds what the pack wrote.
    if pack_wrote(init, graft_rule, legacy_text("graft.mdc", data)):
        doomed.append(graft_rule)
    kept_ignore = cursor_ignore.exists() or cursor_ignore.is_symlink()
    if pack_wrote(init, cursor_ignore, legacy_text("cursorignore.tmpl", data)) and not (
        clone == "work" and init.is_tracked(target, ".cursorignore")  # tracked in a work clone: the team's file
    ):
        doomed.append(cursor_ignore)
        kept_ignore = False
    for path in doomed:
        if path.is_file() or path.is_symlink():
            path.unlink()
            print(f"deleted {rel(target, path)}")
            prune_empty_dirs(target, path.parent)

    # 5. Everything else stays, and is listed.
    left = ([cursor_ignore] if kept_ignore else []) + (files_under(cursor) if cursor.is_dir() else [])
    if left:
        print("left in place (the pack did not write these, or they changed since):")
        for path in left:
            print(f"  {rel(target, path)}")
    return review


# --- Layout ported by hand to .claude/ ----------------------------------------------


def skill_name(text: str) -> str | None:
    """The `name:` in a SKILL.md front matter, or None."""
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            return None
        match = re.match(r"^name:\s*(.+?)\s*$", line)
        if match:
            return match.group(1).strip("'\"")
    return None


def ported_rule_notes(text: str, data: dict) -> str | None:
    """The text after the pack's in a hand-ported engineering rule ("" when there is none), or None when it changed.

    The port is the rule the pack wrote, with any front matter dropped and the Cursor paths in it turned into
    their `.claude/rules/*.md` names. Anything else is not recognisably the pack's.
    """
    body = flat(drop_front_matter(text)).strip()
    for name in ENGINEERING_RULES:
        template = drop_front_matter(legacy_text(name, data))
        ported = template.replace(".cursor/rules/", ".claude/rules/").replace("-project.mdc", "-project.md")
        for candidate in (template, ported):
            pack = flat(candidate).strip()
            if body == pack:
                return ""
            if body.startswith(pack + "\n"):
                return body[len(pack) :].strip()
    return None


def git_problem(init, target: Path, folder: Path) -> str | None:
    """Why git cannot vouch that a folder holds only what was committed, or None when it can.

    A folder git tracks is clean when every file in it is committed and unchanged. A folder git does not track at all
    has nothing to compare against, so git says nothing about it (None).
    """
    spec = rel(target, folder)
    tracked = init.git(target, "ls-files", "-z", "--", spec)
    if tracked.returncode != 0:
        return "git could not say whether it changed"
    if not tracked.stdout:
        return None
    status = init.git(
        target, "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all", "--ignored", "--", spec
    )
    if status.returncode != 0:
        return "git could not say whether it changed"
    if status.stdout:
        return "it holds changes git has not committed (modified, staged, deleted, untracked or ignored files)"
    return None


def copy_problem(init, target: Path, folder: Path, name: str) -> str | None:
    """Why a folder named like a catalog skill is not recognisably a copy of it, or None when it is."""
    skill = folder / "SKILL.md"
    if skill.is_symlink():
        return "its SKILL.md is a symlink"
    if not skill.is_file():
        return "it has no SKILL.md"
    if skill_name(init.read_text_bytes(skill)) != name:
        return f"its SKILL.md does not say `name: {name}`"
    if any(path.is_symlink() for path in files_under(folder)):
        return "it holds a symlink"
    return git_problem(init, target, folder)


def still_kept(target: Path, previous: str) -> list[str]:
    """The previous review's lines about kept catalog-named folders that are still there.

    Without the rule or the adapter the layout is no longer found, so those folders are not looked at again. Their
    lines are carried over instead, so a rerun keeps saying what is left to do.
    """
    lines: list[str] = []
    for line in previous.splitlines():
        match = KEPT_COPY.match(line)
        if match and match.group(2) in CATALOG_SKILLS:
            folder = target / ".claude" / "skills" / match.group(2)
            if folder.exists() or folder.is_symlink():
                lines.append(match.group(1))
    return lines


def migrate_claude_layout(init, target: Path, data: dict, previous: str = "") -> list[str]:
    """Move a layout somebody ported by hand to `.claude/` onto CLAUDE.10x.md. Returns the lines that need a human.

    The layout is there when the engineering rule or the `10x-<slug>` adapter is. Only then are folders named like
    catalog skills looked at, because a repo's own skill can share a catalog name. Deleted: the rule while it is the
    pack's, the adapter while its project notes are safe, and each folder whose SKILL.md says it is that catalog skill
    and that git has no uncommitted changes in. Without the layout, `previous` (the last review file) is the only
    record of the catalog-named folders an earlier run kept: its lines about them are returned while they are there.
    """
    slug, clone = data["slug"], data["clone"]
    claude = target / ".claude"
    review: list[str] = []
    named = (
        contained(
            claude,
            slug,
            {
                "engineering": claude / "rules" / f"{slug}-ai-native-engineering.md",
                "adapter_dir": claude / "skills" / f"10x-{slug}",
            },
        )
        if claude.is_dir()
        else None
    )
    if named is None:  # no .claude/, or a slug that is not a file name: the slug is never made a path
        return still_kept(target, previous)
    engineering, adapter_dir = named["engineering"], named["adapter_dir"]
    adapter = adapter_dir / "SKILL.md"
    if not any(path.exists() or path.is_symlink() for path in (engineering, adapter_dir)):
        return still_kept(target, previous)
    user_name = init.user_file(clone)
    by_hand = f"Move anything in it you still want into `{user_name}` under `{init.IMPORT_LINE}`, then delete it."

    linked = next((path for path in (claude, claude / "rules", claude / "skills") if path.is_symlink()), None)
    if linked is not None:
        review.append(
            f"`{rel(target, linked)}` is a symlink, so upgrade did not change anything under `.claude/`. Do this by hand: "
            f"move your notes from the project region of `{rel(target, adapter)}` into `{user_name}` under "
            f"`{init.IMPORT_LINE}`, then delete `{rel(target, adapter_dir)}/`, `{rel(target, engineering)}`, and the "
            "catalog skill folders you copied into `.claude/skills/`."
        )
        return review

    # 1. Notes first, so a failure later never loses them.
    sources: list[tuple[Path, str | None]] = []
    doomed: list[Path] = []
    if adapter_dir.is_symlink() or adapter.is_symlink():
        review.append(
            f"`{rel(target, adapter_dir)}` is a symlink, so it was kept. Move its project notes into `{user_name}` "
            f"under `{init.IMPORT_LINE}` by hand, then delete it."
        )
    elif adapter.is_file():
        notes = adapter_notes(init.read_text_bytes(adapter))
        if notes is None:
            review.append(
                f"`{rel(target, adapter)}` has no intact project region ({ADAPTER_NOTES_BEGIN} ... {ADAPTER_NOTES_END}). "
                f"Move its project notes into `{user_name}` by hand, then delete `{rel(target, adapter_dir)}/`."
            )
        else:
            doomed.append(adapter)
        sources.append((adapter, notes))
    if engineering.is_symlink():
        review.append(f"`{rel(target, engineering)}` is a symlink, so it was kept. {by_hand}")
    elif engineering.is_file():
        notes = ported_rule_notes(init.read_text_bytes(engineering), data)
        if notes is None:
            review.append(
                f"`{rel(target, engineering)}` is not the rule the pack wrote (it matches no released version of the rule, "
                f"even with its Cursor paths turned into `.claude/rules/` names), so it was kept. {by_hand}"
            )
        else:
            sources.append((engineering, notes))
            doomed.append(engineering)
    move_notes(init, target, target / user_name, sources)

    # 2. Delete the pack's files, then the copied catalog skills.
    for path in doomed:
        path.unlink()
        print(f"deleted {rel(target, path)}")
        prune_empty_dirs(target, path.parent)
    for name in CATALOG_SKILLS:
        folder = claude / "skills" / name
        if folder == adapter_dir:
            continue
        if folder.is_symlink():
            problem = "it is a symlink"
        elif folder.is_dir():
            problem = copy_problem(init, target, folder, name)
        else:
            continue
        if problem:
            review.append(
                f"`{rel(target, folder)}/` is named like the catalog skill `{name}`, but {problem}, so it was kept. "
                "Delete it by hand if it is a copy of that skill."
            )
            continue
        shutil.rmtree(folder)
        print(f"deleted {rel(target, folder)}/ (a copy of the catalog skill {name})")
        prune_empty_dirs(target, folder.parent)

    # 3. Everything else stays, and is listed.
    left = files_under(claude, tuple(claude / name for name in CLAUDE_UNWALKED)) if claude.is_dir() else []
    if left:
        print("left in place under .claude/ (the pack did not write these, or they changed since):")
        for path in left:
            print(f"  {rel(target, path)}")
    return review


# --- Entry point --------------------------------------------------------------------


def inside(path: Path, folder: Path) -> bool:
    try:
        path.relative_to(folder)
    except ValueError:
        return False
    return True


def upgrade_target(init, profile, target: Path) -> int:
    target = target.resolve()
    if not (target / ".git").exists():
        sys.exit(f"not a git repo: {target}")
    pack_path = find_pack_path(target)
    if pack_path is None:
        sys.exit("no context/.ai-native.yml or docs/.ai-native.yml — run /10x:ai-native-init first")
    data = json.loads(pack_path.read_text())
    root = target / data.get("root", pack_path.parent.name)
    review_path = root / "upgrade-review.md"
    previous = init.read_text_bytes(review_path) if review_path.is_file() and not review_path.is_symlink() else ""
    # A run that stops early still rewrites the review file: it keeps the lines about kept catalog folders.
    kept = still_kept(target, previous)
    if inside(HERE, (target / ".claude").resolve()):
        shown = rel(target.resolve(), HERE) if inside(HERE, target) else str(HERE)
        write_review(
            root,
            [
                f"upgrade ran from `{shown}`, inside this repo's `.claude/`, so it did not change anything: it would "
                "take its own folder, and the catalog folders next to it, for copies to delete. Run the plugin's "
                "`/10x:ai-native-upgrade` instead (`claude plugin update 10x@ai-native` first).",
                *kept,
            ],
        )
        return 2
    issues = profile.classify_profile(data)
    if issues:
        write_review(root, issues + ["`.ai-native.yml` was not modified.", "Protocol files were not overwritten.", *kept])
        return 2
    for key in ("slug", "root", "layout", "clone", "default_branch", "board", "tools"):
        if key not in data:
            write_review(root, [f"missing {key}", "`.ai-native.yml` was not modified.", *kept])
            return 2
    # Check the tools before the first write: an unknown one would stop the run after CLAUDE.10x.md was rewritten.
    try:
        init.tools_yaml(profile.live_tools(data["tools"]), data.get("github_repo", ""), data["default_branch"])
    except SystemExit as err:
        write_review(root, [str(err), "`.ai-native.yml` was not modified.", "Protocol files were not overwritten.", *kept])
        return 2
    refresh_protocol(init, profile, target, data)
    migrated = profile.migrate_profile(data)
    if migrated != data:
        pack_path.write_text(json.dumps(migrated, indent=2) + "\n")
    clear_review(root)
    print(f"upgraded protocol under {root} (pack {profile.PACK_VERSION})")
    review = migrate_cursor_layout(init, target, migrated) + migrate_claude_layout(init, target, migrated, previous)
    if review:
        write_review(root, review)
        return 2
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=Path("."))
    args = parser.parse_args()
    init = load("ai_native_init", INIT_SCRIPTS / "init.py")
    profile = load("ai_native_profile", INIT_SCRIPTS / "profile.py")
    raise SystemExit(upgrade_target(init, profile, args.target.resolve()))


if __name__ == "__main__":
    main()
