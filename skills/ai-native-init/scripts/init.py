#!/usr/bin/env python3
"""Seed an AI-native memory layer into a git repo. Do not invent files by hand — run this."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from profile import (  # noqa: E402
    PACK_VERSION,
    bump_pack_version,
    classify_profile,
    default_jira_tracker,
)

SKILL_DIR = HERE.parent
TEMPLATES = SKILL_DIR / "templates"

PACK_FILE = "CLAUDE.10x.md"
IMPORT_LINE = "@" + PACK_FILE
TEAM_IMPORT = "@AGENTS.md"
# Configs written before graft was retired may still list it. Drop it when rendering TOOLS.md.
RETIRED_TOOLS = {"graft"}


def slug_title(slug: str) -> str:
    return slug.replace("-", " ").replace("_", " ").title()


def load_tmpl(name: str) -> str:
    path = TEMPLATES / name
    return path.read_text()


def render(name: str, **kw: str) -> str:
    text = load_tmpl(name)
    for k, v in kw.items():
        text = text.replace("${" + k + "}", v)
    leftover = re.findall(r"\$\{[a-z_]+\}", text)
    if leftover:
        sys.exit(f"unrendered placeholders in {name}: {leftover}")
    return text


def read_text_bytes(path: Path) -> str:
    """Return the file's text, decoded so any bytes survive a round trip; "" if it is missing."""
    return path.read_bytes().decode("utf-8", "surrogateescape") if path.is_file() else ""


def present_lines(text: str) -> set[str]:
    return {line.strip() for line in text.splitlines()}


def add_missing_lines(path: Path, lines: list[str]) -> None:
    """Append the lines the file lacks, after a blank line, in the file's own line ending.

    The existing bytes are kept exactly: no newline translation, no re-encoding.
    """
    existing = path.read_bytes().decode("utf-8", "surrogateescape") if path.exists() else ""
    present = present_lines(existing)
    missing = [line for line in lines if line.strip() not in present]
    if not missing:
        return
    eol = "\r\n" if "\r\n" in existing else "\n"
    prefix = ""
    if existing.strip():
        body = existing
        trailing = 0
        while trailing < 2 and body.endswith(eol):
            body = body[: -len(eol)]
            trailing += 1
        prefix = eol * (2 - trailing)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = existing + prefix + eol.join(missing) + eol
    path.write_bytes(text.encode("utf-8", "surrogateescape"))


def git(target: Path, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["git", "-C", str(target), *args], capture_output=True, text=True)
    except OSError as exc:
        sys.exit(f"cannot run git in {target}: {exc}")


def git_exclude_path(target: Path) -> Path:
    result = git(target, "rev-parse", "--git-path", "info/exclude")
    if result.returncode != 0:
        sys.exit(f"cannot find .git/info/exclude in {target}: {result.stderr.strip()}")
    path = Path(result.stdout.strip())
    return path if path.is_absolute() else target / path


def is_tracked(target: Path, rel: str) -> bool:
    return git(target, "ls-files", "--error-unmatch", "--", rel).returncode == 0


def write(path: Path, content: str, *, force: bool) -> None:
    if path.exists() and not force:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if content.endswith("\n") else content + "\n")


