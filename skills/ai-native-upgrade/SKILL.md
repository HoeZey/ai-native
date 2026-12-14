---
name: ai-native-upgrade
description: >-
  Refresh the pack-owned AI-native protocol (CLAUDE.10x.md, TOOLS.md, the
  context README) from pack templates using context/.ai-native.yml or
  docs/.ai-native.yml, and move a repo an older pack set up onto
  CLAUDE.10x.md. Use when the user says /10x:ai-native-upgrade or "sync the
  ai-native protocol". Never tickets, board cards, or INDEX current.
disable-model-invocation: true
---

# AI-native upgrade

Protocol files only. Instance data stays put. Nothing is committed or staged: the user reviews the diff.

## Do

1. Confirm the consumer repo root.
2. Run from this skill directory:

```bash
uv run scripts/upgrade.py --target <repo-root>
```

`scripts/upgrade.py` lives next to this `SKILL.md`. It reads the templates in `../ai-native-init/`, and both skills ship in the `10x` plugin.

3. Show stdout. A review file at `{root}/upgrade-review.md` means something needs the user (an incompatible config value, notes the script could not move, or a file it could not safely change). It says what to do by hand, and the script exits 2. Say so.
4. Do not rewrite ticket trees, `board.md` cards, or INDEX `current` / `phase` / `ticket`.
5. Stop. Refresh the plugin itself with `claude plugin update 10x@ai-native`.

## What it does

Every run:

- Overwrites the pack-owned `CLAUDE.10x.md` whole and `{root}/README.md`.
- Adds `@CLAUDE.10x.md` to `CLAUDE.md` (personal clone) or `CLAUDE.local.md` (work clone) when the line is gone. It never edits the rest of that file.
- Refreshes `TOOLS.md` when the profile records `github_repo`. Without it the file is kept, minus any `graft` row.
- Migrates `.ai-native.yml`: removes `packs`, drops `graft` from `tools`, bumps `pack`. Every other key stays, including ones it does not recognize.

A repo an older pack set up for another tool also gets a migration:

1. The project notes move to the end of `CLAUDE.md` (or `CLAUDE.local.md`), under the import: the project region of the adapter in `.cursor/skills/10x-<slug>/` and the body of `.cursor/rules/<slug>-project.mdc`. The text the old pack wrote there is not a note and is dropped.
2. It deletes what the pack generated: `.cursor/rules/<slug>-ai-native-engineering.mdc`, `.cursor/rules/<slug>-project.mdc`, `.cursor/rules/graft.mdc`, `.cursorignore`, `.cursor/skills/10x-<slug>/`, and the `graft` entry in `.cursor/mcp.json`. When `.cursor/mcp.json` holds nothing else, the file goes too.
3. Work clone: the old init's `.gitignore` entries move to `.git/info/exclude`. The excludes are written before `.gitignore` changes, so a run that stops halfway can be run again.
4. Any other file in the folders those paths sit in stays untouched. The script lists each one. Show that list to the user.

It deletes a file only while it holds what a released pack wrote. Trailing spaces and blank lines do not count as a change. Otherwise:

- The engineering rule with text added after the pack's: the added text moves under the import like the other notes, then the rule goes. Changed anywhere else: it stays, with a note in the review file.
- The graft rule or `.cursorignore`, changed: it stays and is listed. In a work clone, a `.cursorignore` that git tracks is the team's file: it stays and is listed.
- A `.cursor/mcp.json` that is not plain JSON and may still name graft: it stays, with a note in the review file.
- A slug is turned into file names only when the old layout is there. A slug whose names would point outside the old folder: those files are not looked for, and the review file says what to move and delete by hand.

An adapter whose project markers are gone is kept, with a note in the review file, so no notes are lost. A second run changes nothing.
