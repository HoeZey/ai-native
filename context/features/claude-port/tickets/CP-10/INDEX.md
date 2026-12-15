---
key: CP-10
type: story
parent: claude-port
status: in_review
blocked_by: [CP-01]
blocks: [CP-11, CP-12]
---

# CP-10: `/10x:program plan` writes the manifest and stops

**Title:** `/10x:program plan` writes the manifest and stops
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#user-stories)
**Seam(s):** 3 (Plugin package); a run on this feature

**What it delivers:** The user plans a long run. The skill writes the manifest from the feature's tickets and stops, without launching an agent or creating a branch or worktree.
**Scope (in):**
- The `program` skill with its `plan` step, from multi-agent-implement's program planning. The manifest template moves with it
- `disallowed-tools: Agent` on the plan step
- The manifest is the only contract. No plan-mode files are read

**Scope (out):** `program run` (CP-11); the plan-gate hook (CP-12)
**Touches:** program skill, manifest template

**Acceptance criteria:**
- [ ] `/10x:program plan` on this feature writes a manifest that names every ticket's wave and blockers
- [ ] The run ends without an agent launch, a new branch, or a new worktree
- [ ] `/10x:program` is listed. `claude plugin validate` passes

**Blocked by:** CP-01
**Blocks:** CP-11, CP-12
**Parallel-eligible:** no
