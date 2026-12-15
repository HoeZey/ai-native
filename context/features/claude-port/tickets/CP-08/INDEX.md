---
key: CP-08
type: story
parent: claude-port
status: in_review
blocked_by: [CP-01]
blocks: [CP-12]
---

# CP-08: Plugin agents can't push, remove worktrees, or switch the user's checkout, and the story-lead can't edit code

**Title:** Plugin agents can't push, remove worktrees, or switch the user's checkout, and the story-lead can't edit code
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#guardrail-hooks-q12)
**Seam(s):** 2 (Hook contract)

**What it delivers:** Whatever an agent's prompt says, the plugin's PreToolUse hook refuses `git push`, `git worktree remove`, and checkout or switch in the user's checkout for every plugin agent. It also refuses the story-lead subagent's Edit and Write outside `.runs/` and the context root.
**Scope (in):**
- A PreToolUse hook in the plugin's hook config, keyed on `agent_type`: `10x:<agent>` for plugin agents (for example `10x:builder`), absent for the main session ([claude-facts.md](../../claude-facts.md) §11)
- The hook contract harness: feed the JSON Claude Code sends (tool input, `agent_type`, `session_id`) and assert allow or deny. It runs in CI
- The package check covers hook definitions: referenced scripts exist, and agent names in hook rules match agent definitions

**Scope (out):** the session-marker gates (CP-12); file writes through Bash (a stated limit)
**Touches:** hook config and script, hook tests, package check, CI

**Acceptance criteria:**
- [ ] Each refused command is refused for a plugin agent and allowed for the main session
- [ ] Checkout and switch are refused in the user's checkout and allowed inside a story or program worktree
- [ ] story-lead: Edit and Write under `.runs/` and the context root are allowed, and refused elsewhere. builder and remediator are unaffected
- [ ] `git status` and `git log` are allowed for every agent
- [ ] The hook tests run in CI

**Blocked by:** CP-01
**Blocks:** CP-12
**Parallel-eligible:** no
