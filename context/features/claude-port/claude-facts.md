# Claude Code facts the port depends on

Checked against code.claude.com docs on 2026-12-12. Claude Code changes fast. Re-check a fact before you build a ticket on it. "Not documented" means the docs pages read did not say. It does not mean "no".

## 1. Project instructions (replaces `.cursor/rules/*.mdc`)

- Load order, broadest first: managed policy, `~/.claude/CLAUDE.md`, `./CLAUDE.md` or `./.claude/CLAUDE.md`, `./CLAUDE.local.md`. Files in ancestor directories load at launch. Files in subdirectories load when Claude works there. [memory](https://code.claude.com/docs/en/memory.md)
- `@path` imports in CLAUDE.md, up to four hops, resolved relative to the importing file. A path in backticks is not imported.
- `.claude/rules/*.md` exists. Frontmatter `paths:` (glob list) scopes a rule to matching files. That is the equivalent of a Cursor rule with `globs:`.
- There is no `alwaysApply` flag. Root `CLAUDE.md` always loads, so it is the `alwaysApply` equivalent. A `.claude/rules/` file without `paths:` loads at launch: "Rules without `paths` frontmatter are loaded at launch with the same priority as `.claude/CLAUDE.md`" (rechecked 2026-12-14). `~/.claude/rules/` also loads, before project rules. Only those names auto-load; a file like `CLAUDE.10x.md` loads only through an `@` import. An import that resolves outside the working directory shows an approval dialog on first use.
- `AGENTS.md` is read only when no `CLAUDE.md`, `.claude/CLAUDE.md`, or `CLAUDE.local.md` exists in the working directory or above (rechecked 2026-12-14). `AGENTS.local.md`, `AGENTS.override.md`, and `.agents/` are not read. Cursor also reads `AGENTS.md`. This matters if the catalog targets both tools (see [opportunities.md](opportunities.md) §1).

## 2. Skills (replaces `.cursor/skills/`)

- Locations: `~/.claude/skills/<name>/SKILL.md`, `.claude/skills/<name>/SKILL.md`, and `<plugin>/skills/<name>/SKILL.md`. Not `~/.agents/skills/`. [skills](https://code.claude.com/docs/en/skills.md)
- Frontmatter: `name`, `description`, `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `allowed-tools`, `disallowed-tools`, `model`, `effort`, `context` (`fork`), `agent`, `background`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`.
- `disallowed-tools` holds only during the turn that invokes the skill. An `allowed-tools` grant clears after that turn (rechecked 2026-12-14).
- Arguments: `$ARGUMENTS`, `$ARGUMENTS[N]` or `$N`, named via `arguments:`. With no placeholder in the skill, Claude Code appends `ARGUMENTS: <value>`, so `/multi-agent-implement S00-01` keeps working unchanged.
- Precedence: enterprise, then personal (`~/.claude`), then project. Plugin skills are namespaced (`/plugin:skill`), so they never collide. This turns the README note about `~/.cursor/skills` shadowing `~/.agents/skills` upside down: in Claude Code, a personal copy shadows a project copy.

## 3. Subagents (replaces "nested Task")

- The tool is `Agent`. Named definitions live in `.claude/agents/*.md`, `~/.claude/agents/`, or a plugin's `agents/`. [sub-agents](https://code.claude.com/docs/en/sub-agents.md)
- Frontmatter: `name`, `description`, `tools`, `disallowedTools`, `model`, `permissionMode` (including `plan`), `maxTurns`, `skills` (preload), `mcpServers`, `hooks`, `memory`, `background`, `omitClaudeMd`, `effort`, `isolation` (`worktree`), `initialPrompt`, and others.
- Nesting is allowed up to 3 levels below the main session. Two levels tested with plugin agents on 2026-12-14 (§11). `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` turns it off.
- `isolation: worktree` creates worktrees under `.claude/worktrees/`, branched from the **default branch** unless `worktree.baseRef` is `head`. A worktree with no changes and no new commits is removed at once. Otherwise it stays until a sweep governed by `cleanupPeriodDays`. [worktrees](https://code.claude.com/docs/en/worktrees.md)
  - Consequence: auto-isolation does not branch from an arbitrary SHA (the program head, or a reviewed commit). Program mode still needs explicit `git worktree add`. See [opportunities.md](opportunities.md) §3.
- **Plugin agents ignore `hooks`, `mcpServers`, and `permissionMode` frontmatter** (rechecked 2026-12-14). Hook input carries `agent_id` and `agent_type`, so a plugin-level hook can target named agents. [hooks](https://code.claude.com/docs/en/hooks.md)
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
- Grep respects `.gitignore`. Glob does not by default (`CLAUDE_CODE_GLOB_NO_IGNORE`). `.git/info/exclude`, `.ignore`, and `!` re-includes are not documented (rechecked 2026-12-14). The 2.1.346 native build has neither tool: see §11. [tools-reference](https://code.claude.com/docs/en/tools-reference.md)
- `permissions.deny` with `Read(...)` patterns hides paths. That is the opposite of what `.cursorignore` does here: it re-includes `graft/` and a gitignored `context/`.
- `.worktreeinclude` copies gitignored files into new worktrees. That is relevant when `clone: work` gitignores `context/` and a story worktree needs it.
- An `.ignore` with `!/<dir>/` re-includes an excluded directory for `rg` (tested 2026-12-14, §11). `init.py` already gitignores `.ignore`.

## 8. Hooks

- 35 events, including `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `PostToolUse`, `SubagentStart`, `SubagentStop`, `Stop`, `PreCompact`, `PostCompact`, `WorktreeCreate`, `WorktreeRemove`, `InstructionsLoaded`, and `SessionEnd`. [hooks](https://code.claude.com/docs/en/hooks.md)
- Hooks can live in `.claude/settings.json`, in a plugin's `hooks/hooks.json`, and in **skill or subagent frontmatter** (skill hooks run only after the skill is invoked). Tested 2026-12-14 (§11): skill hooks cover the main session only, stay on after the skill's turn, and are gone after `--resume`.

## 9. Unattended runs

- `claude -p` runs without a session (`--output-format json`, `--allowedTools`, `--permission-mode`). `--continue` / `--resume <id>` continue one. [headless](https://code.claude.com/docs/en/headless.md)
- `/loop` repeats inside a session. Cloud scheduled tasks (routines) run on cron, API, or GitHub triggers. `claude --bg` starts a background session.

## 10. Plugins

- One plugin bundles `.claude-plugin/plugin.json`, `skills/`, `agents/`, `hooks/hooks.json`, and `.mcp.json`. [plugins](https://code.claude.com/docs/en/plugins/create.md)
- Private marketplace from any git host: `/plugin marketplace add <git-url>#<ref>` (a ref pins a release), then `/plugin install <name>@<marketplace>`. Uses the existing git credentials (SSH key or HTTPS helper). [install](https://code.claude.com/docs/en/plugins/install.md)

## 11. Spikes run 2026-12-14 (CP-P1, CP-P2)

Claude Code 2.1.346, native build on macOS. Headless `claude -p` sessions on sonnet, in throwaway repos outside any session scratchpad and outside any git repo. The raw logs were in a session scratchpad and were not kept.

**Search in a work clone (CP-P1).** A repo with `context/` listed only in `.git/info/exclude`:

- This build has no Grep or Glob tool: neither is in the session's tool list, so Claude searches through Bash. The shell maps `grep` to an embedded ugrep run with `--ignore-files` (it reads `.gitignore` files only), `find` to an embedded bfs (no ignore rules), and `rg` to the bundled ripgrep.
- `grep -r` and `find` see the excluded `context/`. A plain `rg` does not, because ripgrep honours `.git/info/exclude`. `rg` finds it when given the path (`rg X context/`), with `--no-ignore`, or when an `.ignore` holds `!/context/`.
- Asked to find a marker that exists only under `context/`, sonnet found it both times: with `grep -rIl` in the plain repo, and with `rg --no-ignore` in the repo with the `.ignore`.
- `git worktree add` gives a worktree with no `context/`, because excluded files are not checked out. Git ignores `.worktreeinclude`; per the docs it applies only to worktrees Claude Code creates, which the port does not use.
- **Consequence:** init needs nothing extra for `context/` to be reachable. An `.ignore` holding `!/context/`, itself excluded, covers a plain `rg`, and the docs' ripgrep-based Grep tool in builds that have it. In a work clone, story agents read the ticket notes from the user checkout by absolute path.

**Hooks and nesting (CP-P2).** A plugin `spk` loaded with `--plugin-dir`: agents `alpha` (tools Bash and Agent, `model: haiku`) and `beta`, a plugin PreToolUse hook on `*` that logs its input, and a skill `gate` with a PreToolUse hook in its frontmatter. One process ran two turns: `/spk:gate`, then a Bash call and an `alpha` launch that launched `beta`. A second process resumed the session for a Bash call, `/compact`, and another Bash call.

- `agent_type` is `<plugin>:<agent>`: `spk:alpha`, `spk:beta`. The main session's calls carry no `agent_type` and no `agent_id` key.
- Subagent calls carry the parent's `session_id` and `cwd`. A marker keyed on `session_id` alone would also apply to every subagent.
- In hook input the launch tool is `Agent`, with `tool_input.subagent_type` = `spk:alpha`. The stream-json init tool list still names it `Task`.
- Two nesting levels work with plugin agents. The main session launched `spk:alpha`, which launched `spk:beta`, and both agents' calls reached the plugin hook with their own `agent_type`.
- A plugin agent's `model:` alias is honoured: `alpha` and `beta` ran on `claude-haiku-5-5`.
- Skill-frontmatter hooks fired for the main session only, never for subagent calls. They stayed on after the skill's turn (they fired in the next, unrelated turn), and they were gone after `--resume`. So they cannot replace the marker: a plan gate would outlive `program plan`, and a resumed run would lose its gate.
- Hook input keys seen: `session_id`, `transcript_path`, `cwd`, `permission_mode`, `hook_event_name`, `tool_name`, `tool_input`, `tool_use_id`, `model`, `effort`, `prompt_id`, `context_window`, `scratchpad_dir`, plus `agent_id` and `agent_type` for subagent calls.
