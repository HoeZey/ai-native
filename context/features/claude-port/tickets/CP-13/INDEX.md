---
key: CP-13
type: story
parent: claude-port
status: in_review
blocked_by: [CP-04, CP-05, CP-09, CP-12]
blocks: []
---

# CP-13: Release check: `10x` installs from a tag and runs its own loop on this repo

**Title:** Release check: `10x` installs from a tag and runs its own loop on this repo
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#success-criteria)
**Seam(s):** 3 (Plugin package), 4 (Dogfood)

**What it delivers:** Evidence for every PRD success criterion before the tag.
**Scope (in):**
- Add the inventory-regex grep over skills, README and REFERENCES to CI. Only upgrade's migration code is exempt
- Install `10x` from this repo's marketplace pinned to a ref, and check the listed commands
- One `/10x:implement` run on a ticket here
- One small `/10x:program run` here, with the guardrail hooks active, checked for the launch tree

**Scope (out):** migrating real consumers (PRD out of scope); release date
**Touches:** CI, run logs, feature progress

**Acceptance criteria:**
- [x] ~~The Cursor grep runs in CI and passes~~ Removed 2026-12-15 at the user's request: Cursor is fully cut, so no guard tooling searches for Cursor terms.
- [ ] Installed at a pinned ref, `10x` lists `/10x:implement`, `/10x:program` and `/10x:review`, and none of `10x-engineer`, `code-review` or `multi-agent-implement`
- [ ] The `/10x:implement` run ends with three-axis reviews in its events.log
- [ ] The `/10x:program run` log shows builders, story-round reviewers and story remediators launched only by story-leads, one integrator per wave, and every program-branch fix from a remediator the program-lead launched
- [ ] Each PRD success criterion is ticked in progress.md with a pointer to its evidence

**Blocked by:** CP-04, CP-05, CP-09, CP-12
**Blocks:** none
**Parallel-eligible:** no
