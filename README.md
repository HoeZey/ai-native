# AI-native

Private catalog of 10x process skills, plus **init/upgrade** for a `context/` (or `docs/`) working-memory layer.

## Install

This repo is a Claude Code marketplace that ships one plugin, `10x`. The repo is private, so `git` needs credentials on your machine: an SSH key loaded in your agent, or `gh auth login` followed by `gh auth setup-git` for HTTPS.

```bash
claude plugin marketplace add HoeZey/ai-native
claude plugin install 10x@ai-native
```

In a session the same two steps are `/plugin marketplace add HoeZey/ai-native` and `/plugin install 10x@ai-native`. To do both in one command: `claude plugin install 10x --marketplace HoeZey/ai-native`. Start a new session, or run `/reload-plugins`, to load it.

Every skill is namespaced: `/10x:<skill>`, for example `/10x:grill-me`.

Pin a release by adding `#vX.Y.Z` to the marketplace source. The plugin ships from the first release after 2.0.0; older tags have no plugin manifest and cannot be pinned.

```bash
claude plugin marketplace add HoeZey/ai-native#vX.Y.Z
claude plugin install 10x@ai-native
```

Update:

```bash
claude plugin marketplace update ai-native
claude plugin update 10x@ai-native
```

Then restart Claude Code. A marketplace added without a pin follows the default branch, so this picks up the latest release. A pinned marketplace stays on its tag. To move to another release, remove it and add it again with the new tag:

```bash
claude plugin marketplace remove ai-native   # also uninstalls 10x
claude plugin marketplace add HoeZey/ai-native#vX.Y.Z
claude plugin install 10x@ai-native
```

In a consumer repo:

```bash
/10x:init
# default --root context  (pass --root docs if the contract should live in docs/)
```

That writes INDEX, a feature ticket dir, and the pack-owned `CLAUDE.10x.md` (protocol, phase map, path remaps). It adds one line, `@CLAUDE.10x.md`, to `CLAUDE.md` and never edits the rest of that file. Pass `--clone work` to keep it all out of the team's git: the line goes in `CLAUDE.local.md`, then `CLAUDE.10x.md`, `CLAUDE.local.md`, `context/`, `.ignore` and `.handoff/` go in `.git/info/exclude` (`.gitignore` is untouched), and an `.ignore` holding `!/context/` keeps a plain `rg` searching `context/`. A work clone with a team `AGENTS.md` and no `CLAUDE.md` also gets `@AGENTS.md` in `CLAUDE.local.md`. It does not copy this catalog into the project. Default layout is `features`, which also seeds `sprint-planning/`. Pass `--layout sprints` for the older shape. `sprints`, `epics`, and `flat` stay available.

`/10x:upgrade` reads `context/.ai-native.yml` (or `docs/.ai-native.yml`), overwrites the pack-owned `CLAUDE.10x.md` and `{root}/README.md`, re-adds the import line if it is missing, refreshes `TOOLS.md` when the profile records `github_repo`, and bumps `pack`. Unknown config keys stay. If an older version left a root `CONTEXT.md`, it says to move the terms under `## Glossary` in your `CLAUDE.md` or `CLAUDE.local.md`, where the glossary lives now. It commits nothing: review the diff. A profile it cannot use (a missing key, an incompatible value, an unknown tool) goes to `{root}/upgrade-review.md` and nothing is written. It does not rewrite ticket trees or INDEX `current`.

## Working memory

This catalog dogfoods its own stack. Tickets and INDEX live under [`context/`](context/). **Do not use GitHub Issues for ticket AC.**

## Workflow

Every skill is a `/10x:<skill>` command, and asking for it in words works too ("implement CP-12"). Each phase skill ends by naming the next one. One phase per session.

- Too big for one session: `/10x:wayfinder`, then `/10x:write-a-prd`.
- An idea: `/10x:grill-me` (or `/10x:grill-me-with-docs`), then `/10x:write-a-prd`.
- Facts outside the repo: `/10x:research`, then `/10x:grill-me`.
- A question talking can't settle: `/10x:prototype`, then `/10x:handoff`.
- Context about to reset: `/10x:handoff`, then the command it names.
- A PRD: `/10x:write-a-prd`, then `/10x:to-issues`.
- Tickets: `/10x:to-issues`, then `/10x:implement KEY [KEY…]`, or `/10x:program plan` and `/10x:program run <manifest>` for many.
- A sprint: `/10x:sprint-planning`, then `/10x:implement KEY`.
- A PR or branch to review: `/10x:review <PR or branch>`.
- A reported bug: `/10x:qa`, then `/10x:implement KEY`. A hard bug: `/10x:diagnosing-bugs`, then `/10x:review <branch>`.
- After merge: nothing to type. The next session in the repo sees that the work is in its base branch, moves the tickets from `in_review` to `done`, and removes the story branches, the program branch and leftover worktrees (`/10x:close-merged`). Remote branches and `.runs/` stay.

`/10x:tdd` is the test loop the builder runs. Call it yourself for one behaviour with no ticket. Setup and upgrade: `/10x:init`, `/10x:upgrade`.

## Layout

- `skills/` — the `10x` plugin's skills, run as `/10x:<skill>`
- `agents/` — the plugin's subagents (story-lead, builder, the three reviewers, remediator, integrator), launched as `10x:<agent>`
- `.claude-plugin/` — plugin and marketplace manifests. `hooks/` — the plugin's hook config and scripts
- `scripts/` — repo checks and their tests, run in CI. Not shipped as skills
- Init templates live under `skills/init/templates/` so they ship with the skill
- `context/` — committed working memory (features, sprint plans, INDEX)
- `REFERENCES.md` — human credits (Matt / BONDage). Not loaded as a skill.

## Versioning

`main` is the release branch. Feature branches from `main`. Merging conventional commits to `main` opens a **release-please** PR that updates `CHANGELOG.md` and the version; merging *that* PR tags `vX.Y.Z`.

## Default branch of *this* repo

`main`. Consumers choose their own `--default-branch` (Quota uses `develop`).
