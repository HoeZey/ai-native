---
name: init
description: >-
  Seed the AI-native memory layer (context/ or docs/ INDEX, ticket dirs), write
  the pack-owned CLAUDE.10x.md, and add one import line to the user's
  CLAUDE.md or CLAUDE.local.md. Use when the user says /10x:init,
  "init ai-native", or "seed working memory". Run scripts/init.py; do not
  invent the tree by hand.
---

# AI-native init

Seed working memory into the **current git repo**. Do not copy Quota or Jarvis docs. Do not write INDEX/README from memory — run the script.

## Preconditions

- The `10x` plugin is installed (this catalog).
- Cwd is a git repo. Stop if not.

## Parameters (inspect first)

Read an existing `{root}/.ai-native.yml` and the user-owned instructions file (`CLAUDE.md`, or `CLAUDE.local.md` in a work clone) before asking. Reuse recorded `decision_policy`, `tracker`, and branch. Ask only for material choices that are still missing.

| Flag | Default | Notes |
|------|---------|--------|
| `--root` | `context` | `docs` if they already want the contract in `docs/` |
| `--layout` | `features` | `sprints`, `epics`, or `flat` |
| `--clone` | `personal` | `work` keeps `CLAUDE.10x.md`, `CLAUDE.local.md`, `{root}/`, `.ignore`, and `.handoff/` out of git through `.git/info/exclude`. It never edits `.gitignore` |
| `--default-branch` | `main` | e.g. `develop` |
| `--slug` | (required) | names the generated titles |
| `--board` | `markdown` | `markdown`: local tickets, no tracker. `jira` records a `tracker` object |
| `--decision-policy` | `preliminary_until_feature_merge` | `locked_on_record` keeps an existing locked store. Do not set that to change another repo's policy |
| `--tools` | `github` | add `godot` / `atlassian` |
| `--index-keys` | `none` | `scenes` or `alembic` |
| `--github-repo` | empty | `HoeZey/quota` |

## What it writes

- `CLAUDE.10x.md`: the protocol, a compact phase map, and the path remaps. The pack owns it; upgrade overwrites it.
- One import line, `@CLAUDE.10x.md`, in `CLAUDE.md` (personal clone) or `CLAUDE.local.md` (work clone). The file is created if missing. The line is added only if absent. The rest of the file is never edited.
- Work clone with a team `AGENTS.md` and no `CLAUDE.md`: also `@AGENTS.md` in `CLAUDE.local.md`, so Claude Code keeps reading the team file.
- Work clone: an `.ignore` holding `!/{root}/`, so a plain `rg` still searches the excluded `{root}/`. If the team already tracks `.ignore` in git, init leaves it alone and prints a note asking you to add `!/{root}/` yourself.
- `{root}/` (INDEX, ticket dirs, `TOOLS.md`, `README.md`, `.ai-native.yml`).
- No glossary. `/10x:grill-me-with-docs` adds a `## Glossary` section to the user-owned instructions file when the first term resolves.

## Do

1. Confirm parameters back in one line.
2. Run from this skill directory:

```bash
uv run scripts/init.py --target <repo-root> --slug <slug> [flags]
```

`scripts/init.py` lives next to this `SKILL.md`.

3. Show the script stdout. Do not hand-edit seeded protocol files in the same turn unless the script failed.
4. Stop. Next, the human reviews the seeded tree and commits it, then sets `S00-01` to `done`. The first real work starts with `/10x:grill-me` or `/10x:wayfinder`. `S00-01` is a checklist for that review, not a story for `/10x:implement`: it has no scope to build.

## Do not

- Invent `.tscn` filenames or alembic revision ids
- Copy `epics/` into `CLAUDE.10x.md`
- Start `/10x:implement` or `/10x:program` from this session
- Overwrite an existing INDEX `current` (script skips INDEX if present unless `--force`)