def tools_yaml(tools: list[str], github_repo: str, default_branch: str) -> str:
    blocks = []
    catalog = {
        "github": f"""  - id: github
    when: PR status, review, or opening a PR for {github_repo or "this GitHub repo"}
    how: gh, or the GitHub connector
    base: {default_branch}
    not: ticket AC (INDEX.md + plan.md, not GitHub issues)""",
        "godot": """  - id: godot-ai
    when: scenes, nodes, packed resources, project.godot, play / screenshot
    how: godot-ai MCP
    not: ticket AC; skip if session_manage list is empty""",
        "atlassian": """  - id: atlassian
    when: Jira/Confluence the user explicitly asked for
    how: Atlassian MCP; Jira writes only when asked
    not: ticket AC for markdown-board repos; do not open create-jira-ticket unless asked""",
    }
    for t in tools:
        if t not in catalog:
            sys.exit(f"unknown tool {t!r}; expected github, godot, atlassian")
        blocks.append(catalog[t])
    return "---\npurpose: project-tool-glossary\n---\n\n```yaml\ntools:\n" + "\n".join(blocks) + "\n```\n"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", type=Path, default=Path("."), help="consumer repo root")
    p.add_argument("--root", choices=("context", "docs"), default="context")
    p.add_argument("--layout", choices=("features", "sprints", "epics", "flat"), default="features")
    p.add_argument("--clone", choices=("personal", "work"), default="personal")
    p.add_argument("--default-branch", default="main")
    p.add_argument("--slug", required=True, help="repo slug, used in generated titles")
    p.add_argument("--board", choices=("markdown", "jira"), default="markdown")
    p.add_argument("--tools", default="github", help="comma list: github,godot,atlassian")
    p.add_argument("--index-keys", choices=("none", "scenes", "alembic"), default="none")
    p.add_argument(
        "--decision-policy",
        choices=("preliminary_until_feature_merge", "locked_on_record"),
        default="preliminary_until_feature_merge",
    )
    p.add_argument("--github-repo", default="", help="e.g. HoeZey/quota")
    p.add_argument("--force", action="store_true", help="overwrite pack-owned files")
    p.add_argument("--upgrade", action="store_true", help="protocol files only; never tickets/INDEX current")
    return p.parse_args()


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


def upgrade_target(target: Path) -> int:
    target = target.resolve()
    if not (target / ".git").exists():
        sys.exit(f"not a git repo: {target}")
    pack_path = find_pack_path(target)
    if pack_path is None:
        sys.exit("no context/.ai-native.yml or docs/.ai-native.yml — run /10x:ai-native-init first")
    data = json.loads(pack_path.read_text())
    issues = classify_profile(data)
    root = target / data.get("root", pack_path.parent.name)
    if issues:
        write_review(root, issues + ["`.ai-native.yml` was not modified.", "Protocol files were not overwritten."])
        return 2
    for key in ("slug", "root", "layout", "clone", "default_branch", "board", "tools"):
        if key not in data:
            write_review(root, [f"missing {key}", "`.ai-native.yml` was not modified."])
            return 2
    kw = render_kw(data)
    write_protocol(target, data, kw)
    bumped = bump_pack_version(data)
    if bumped != data:
        pack_path.write_text(json.dumps(bumped, indent=2) + "\n")
    clear_review(root)
    print(f"upgraded protocol under {root} (pack {PACK_VERSION})")
    return 0


def render_kw(data: dict) -> dict[str, str]:
    root_name = data["root"]
    layout = data["layout"]
    clone = data["clone"]
    board = data["board"]
    return {
        "root": root_name,
        "slug": data["slug"],
        "slug_title": slug_title(data["slug"]),
        "instructions_file": user_file(clone),
        "default_branch": data["default_branch"],
        "layout": layout,
        "index_keys": data.get("index_keys", "none"),
        "board_ticket_href": (
            "../features/seed/tickets/S00-01/INDEX.md"
            if layout == "features"
            else "tickets/S00-01/INDEX.md"
        ),
        "memory_commit": (
            f"`{root_name}/` is committed working memory."
            if clone == "personal"
            else f"`{root_name}/` is excluded from git in this clone and stays local working memory; `.ignore` keeps a plain `rg` searching it."
        ),
        "jira_line": (
            f"This repo has no Jira. Product, PM, and engineering contract live under `{root_name}/`."
            if board == "markdown"
            else f"Jira is the product tracker. `{root_name}/` is the engineering contract. Point, don't paste Jira bodies."
        ),
    }


def user_file(clone: str) -> str:
    return "CLAUDE.md" if clone == "personal" else "CLAUDE.local.md"


