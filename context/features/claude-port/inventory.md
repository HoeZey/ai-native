# Inventory: where the catalog is coupled to Cursor

Sweep of the working tree on `feat/drop-scrum-board`, 2026-12-12 (uncommitted scrum-board removal included). Line numbers move. Re-grep before editing:

```bash
grep -rnE 'cursor|\.mdc|alwaysApply|Agent mode|Plan mode|IDE|new chat|fresh chat|Task\b' skills/ scripts/ context/README.md README.md release-please-config.json
```

Severity:

- **P0**: Claude Code cannot use the catalog at all until this is fixed.
- **P1**: the generator (`ai-native-init` / `ai-native-upgrade`) emits Cursor-only files, so every consumer repo inherits the problem.
- **P2**: skill prose that names Cursor UI or Cursor paths. Still works, but misleads the agent.
- **OK**: already tool-neutral. Do not touch.

## P0: nothing loads in Claude Code

| # | Where | What | Why it blocks |
|---|---|---|---|
| 0.1 | `README.md:68`, `~/.agents/skills/` | `npx skills add` installed the catalog into `~/.agents/skills/`. | Claude Code loads skills from `~/.claude/skills/`, `.claude/skills/`, and plugins. A Claude Code session in this repo on 2026-12-12 listed none of `10x-engineer`, `implement`, `multi-agent-implement`, and so on. `~/.claude/skills/` holds only `synced/`. |
| 0.2 | `.cursor/rules/ai-native-ai-native-engineering.mdc` | The entry point: an `alwaysApply` rule that names `/10x-engineer` then `/10x-ai-native` and the INDEX read order. | Claude Code does not read `.cursor/rules/`. The router never fires, so the agent never reads `context/INDEX.md` unless told to. |
| 0.3 | `.cursor/rules/ai-native-project.mdc` | Project conventions companion. | Same. Never read. |
| 0.4 | `.cursor/rules/graft.mdc` | Graft-first protocol. | Same. Claude greps instead of asking graft. |
| 0.5 | `.cursor/skills/10x-ai-native/SKILL.md` | Repo adapter (path remaps). | Claude Code reads project skills from `.claude/skills/`, not `.cursor/skills/`. |
| 0.6 | `.cursor/mcp.json` | Graft MCP server. | Claude Code reads project MCP servers from `.mcp.json` at the repo root. Also: `graft` was not on `PATH` in the Claude Code shell on 2026-12-12. Check the install before relying on the MCP. |

## P1: the generator writes Cursor files into every consumer

`skills/ai-native-init/scripts/init.py`:

| Line | Writes |
|---|---|
| 84 | TOOLS.md `graft` row: "MCP in .cursor/mcp.json; protocol in .cursor/rules/graft.mdc" |
| 88 | TOOLS.md `github` row: "Cursor plugin MCP plugin-github-github; or gh" |
| 93 | TOOLS.md `godot` row: "protocol in .cursor/rules/godot-ai-tools.mdc" |
| 156 | adapter path `.cursor/skills/10x-<slug>/SKILL.md` |
| 185, 440 | companion `.cursor/rules/<slug>-project.mdc` |
| 260 | `memory_commit` text: "`.cursorignore` re-includes it" |
| 275–286, 336–347 | `graft.mdc`, `<slug>-ai-native-engineering.mdc`, `.cursorignore`, `.cursor/mcp.json` (written twice: `write_protocol` and `main`) |
| 357 | `clone: work` gitignores `.cursorignore` |
| 450 | stdout names the `.cursor/skills/` adapter |

Templates under `skills/ai-native-init/templates/`:

| File | Cursor coupling |
|---|---|
| `protocol/always-apply.mdc.tmpl` | `.mdc` frontmatter (`alwaysApply: true`); line 16 `.cursor/rules/<slug>-project.mdc`; line 41 `.cursorignore` |
| `protocol/project.mdc.tmpl` | `.mdc` frontmatter |
| `protocol/graft.mdc` | `.mdc` frontmatter. The body is tool-neutral (43 lines) |
| `protocol/cursorignore.tmpl` | the whole file |
| `protocol/README.md.tmpl` | line 4 `adapter: .cursor/skills/...`; line 11 `.cursor/rules/...` |
| `adapter/SKILL.md.tmpl` | line 15 and line 40 `.cursor/rules/<slug>-project.mdc` |
| `tickets/S00-01-INDEX.md.tmpl` | line 19 AC: "`.cursorignore` re-includes `graft/`" |

