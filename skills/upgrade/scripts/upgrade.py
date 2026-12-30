#!/usr/bin/env python3
"""Refresh a consumer repo's pack-owned protocol to the current pack. Commits and stages nothing.

Overwrites `CLAUDE.10x.md`, `{root}/README.md` and `TOOLS.md` (see `refresh_protocol`), re-adds the
import line to the user's instructions file if it is gone, and bumps `pack` in `.ai-native.yml`.
An incompatible config or an unknown tool stops the run before any write: it writes
`{root}/upgrade-review.md` and exits 2.

Preserves project-owned settings and unknown config keys. Does not rewrite ticket trees or
INDEX current/phase/ticket.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
INIT_SCRIPTS = HERE.parents[2] / "init" / "scripts"


def load(name: str, path: Path):
    if not path.is_file():
        sys.exit(f"init not next to this skill ({path}). Install the full catalog.")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        sys.exit(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def refresh_protocol(init, target: Path, data: dict) -> None:
    root = target / data["root"]
    kw = init.render_kw(data)
    init.install_instructions(target, data, kw, force=True)
    tools_path = root / "TOOLS.md"
    if "github_repo" in data or not tools_path.is_file():
        init.write(
            tools_path, init.tools_yaml(data["tools"], data.get("github_repo", ""), data["default_branch"]), force=True
        )
    else:
        print(f"kept {tools_path} (profile has no github_repo; not rewriting it)")
    init.write(root / "README.md", init.render("protocol/README.md.tmpl", **kw), force=True)


def upgrade_target(init, profile, target: Path) -> int:
    target = target.resolve()
    if not (target / ".git").exists():
        sys.exit(f"not a git repo: {target}")
    pack_path = find_pack_path(target)
    if pack_path is None:
        sys.exit("no context/.ai-native.yml or docs/.ai-native.yml — run /10x:init first")
    data = json.loads(pack_path.read_text())
    root = target / data.get("root", pack_path.parent.name)
    issues = profile.classify_profile(data)
    if issues:
        write_review(root, issues + ["`.ai-native.yml` was not modified.", "Protocol files were not overwritten."])
        return 2
    for key in ("slug", "root", "layout", "clone", "default_branch", "board", "tools"):
        if key not in data:
            write_review(root, [f"missing {key}", "`.ai-native.yml` was not modified."])
            return 2
    # Check the tools before the first write: an unknown one would stop the run after CLAUDE.10x.md was rewritten.
    try:
        init.tools_yaml(data["tools"], data.get("github_repo", ""), data["default_branch"])
    except SystemExit as err:
        write_review(root, [str(err), "`.ai-native.yml` was not modified.", "Protocol files were not overwritten."])
        return 2
    refresh_protocol(init, target, data)
    bumped = {**data, "pack": profile.PACK_VERSION}
    if bumped != data:
        pack_path.write_text(json.dumps(bumped, indent=2) + "\n")
    clear_review(root)
    print(f"upgraded protocol under {root} (pack {profile.PACK_VERSION})")
    if (target / "CONTEXT.md").is_file():
        print(f"note: 10x no longer reads CONTEXT.md. Move its terms under `## Glossary` in {init.user_file(data['clone'])}, then delete it.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=Path("."))
    args = parser.parse_args()
    init = load("pack_init", INIT_SCRIPTS / "init.py")
    profile = load("pack_profile", INIT_SCRIPTS / "profile.py")
    raise SystemExit(upgrade_target(init, profile, args.target.resolve()))


if __name__ == "__main__":
    main()
