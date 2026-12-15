---
key: CP-12
type: story
parent: claude-port
status: in_review
blocked_by: [CP-06, CP-08, CP-10, CP-11]
blocks: [CP-13]
---

# CP-12: `/10x:program plan` can't branch or launch agents, and a lead session can't edit code

**Title:** `/10x:program plan` can't branch or launch agents, and a lead session can't edit code
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#guardrail-hooks-q12)
**Seam(s):** 2 (Hook contract)

**What it delivers:** While `/10x:program plan` runs, the hook refuses the Agent tool and branch- or worktree-creating git commands. While the session leads a run (`/10x:program run`, or `/10x:implement` as story-lead), the hook refuses its Edit and Write outside `.runs/` and the context root. A marker left by a crashed session never blocks a later one.
**Scope (in):**
- The skills write a marker under `.runs/` for the current `session_id` on entry and clear it on exit. Skill-frontmatter hooks are not used: they stay on after the skill ends and are lost on `--resume` ([claude-facts.md](../../claude-facts.md) §11)
- The rules apply only to calls with no `agent_type`, because subagent calls carry the parent's `session_id`. Subagents are CP-08's
- The plan gate matches the subagent launch tool by its hook name, `Agent`
- Tests in CP-08's harness

**Scope (out):** file writes through Bash (a stated limit)
**Touches:** hook script, implement and program skills, hook tests

**Acceptance criteria:**
- [ ] Plan marker: the Agent tool, branch-creating `git branch`, `git checkout -b`, `git switch -c` and `git worktree add` are refused. `git status`, `git log` and `git branch --list` are allowed
- [ ] Lead marker: Edit and Write outside `.runs/` and the context root are refused, and allowed inside. Subagent calls in the same session are unaffected
- [ ] A marker from another `session_id` has no effect. With no marker, everything above is allowed
- [ ] Each skill clears its marker on a normal exit and on a needs-human stop
- [ ] A resumed session (same `session_id`) is still gated while its marker is present

**Blocked by:** CP-06, CP-08, CP-10, CP-11
**Blocks:** CP-13
**Parallel-eligible:** no