Other P1:

| Where | What |
|---|---|
| `skills/ai-native-upgrade/SKILL.md:4` | description: "alwaysApply rule, graft.mdc, .cursorignore" |
| `skills/ai-native-init/SKILL.md:22` | reads `.cursor/rules/<slug>-project.mdc` before asking |
| `scripts/test_consumer_roundtrip.py:101–107, 162–164, 217, 229` | asserts `.cursor/` paths. These tests are the spec for the generator, so they change with it |
| `release-please-config.json:9` | `exclude-paths: .cursor/skills` |
| Consumer repos (Quota, Jarvis, braid-connection-designer) | already carry the `.cursor/` files. Upgrade needs a migration, not only new templates |

## P2: skill prose that assumes Cursor

| Where | Says | Claude Code reality |
|---|---|---|
| `skills/10x-engineer/SKILL.md:48, 79–80` | "Switch to Plan mode", "BUILD-PROGRAM and ticket mode run in Agent mode" | Claude Code has plan mode. It has no "Agent mode"; the opposite of plan mode is the default or auto-accept permission mode |
| `skills/10x-engineer/SKILL.md:52` | "a fresh Agent chat" | new session (`/clear`, a new terminal, or `claude -p`) |
| `skills/10x-engineer/SKILL.md:78, 85, 91` | "Nested Task", "cannot open a new IDE chat" | the tool is `Agent`, not `Task`. See [opportunities.md](opportunities.md) §5 on whether "fresh chat" still needs a human |
| `skills/multi-agent-implement/SKILL.md:21, 28, 30` | "Task tool", "Agent mode", "Fresh Agent-mode chat" | same |
| `skills/multi-agent-implement/program.md:34, 141`, `manifest-template.md:7` | "does not read `~/.cursor/plans/`" | Claude Code plan files live in `~/.claude/plans/`. The rule (the manifest is the only contract) still holds. Only the path changes |
| `skills/multi-agent-implement/program.md:40, 42` | "Before the first Task", "Cursor worktree limits" | Agent tool; Claude Code worktree behaviour (see [claude-facts.md](claude-facts.md)) |
| `skills/code-review/SKILL.md:37` | "applicable .cursor/rules (including path-scoped rules)" | `CLAUDE.md` files, `.claude/rules/`, `AGENTS.md` |
| `skills/ship-ticket/SKILL.md:17, 63` | `.cursor/rules/branch-naming.mdc` | wherever the consumer keeps branch rules after the port |
| `skills/research/SKILL.md:26` | "May run as a background agent" | maps directly onto `Agent` with `run_in_background`. Wording only |
| `skills/ai-native-init/SKILL.md:51, 57` | "in a **new** chat", "as a Task" | wording |
| `README.md:62, 68` | `.cursorignore`, `~/.cursor/skills` shadowing | rewrite for Claude install paths |
| `REFERENCES.md` (Memory layer) | "`.cursorignore` (not ripgrep `.ignore`)" | the reason no longer holds: Claude Code's search is ripgrep-based. See [claude-facts.md](claude-facts.md) §7 |
| `context/README.md:4, 11`, `context/TOOLS.md` | dogfood copies of the template output | regenerate with upgrade after the generator changes. Do not hand-edit |

"chat" in general (`implement chat`, `plan chat`) is fine as a word for a session. Not worth a sweep on its own.

## OK: already tool-neutral

- The whole `context/` contract: INDEX router, `layout`, ticket dirs (`INDEX.md` + `plan.md`), `current` vs `ac`, statuses, decision policy, `.ai-native.yml`.
- `SKILL.md` format. `name`, `description`, and `disable-model-invocation` are Claude Code skill frontmatter too. Skill directories with sibling files (`prompts.md`, `program.md`, templates, `scripts/`) work the same.
- `scripts/` (`init.py`, `upgrade.py`, `sprint.py`, `select-pack.py`, tests): stdlib Python, invoked through Bash.
- Git-only mechanics: worktrees, three-dot diffs, branch-per-story, `.runs/` state.
- `graft` CLI and its MCP server: tool-neutral. Only the registration file moves.
- grill-me, grill-me-with-docs, write-a-prd, to-issues, wayfinder, tdd, prototype, diagnosing-bugs, qa, sprint-planning, handoff: no Cursor-specific text beyond the word "chat".
