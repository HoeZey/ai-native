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

`scripts/upgrade.py` lives next to this `SKILL.md`. It reads the templates in `../ai-native-init/`, and both skills ship in the `10x` plugin. Run the plugin's copy: a copy inside the repo's own `.claude/` changes nothing, writes the review file and exits 2, because it would take its own folder for a catalog copy.

3. Show stdout. A review file at `{root}/upgrade-review.md` means something needs the user (an incompatible config value, notes the script could not move, or a file it could not safely change). It says what to do by hand, and the script exits 2. Say so.
4. Do not rewrite ticket trees, `board.md` cards, or INDEX `current` / `phase` / `ticket`.
5. Stop. Refresh the plugin itself: `claude plugin marketplace update ai-native`, then `claude plugin update 10x@ai-native`, then restart Claude Code. A pinned marketplace stays on its tag; the README says how to move it to another release.

## What it does

Every run:

- Overwrites the pack-owned `CLAUDE.10x.md` whole and `{root}/README.md`.
- Adds `@CLAUDE.10x.md` to `CLAUDE.md` (personal clone) or `CLAUDE.local.md` (work clone) when the line is gone. It never edits the rest of that file.
- Refreshes `TOOLS.md` when the profile records `github_repo`. Without it the file is kept, minus any `graft` or `trail` row.
- Migrates `.ai-native.yml`: removes `packs`, drops `graft` and `trail` from `tools`, bumps `pack`. Every other key stays, including ones it does not recognize.

A repo an older pack set up also gets a migration for each of its two layouts. A repo can have both.

### The layout the old pack generated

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

### A layout ported by hand to `.claude/`

The script looks for it only when `.claude/rules/<slug>-ai-native-engineering.md` or `.claude/skills/10x-<slug>/` is there. Then:

1. The project notes move to the end of `CLAUDE.md` (or `CLAUDE.local.md`), under the import: the project region of `.claude/skills/10x-<slug>/SKILL.md`. The text the old pack wrote there is dropped.
2. It deletes `.claude/rules/<slug>-ai-native-engineering.md`, `.claude/skills/10x-<slug>/`, and each copied catalog skill folder `.claude/skills/<name>/`. A folder is a copy when its name is one the catalog has ever shipped (the fixed list `CATALOG_SKILLS` in `scripts/upgrade.py`, retired skills included), its `SKILL.md` says `name: <name>`, and git has no uncommitted change in it: every file in it is committed and unchanged. A folder git does not track at all has no history to check, so it goes on its name and `name:` alone.
3. Everything else under `.claude/` stays, the repo's own skills included. The script lists each file (a `worktrees/` folder as one entry). Show that list to the user.

A work clone's old `.gitignore` entries move to `.git/info/exclude` as above, whichever layout it has.

It deletes the rule and the adapter only while they hold what the pack wrote, and a catalog-named folder only on the tests in step 2. That is a name test, not a content test: an untracked folder with the right name and `name:` goes even if its text was edited. Anything else it keeps and notes in the review file, and the script exits 2:

- The engineering rule is the one the pack wrote when, with its front matter dropped and its old rule paths turned into `.claude/rules/` names, it matches a released version. Text added after it moves under the import like the other notes. Changed anywhere else: it stays.
- A folder named like a catalog skill stays when its `SKILL.md` is missing, is a symlink or names another skill, when it holds a symlink, when it is a symlink, or when git tracks it and any file in it is modified, staged, deleted, untracked or ignored. A repo's own skill can share a catalog name, so these folders are looked at only once the rule or the `10x-<slug>` folder is found.
- Once the rule and the adapter are gone, later runs no longer find the layout. They copy each review line about a kept catalog-named folder from the last review file while that folder is still there, and exit 2. A run that stops early (run from inside `.claude/`, or an incompatible config) copies them too. They do not delete it. Delete the folder, or delete the review file once you decide to keep the folder as the repo's own.
- An adapter whose project markers are gone stays, as above.
- When `.claude`, `.claude/rules` or `.claude/skills` is a symlink, nothing under `.claude/` is changed. The review file says what to do by hand.
- A slug whose file names would point outside `.claude/` is not turned into paths.
