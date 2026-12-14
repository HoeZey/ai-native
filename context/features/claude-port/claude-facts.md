# Claude Code facts the port depends on

Checked against code.claude.com docs on 2026-12-12. Claude Code changes fast. Re-check a fact before you build a ticket on it. "Not documented" means the docs pages read did not say. It does not mean "no".

## 1. Project instructions (replaces `.cursor/rules/*.mdc`)

- Load order, broadest first: managed policy, `~/.claude/CLAUDE.md`, `./CLAUDE.md` or `./.claude/CLAUDE.md`, `./CLAUDE.local.md`. Files in ancestor directories load at launch. Files in subdirectories load when Claude works there. [memory](https://code.claude.com/docs/en/memory.md)
- `@path` imports in CLAUDE.md, up to four hops, resolved relative to the importing file. A path in backticks is not imported.
- `.claude/rules/*.md` exists. Frontmatter `paths:` (glob list) scopes a rule to matching files. That is the equivalent of a Cursor rule with `globs:`.
- There is no `alwaysApply` flag. Root `CLAUDE.md` always loads, so it is the `alwaysApply` equivalent. The docs do not say whether a `.claude/rules/` file without `paths:` loads every session. Verify before relying on it.
- The docs say `AGENTS.md` is read as project instructions in place of `CLAUDE.md`. `AGENTS.local.md`, `AGENTS.override.md`, and `.agents/` are not read. Cursor also reads `AGENTS.md`. This matters if the catalog targets both tools (see [opportunities.md](opportunities.md) §1).

## 2. Skills (replaces `.cursor/skills/`)

- Locations: `~/.claude/skills/<name>/SKILL.md`, `.claude/skills/<name>/SKILL.md`, and `<plugin>/skills/<name>/SKILL.md`. Not `~/.agents/skills/`. [skills](https://code.claude.com/docs/en/skills.md)
- Frontmatter: `name`, `description`, `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `allowed-tools`, `disallowed-tools`, `model`, `effort`, `context` (`fork`), `agent`, `background`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`.
- Arguments: `$ARGUMENTS`, `$ARGUMENTS[N]` or `$N`, named via `arguments:`. With no placeholder in the skill, Claude Code appends `ARGUMENTS: <value>`, so `/multi-agent-implement S00-01` keeps working unchanged.
- Precedence: enterprise, then personal (`~/.claude`), then project. Plugin skills are namespaced (`/plugin:skill`), so they never collide. This turns the README note about `~/.cursor/skills` shadowing `~/.agents/skills` upside down: in Claude Code, a personal copy shadows a project copy.

## 3. Subagents (replaces "nested Task")

- The tool is `Agent`. Named definitions live in `.claude/agents/*.md`, `~/.claude/agents/`, or a plugin's `agents/`. [sub-agents](https://code.claude.com/docs/en/sub-agents.md)
- Frontmatter: `name`, `description`, `tools`, `disallowedTools`, `model`, `permissionMode` (including `plan`), `maxTurns`, `skills` (preload), `mcpServers`, `hooks`, `memory`, `background`, `omitClaudeMd`, `effort`, `isolation` (`worktree`), `initialPrompt`, and others.
- Nesting is allowed up to 3 levels below the main session. `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` turns it off.
- `isolation: worktree` creates worktrees under `.claude/worktrees/`, branched from the **default branch** unless `worktree.baseRef` is `head`. A worktree with no changes and no new commits is removed at once. Otherwise it stays until a sweep governed by `cleanupPeriodDays`. [worktrees](https://code.claude.com/docs/en/worktrees.md)
  - Consequence: auto-isolation does not branch from an arbitrary SHA (the program head, or a reviewed commit). Program mode still needs explicit `git worktree add`. See [opportunities.md](opportunities.md) §3.
- A running or finished agent can be continued with `SendMessage` (by id or name). That is exactly "resume the same integrator" in `program.md`.
- `run_in_background` on the Agent tool, plus completion notifications, gives non-blocking waves.

## 4. Other multi-agent features

- **Agent teams**: experimental and off by default (`CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`). Interactive sessions only, one team per session, no nested teams. Not a foundation for a catalog yet. [agent-teams](https://code.claude.com/docs/en/agent-teams.md)
- **Workflow tool**: present in this Claude Code build (deterministic JS scripts with `agent()`, `parallel()`, `pipeline()`, phases, and resume). It was not found in the public docs pages read. It needs explicit user opt-in per run and spends tokens in bursts.

## 5. Plan mode

- Plan files live in `~/.claude/plans/` (configurable with `plansDirectory`). Entered with Shift+Tab, `--permission-mode plan`, or `permissions.defaultMode`. [permission-modes](https://code.claude.com/docs/en/permission-modes.md)
- The docs do not say whether a skill can put the session into plan mode. A subagent can run with `permissionMode: plan`.
- There is no "Agent mode". The other modes are default, acceptEdits, auto, and bypass.

## 6. MCP

- `.mcp.json` at the repo root, top-level `mcpServers`, the same shape as `.cursor/mcp.json`. `init.py`'s `merge_graft_mcp` needs only a different path. [mcp](https://code.claude.com/docs/en/mcp.md)
- Project servers prompt for approval once in interactive sessions. Settings: `enableAllProjectMcpServers`, `enabledMcpjsonServers`.
- GitHub in this setup is `mcp__github__*` (a connector) or `gh`. Not `plugin-github-github`.

## 7. Ignore files (replaces `.cursorignore`)

- No `.cursorignore` equivalent is documented. `.claudeignore` has no effect. [permissions](https://code.claude.com/docs/en/permissions.md)
- The docs do not say how Glob and Grep treat `.gitignore`, or how to re-include a gitignored path.
- `permissions.deny` with `Read(...)` patterns hides paths. That is the opposite of what `.cursorignore` does here: it re-includes `graft/` and a gitignored `context/`.
- `.worktreeinclude` copies gitignored files into new worktrees. That is relevant when `clone: work` gitignores `context/` and a story worktree needs it.
- Open: whether a ripgrep `.ignore` with `!/graft/` re-includes it for Claude's Grep and Glob. `init.py` already gitignores `.ignore`. Prototype ticket in [INDEX.md](INDEX.md).

## 8. Hooks

- 35 events, including `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `SubagentStart`, `SubagentStop`, `Stop`, `PreCompact`, `PostCompact`, `WorktreeCreate`, `WorktreeRemove`, `InstructionsLoaded`, and `SessionEnd`. [hooks](https://code.claude.com/docs/en/hooks.md)
- Hooks can live in `.claude/settings.json`, in a plugin's `hooks/hooks.json`, and in **skill or subagent frontmatter** (skill hooks run only after the skill is invoked).

## 9. Unattended runs

- `claude -p` runs without a session (`--output-format json`, `--allowedTools`, `--permission-mode`). `--continue` / `--resume <id>` continue one. [headless](https://code.claude.com/docs/en/headless.md)
- `/loop` repeats inside a session. Cloud scheduled tasks (routines) run on cron, API, or GitHub triggers. `claude --bg` starts a background session.

## 10. Plugins

- One plugin bundles `.claude-plugin/plugin.json`, `skills/`, `agents/`, `hooks/hooks.json`, and `.mcp.json`. [plugins](https://code.claude.com/docs/en/plugins/create.md)
- Private marketplace from any git host: `/plugin marketplace add <git-url>#<ref>` (a ref pins a release), then `/plugin install <name>@<marketplace>`. Uses the existing git credentials (SSH key or HTTPS helper). [install](https://code.claude.com/docs/en/plugins/install.md)
