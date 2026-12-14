---
key: claude-port
type: feature
phase: grill
skill: grill-me-with-docs
ticket: none
layout: features
---

# Claude port

Move the catalog from Cursor to Claude Code. First make it load (P0/P1). Then decide which guardrails, now written as prose, become subagents, hooks, and tool limits.

Not the active feature. `context/INDEX.md` still routes to `seed`. Switch `current_feature` when this feature starts.

## Read

1. [inventory.md](inventory.md): every Cursor coupling, with file:line and severity (P0 / P1 / P2 / OK).
2. [claude-facts.md](claude-facts.md): Claude Code behaviour the port relies on, with doc links, checked 2026-12-12.
3. [opportunities.md](opportunities.md): redesign proposals given Claude's subagents, hooks, worktrees, and plugins.

## Open questions (grill these first)

1. **Cursor: drop or dual-target?** Anyone else (ML6 colleagues, other machines) still on Cursor? Dual-target is cheap if the protocol moves to `AGENTS.md` (opportunities §1). Drop is simpler for the generator and the tests.
2. **Distribution:** keep `npx skills` (pointed at Claude Code's skill dir), or ship a Claude Code plugin + private marketplace (opportunities §9)? A plugin namespaces skill names.
3. **Release shape:** generated paths change for every consumer, so this is breaking (`feat!`). How does it sit next to [Q5](../seed/decisions/Q5.md) (scrum-board removal = next minor, burst planner = next major)? One major, or two?
4. **Port first, redesign later?** Recommendation: P0 + P1 + P2 as one release. Role agents and hooks (opportunities §2, §3, §7) as the next.
5. **Solo implement → review:** human "fresh chat" hop, or spawn read-only reviewer subagents (opportunities §5)?
6. **PROGRAM-PLAN and plan mode:** keep the plan-mode requirement, given Claude's plan mode is read-only and the manifest must be written (opportunities §6)?
7. **Consumer migration:** should `ai-native-upgrade` delete the old `.cursor/` files, or leave them and write the Claude files alongside?

## Proposed slices (draft, for `/to-issues` after the grill, not tickets yet)

| id | type | blocked_by | one-line |
|---|---|---|---|
| CP-P1 | research | — | Does Claude Code's Grep/Glob skip gitignored `graft/`, and does a ripgrep `.ignore` `!/graft/` re-include it? Decides the `.cursorignore` replacement |
| CP-P2 | research | — | Does `npx skills add -a claude-code` (or similar) install into `~/.claude/skills`? Decides question 2's cheap path |
| CP-01 | story | Q1, Q2 | Install path: catalog skills visible in a Claude Code session. README install + update instructions |
| CP-02 | story | Q1, CP-P1 | Generator: `init.py` / templates emit CLAUDE.md or AGENTS.md, `.claude/skills/10x-<slug>/`, `.mcp.json`, ignore replacement. TOOLS.md rows. Roundtrip tests updated first |
| CP-03 | story | CP-02, Q7 | Upgrade: migrate existing Cursor consumers (Quota, Jarvis, braid) without losing the project region or project notes |
| CP-04 | story | CP-02 | Dogfood: run upgrade on this repo; drop `.cursor/`; fix `release-please-config.json` exclude path |
| CP-05 | story | — | Skill prose sweep: the P2 rows in inventory.md (Agent mode, Task, `~/.cursor/plans`, `.cursor/rules`, `branch-naming.mdc`) |
| CP-06 | story | CP-05, Q4 | Role subagents for multi-agent-implement; `prompts.md` shrinks to slots |
| CP-07 | story | CP-06 | Guardrail hooks (push / worktree-remove / user-checkout) + SessionStart INDEX routing |
