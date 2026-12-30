---
name: upgrade
description: >-
  Refresh the pack-owned AI-native protocol (CLAUDE.10x.md, TOOLS.md, the
  context README) from pack templates using context/.ai-native.yml or
  docs/.ai-native.yml. Use when the user says /10x:upgrade or "sync
  the ai-native protocol". Never tickets or INDEX current.
---

# AI-native upgrade

Protocol files only. Instance data stays put. Nothing is committed or staged: the user reviews the diff.

## Do

1. Confirm the consumer repo root.
2. Run from this skill directory:

```bash
uv run scripts/upgrade.py --target <repo-root>
```

`scripts/upgrade.py` lives next to this `SKILL.md`. It reads the templates in `../init/`, and both skills ship in the `10x` plugin.

3. Show stdout. A review file at `{root}/upgrade-review.md` means the config needs the user (a missing key, an incompatible value, or a tool the pack does not know). Nothing was written; the file says what to fix, and the script exits 2. Say so.
4. If stdout has the `CONTEXT.md` note, offer to do that move: the terms go under a `## Glossary` heading in the file it names, unchanged, and `CONTEXT.md` is deleted. Drop the seeded intro line. If the file holds more than a glossary, or the team owns it, ask what to keep. Show the diff.
5. Do not rewrite ticket trees or INDEX `current` / `phase` / `ticket`.
6. Stop. Refresh the plugin itself: `claude plugin marketplace update ai-native`, then `claude plugin update 10x@ai-native`, then restart Claude Code. A pinned marketplace stays on its tag; the README says how to move it to another release.

## What it does

Every run, after the config checks pass:

- Overwrites the pack-owned `CLAUDE.10x.md` whole and `{root}/README.md`.
- Adds `@CLAUDE.10x.md` to `CLAUDE.md` (personal clone) or `CLAUDE.local.md` (work clone) when the line is gone. It never edits the rest of that file.
- Rewrites `TOOLS.md` when the profile records `github_repo` or the file is missing. Otherwise the file is kept.
- Prints a note when a root `CONTEXT.md` is still there. The script does not touch that file.
- Bumps `pack` in `.ai-native.yml`. Every other key stays, including ones it does not recognize.

A second run changes nothing.
