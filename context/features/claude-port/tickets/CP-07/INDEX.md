---
key: CP-07
type: story
parent: claude-port
status: in_review
blocked_by: [CP-01]
blocks: [CP-06]
---

# CP-07: `/10x:review <PR|branch>` gives a three-axis report from the reviewer agents

**Title:** `/10x:review <PR|branch>` gives a three-axis report from the reviewer agents
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#review-contract-q9)
**Seam(s):** 3 (Plugin package: agent checks); a run on a real PR

**What it delivers:** The user runs `/10x:review` on a PR or branch and gets a Correctness / Spec / Conventions report from three read-only reviewer agents. It posts to GitHub only when asked.
**Scope (in):**
- correctness-reviewer (model `opus`), spec-reviewer and conventions-reviewer (model `sonnet`) agents, read-only, carrying the review contract:
  - Correctness fields: what, where, trigger, detected_by, covered_in_this_pr, and the evidence with how it was verified. Gates on every in-scope bug
  - Spec: one row per AC (met / partial / missing / needs user-path verification), plus scope creep
  - Conventions: written rules first (`CLAUDE.md`, `.claude/rules/`, `.agents/standards/`), then maintainability. Gates only on a cited rule
  - All: severities blocking / follow-up / nit / pre-existing, a declined-to-judge list, a do-not-flag list
- The role text in today's code-review skill moves into the agents, and `code-review` is retired
- `review` skill: finds the spec (the ticket's INDEX and plan, else the PR body or linked issue), runs the three in parallel, and only reports. Posts with `gh` when asked
- The skill-name check covers agent definitions: names match files, reviewers grant no Edit or Write, no agent preloads `program` or `review`, only the story-lead may preload `implement`, and every plugin agent declares the `model:` Q14 lists for it

**Scope (out):** round-2 scoped re-review (CP-06); the final program review (CP-11)
**Touches:** reviewer agents, review skill, package check

**Acceptance criteria:**
- [ ] `/10x:review` on a PR in this repo prints all three axes in the contract's shape and posts nothing
- [ ] Asked to post, it posts one comment through `gh`
- [ ] With no ticket dir, the spec comes from the PR body or the linked issue
- [ ] The package check fails on a reviewer that grants Edit or Write, and on an agent with no `model:` or one other than Q14's (both tested). It passes on the real tree
- [ ] `code-review` is no longer listed. `claude plugin validate` passes

**Blocked by:** CP-01
**Blocks:** CP-06
**Parallel-eligible:** no