def install_instructions(target: Path, data: dict, kw: dict[str, str], *, force: bool) -> None:
    """Write the pack-owned instructions file, import it from the user's file, and set the ignores."""
    clone = data["clone"]
    # Resolve the exclude path before any write, so a git failure leaves no un-excluded file behind.
    exclude = git_exclude_path(target) if clone == "work" else None
    write(target / PACK_FILE, render("protocol/CLAUDE.10x.md.tmpl", **kw), force=force)
    imports = [IMPORT_LINE]
    if (
        clone == "work"
        and (target / "AGENTS.md").is_file()
        and not (target / "CLAUDE.md").exists()
        and not (target / ".claude" / "CLAUDE.md").exists()
    ):
        imports.append(TEAM_IMPORT)
    add_missing_lines(target / user_file(clone), imports)
    if clone == "personal":
        add_missing_lines(target / ".gitignore", ["# AI-native (session notes)", ".handoff/", ".ignore"])
        return
    root_name = data["root"]
    entries = ["# AI-native (pack files and working memory)", PACK_FILE, "CLAUDE.local.md", f"{root_name}/", ".ignore", ".handoff/"]
    add_missing_lines(exclude, entries)
    reinclude = f"!/{root_name}/"
    ignore = target / ".ignore"
    if not is_tracked(target, ".ignore"):
        add_missing_lines(ignore, [reinclude])
    elif reinclude not in present_lines(read_text_bytes(ignore)):
        print(
            f"note: .ignore is tracked by git, so it was not edited. Add `{reinclude}` to it yourself "
            f"(or to an untracked ignore file of your own) so a plain `rg` searches {root_name}/."
        )


def write_protocol(target: Path, data: dict, kw: dict[str, str]) -> None:
    root = target / data["root"]
    tools = [t for t in data.get("tools", []) if t not in RETIRED_TOOLS] or ["github"]
    install_instructions(target, data, kw, force=True)
    tools_path = root / "TOOLS.md"
    if "github_repo" in data or not tools_path.is_file():
        write(
            tools_path,
            tools_yaml(tools, data.get("github_repo", ""), data["default_branch"]),
            force=True,
        )
    else:
        print(f"kept {tools_path} (profile has no github_repo; not rewriting it)")
    write(root / "README.md", render("protocol/README.md.tmpl", **kw), force=True)


