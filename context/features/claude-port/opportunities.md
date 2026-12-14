# Opportunities: what to change because this is Claude Code now

[inventory.md](inventory.md) is the mechanical port: make it load. This file covers what is worth redesigning because Claude Code can enforce what the Cursor version could only ask for in prose. Facts and sources are in [claude-facts.md](claude-facts.md).

Each item is a proposal, not a decision. Open questions are in [INDEX.md](INDEX.md). Anything accepted becomes a preliminary record under `decisions/`.

The pattern across the catalog: **a lot of the hard-won prose is a guardrail the agent has to remember.** In Cursor that was the only option. In Claude Code many of those guardrails can be a tool restriction, a subagent definition, or a hook. Those don't drift and don't spend context.

## 1. Entry point: CLAUDE.md (or AGENTS.md) instead of three alwaysApply rules

Today: `<slug>-ai-native-engineering.mdc` + `<slug>-project.mdc` + `graft.mdc`, all `alwaysApply`.

Proposal: the generator writes

- `AGENTS.md`: the protocol (today's `always-apply.mdc.tmpl` body) plus a graft section. Both Cursor and Claude Code read `AGENTS.md`, so one file serves both tools for free if Cursor support stays.
- `CLAUDE.md`: a thin `@AGENTS.md` import plus the project-owned conventions region (today's `project.mdc`). Or keep the project notes as `.claude/rules/<slug>-project.md`.
- If the project notes become a `CLAUDE.md` region, it needs begin/end markers like the adapter's, so upgrade can refresh the pack part without touching the project part. `profile.merge_adapter` already implements that pattern.

Optional: a `SessionStart` hook that prints `context/INDEX.md` front matter (`current_feature`, `phase`, `skill`, `ticket`), so every session starts already routed. That turns "read INDEX first" from an instruction into injected context. It is cheap: about 10 lines.

## 2. Role subagents: make the "hard nos" mechanical

Today, `prompts.md` holds 6 prose contracts, and every launch prepends a "shared guardrails" block: do not push, do not delete worktrees, do not switch the user checkout, reviewers do not patch.

Proposal: ship named subagents (in the plugin's `agents/` or a consumer's `.claude/agents/`):

| Agent | Tools | Preloaded skills | Why |
|---|---|---|---|
| `story-implementer` | full edit + Bash | `implement`, `tdd` | the nested-implementer rules live in its system prompt, not pasted every launch |
| `standards-reviewer` | **read-only** (Read, Grep, Glob, Bash for git/graft) | `code-review` | "report only, do not patch" is enforced: no Edit or Write tool |
| `spec-reviewer` | read-only | `code-review` | same; keeps the axes separate by construction |
| `remediator` | full edit + Bash | `implement`, `tdd` | |
| `integrator` | full edit + Bash | `implement` | resumed with `SendMessage` for later waves and as program fixer, as `program.md` already intends |

`prompts.md` then shrinks to the per-launch **slots** (SHAs, branch, frozen contract, checks). The role text moves into the agent definitions. Reviewers can also take `model:`. A different or cheaper model for one axis is a cheap way to get a reading not anchored on the implementer's.

Agent-level `hooks:` can enforce the rest: a `PreToolUse` hook on Bash that refuses `git push`, `git worktree remove`, `git checkout` in the user checkout, and `rm -rf`, for nested roles only.

## 3. Worktrees: keep explicit for program mode, simplify the rest

About 40 lines across `implement`, `code-review`, `multi-agent-implement`, and `10x-engineer` explain worktree creation and cleanup ("Worktree close", porcelain checks, who may remove what).

- `isolation: worktree` creates under `.claude/worktrees/`, branches from the default branch (or HEAD with `worktree.baseRef: head`), and removes clean worktrees automatically.
- It **cannot** branch from an arbitrary SHA. Program mode needs story branches off the immutable program head, and `code-review` needs a detached checkout of the reviewed commit. Keep explicit `git worktree add` there.
- Where it fits: solo `/implement` (its own worktree, auto-cleaned), and reviewers can run in the coordinator's worktree as they do today.
- A `WorktreeCreate` hook can run repo setup (deps, `.worktreeinclude` for a gitignored `context/` on `clone: work`). That replaces "read repository worktree setup" in `program.md` preflight.

Net: trim the cleanup prose where Claude Code does it. Keep the porcelain-check rule for the explicit worktrees.

## 4. Waves in the background

`program.md` runs a wave as "up to max parallel implementers and reviewers". With `run_in_background` and completion notifications, the coordinator launches the wave's Story loops and gets woken as each finishes. It no longer waits on the slowest Story before triaging the fastest. The skill's text barely changes. Mostly, the "Subagent completion alone never ends the coordinator chat" rule becomes natural.

## 5. "Fresh chat" for review: subagent instead of a human hop?

`10x-engineer` forbids nesting except inside `multi-agent-implement`, and solo `/implement` ends with "paste `/code-review` into a fresh chat" so the author does not grade its own exam.

A Claude Code subagent starts with a clean context. That is the "fresh session" property, without the human copy-paste. Options:

- **A**: keep the human hop (phase boundaries stay human-gated, which is the 10x philosophy).
- **B**: `/implement` ends by spawning the two read-only reviewers (§2) and reports their findings. It still does not fix them, so the "report only" split holds.
- **C**: give `code-review` `context: fork` so invoking it always runs in a forked context.

Recommendation: **B** for solo implement → review. Keep **A** for planning phase boundaries (grill → PRD → issues), where the human gate is the point, not fresh eyes.

## 6. Plan mode for PROGRAM-PLAN

- Path fix only: `~/.cursor/plans/` → `~/.claude/plans/`. The rule stays: the manifest in `.runs/` is the only contract, not the plan file.
- Claude Code plan mode is read-only, so it cannot write `.runs/<id>/manifest.md`. Check how this worked in Cursor. In Claude Code the likely shape is: plan mode drafts, exit plan mode, write the manifest, stop. Alternatively, drop the plan-mode requirement and keep "does not branch, worktree, or launch" as the gate.

## 7. Unattended program runs

The `multi-agent-implement` description already mentions "overnight, unattended". Claude Code can do that for real:

- `claude -p "/multi-agent-implement run .runs/<id>/manifest.md" --permission-mode … --allowedTools …`, or `claude --bg`.
- Needs a project permission allowlist (git, the test commands, graft) so the run does not stall on prompts. Then WAITING_PERMISSION really means a Permission-class item. `init` could seed `.claude/settings.json` with a conservative allowlist.
- `PreCompact` / `PostCompact` hooks can append to `events.log` and remind the coordinator to reread `scoreboard.md` (program.md "State and recovery" already demands it).

## 8. Workflow tool for program mode (later, maybe)

The program run is already a deterministic graph: claim wave → parallel Story loops (implement → parallel two-axis review → triage → remediate) → integrate → smoke → final review. That is what the Workflow tool's `pipeline` / `parallel` exist for, with resume after failure.

Against it:

- `multi-agent-implement` says "No run-state or integration helper in v1. Add automation only after logs prove a recurring failure."
- Workflows need explicit per-run opt-in and spend a lot of tokens.
- Triage is judgment, and judgment fits a coordinator agent better than a script.

Recommendation: not in the port. Revisit with `events.log` evidence from real Claude runs.

## 9. Distribution: a plugin instead of `npx skills` into `~/.agents`

A plugin can carry skills **and** the role agents (§2), hooks (§1, §2, §7), and the graft `.mcp.json`. `npx skills` can only carry skills.

- Installed with `/plugin marketplace add <git-url>#vX.Y.Z` then `/plugin install`. The `#vX.Y.Z` pin replaces the README's `#vX.Y.Z` on the npx URL. release-please tags already exist.
- Packs map to plugins: `ai-native-engineering` and `ai-native-planning`, or one plugin with both. `select-pack.py` and `profile.ENGINEERING` / `PLANNING` either generate plugin manifests or go away.
- Cost: skills become namespaced (`/ai-native:implement`). Every `/skill` reference in skill text, phase-exit pastes, and the generated adapter needs a decision on naming.
- Per-repo pieces (the `10x-<slug>` adapter, CLAUDE.md, `.mcp.json`) stay generated by `ai-native-init` into the consumer repo. A plugin is global; the adapter is per repo.

## 10. Leave alone

- The `context/` contract, decision policy, statuses, ticket dirs: tool-neutral, and the most valuable part of the catalog.
- Claude Code auto-memory (`~/.claude/projects/.../memory/`) is personal and not committed. It does not replace `context/`. Say so in the protocol, so agents don't put ticket state there.
- The two-axis review split, Beck tdd, fix-forward triage: process, not tool.
