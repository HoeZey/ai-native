#!/usr/bin/env python3
"""Upgrade a consumer repo to the current pack. Commits and stages nothing.

1. Refresh the pack-owned protocol (`CLAUDE.10x.md`, `{root}/README.md`, `TOOLS.md`),
   re-add the import line if it is gone, and migrate `.ai-native.yml`.
2. If the repo still has the Cursor layout an older pack generated, move its project
   notes into the user-owned instructions file, delete each file that still holds what
   the pack wrote, and list every other file left under `.cursor/` (and a kept
   `.cursorignore`).

Preserves project-owned settings and unknown config keys. Does not rewrite ticket
trees or INDEX current/phase/ticket.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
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


def slug_paths(cursor: Path, slug: str) -> dict[str, Path] | None:
    """The files the old init named after the slug, or None when a name would leave `.cursor/`."""
    rules = cursor / "rules"
    paths = {
        "engineering": rules / f"{slug}-ai-native-engineering.mdc",
        "project_rule": rules / f"{slug}-project.mdc",
        "adapter_dir": cursor / "skills" / f"10x-{slug}",
    }
    base = os.path.normpath(cursor)
    for path in paths.values():
        name = os.path.normpath(path)
        if "\0" in slug or name == base or os.path.commonpath([base, name]) != base:
            return None
    return paths


def rule_notes(text: str, slug: str, slug_title: str) -> str:
    """The body of a project rule, minus its front matter and the template text the pack wrote."""
    body = text.replace("\r\n", "\n")
    lines = body.split("\n")
    if lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                body = "\n".join(lines[i + 1 :])
                break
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


def files_under(folder: Path) -> list[Path]:
    found: list[Path] = []
    for here, dirs, names in os.walk(folder):
        found += [Path(here) / name for name in names]
        found += [Path(here) / name for name in dirs if (Path(here) / name).is_symlink()]
    return sorted(found)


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
    user_file = target / user_name
    for source, notes in sources:
        if notes and append_block(init, user_file, notes):
            print(f"moved the project notes in {rel(target, source)} to {user_file.name}, under {init.IMPORT_LINE}")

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


# --- Entry point --------------------------------------------------------------------


def upgrade_target(init, profile, target: Path) -> int:
    target = target.resolve()
    if not (target / ".git").exists():
        sys.exit(f"not a git repo: {target}")
    pack_path = find_pack_path(target)
    if pack_path is None:
        sys.exit("no context/.ai-native.yml or docs/.ai-native.yml — run /10x:ai-native-init first")
    data = json.loads(pack_path.read_text())
    issues = profile.classify_profile(data)
    root = target / data.get("root", pack_path.parent.name)
    if issues:
        write_review(root, issues + ["`.ai-native.yml` was not modified.", "Protocol files were not overwritten."])
        return 2
    for key in ("slug", "root", "layout", "clone", "default_branch", "board", "tools"):
        if key not in data:
            write_review(root, [f"missing {key}", "`.ai-native.yml` was not modified."])
            return 2
    refresh_protocol(init, profile, target, data)
    migrated = profile.migrate_profile(data)
    if migrated != data:
        pack_path.write_text(json.dumps(migrated, indent=2) + "\n")
    clear_review(root)
    print(f"upgraded protocol under {root} (pack {profile.PACK_VERSION})")
    review = migrate_cursor_layout(init, target, migrated)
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