def main() -> None:
    args = parse_args()
    target = args.target.resolve()
    if args.upgrade:
        raise SystemExit(upgrade_target(target))
    if not (target / ".git").exists():
        sys.exit(f"not a git repo: {target}")
    if not TEMPLATES.is_dir():
        sys.exit(f"templates missing next to skill: {TEMPLATES}")

    tools = [t.strip() for t in args.tools.split(",") if t.strip()]
    tools_text = tools_yaml(tools, args.github_repo, args.default_branch)
    root_name = args.root
    root = target / root_name
    profile = {
        "pack": PACK_VERSION,
        "root": root_name,
        "layout": args.layout,
        "clone": args.clone,
        "default_branch": args.default_branch,
        "slug": args.slug,
        "board": args.board,
        "tools": tools,
        "index_keys": args.index_keys,
        "decision_policy": args.decision_policy,
        "github_repo": args.github_repo,
    }
    if args.board == "jira":
        profile["tracker"] = default_jira_tracker()
    kw = render_kw(profile)

    install_instructions(target, profile, kw, force=args.force)

    write(root / "TOOLS.md", tools_text, force=args.force)
    write(root / "README.md", render("protocol/README.md.tmpl", **kw), force=args.force)

    pack_path = root / ".ai-native.yml"
    if pack_path.is_file() and not args.force:
        print(f"kept {pack_path}")
    elif pack_path.is_file():
        existing = json.loads(pack_path.read_text())
        merged = dict(existing)
        merged.update(profile)
        merged.pop("packs", None)
        if "tracker" not in profile and "tracker" in existing:
            merged["tracker"] = existing["tracker"]
        pack_path.write_text(json.dumps(merged, indent=2) + "\n")
    else:
        write(pack_path, json.dumps(profile, indent=2) + "\n", force=True)

    if args.layout == "features":
        write(root / "INDEX.md", render("layouts/features/repo-INDEX.md.tmpl", **kw), force=False)
        feature = root / "features" / "seed"
        write(feature / "INDEX.md", render("layouts/features/feature-INDEX.md.tmpl", **kw), force=False)
        write(feature / "progress.md", render("layouts/sprints/progress.md.tmpl", **kw), force=False)
        for qid in ("Q1", "Q2", "Q3"):
            write(
                feature / "decisions" / f"{qid}.md",
                render(f"layouts/features/{qid}.md.tmpl", **kw),
                force=False,
            )
        write(
            feature / "tickets" / "S00-01" / "INDEX.md",
            render("tickets/S00-01-INDEX.md.tmpl", **kw),
            force=False,
        )
        write(root / "sprint-planning" / "README.md", render("layouts/features/sprint-planning-README.md.tmpl", **kw), force=False)
        sprint = root / "sprint-planning" / "S00"
        write(sprint / "sprint.yaml", render("layouts/features/sprint.yaml.tmpl", **kw), force=False)
        current_link = "features/seed"
    elif args.layout == "sprints":
        write(root / "INDEX.md", render("layouts/sprints/repo-INDEX.md.tmpl", **kw), force=False)
        sprint = root / "planning" / "sprints" / "S00"
        write(sprint / "INDEX.md", render("layouts/sprints/sprint-INDEX.md.tmpl", **kw), force=False)
        write(sprint / "decisions.md", render("layouts/sprints/decisions.md.tmpl", **kw), force=False)
        write(sprint / "progress.md", render("layouts/sprints/progress.md.tmpl", **kw), force=False)
        write(
            root / "planning" / "tickets" / "S00-01" / "INDEX.md",
            render("tickets/S00-01-INDEX.md.tmpl", **kw),
            force=False,
        )
        current_link = "planning/sprints/S00"
    elif args.layout == "epics":
        write(root / "INDEX.md", render("layouts/epics/repo-INDEX.md.tmpl", **kw), force=False)
        epic = root / "planning" / "epics" / "BOOT"
        write(epic / "INDEX.md", render("layouts/epics/epic-INDEX.md.tmpl", **kw), force=False)
        write(epic / "decisions.md", render("layouts/sprints/decisions.md.tmpl", **kw), force=False)
        write(epic / "progress.md", render("layouts/sprints/progress.md.tmpl", **kw), force=False)
        write(
            root / "planning" / "tickets" / "S00-01" / "INDEX.md",
            render("tickets/S00-01-INDEX.md.tmpl", **kw),
            force=False,
        )
        current_link = "planning/epics/BOOT"
    else:
        write(root / "INDEX.md", render("layouts/flat/repo-INDEX.md.tmpl", **kw), force=False)
        write(
            root / "planning" / "tickets" / "S00-01" / "INDEX.md",
            render("tickets/S00-01-INDEX.md.tmpl", **kw),
            force=False,
        )
        current_link = "planning/tickets"

    if args.board == "markdown":
        write(root / "planning" / "board.md", render("board/board.md.tmpl", **kw), force=False)
        write(root / "planning" / "backlog.md", render("board/backlog.md.tmpl", **kw), force=False)
        write(root / "planning" / "icebox.md", "# Icebox\n\nNot scheduled. Not a board column.\n", force=False)
        write(root / "planning" / "pm-state.md", render("board/pm-state.md.tmpl", **kw), force=False)
        write(root / "planning" / "sprint-log.md", "# Sprint log\n\nPM process notes. Newest first.\n", force=False)
        write(
            root / "CHANGELOG.md",
            "# Changelog\n\n## Unreleased\n\n### Added\n\n### Changed\n\n### Fixed\n",
            force=False,
        )

    write(target / "CONTEXT.md", "# Glossary\n\nUbiquitous language for this repo. Keep this file glossary-only.\n", force=False)
    write(root / "decisions" / "README.md", render("decisions/README.md.tmpl", **kw), force=False)
    print(f"seeded {root_name}/ (layout={args.layout}, clone={args.clone})")
    print(f"instructions: {PACK_FILE}, imported from {user_file(args.clone)}")
    print(f"next: honor {root_name}/INDEX.md ({current_link})")


if __name__ == "__main__":
    main()
