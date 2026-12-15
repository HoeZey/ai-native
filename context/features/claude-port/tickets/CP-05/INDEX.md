---
key: CP-05
type: story
parent: claude-port
status: in_review
blocked_by: []
blocks: [CP-13]
---

# CP-05: Every skill names its next `/10x:` command, and none talks Cursor

**Title:** Every skill names its next `/10x:` command, and none talks Cursor
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#user-stories)
**Seam(s):** 3 (Plugin package: skill-name check, inventory regex)

**What it delivers:** At each phase boundary, the skill in use names the next `/10x:` command. Skill text speaks Claude Code (the Agent tool, sessions) instead of Cursor. `10x-engineer` is gone.
**Scope (in):**
- Catalog skills are named only as `/10x:<skill>` in skills, README, and REFERENCES
- Each phase-exit skill (grill-me, grill-me-with-docs, write-a-prd, to-issues, wayfinder, research, prototype, diagnosing-bugs, qa, ship-ticket, sprint-planning, handoff) names its next command, replacing the router's phase-exit table. to-issues names `/10x:implement` or `/10x:program plan`
- The P2 rows in inventory.md for ship-ticket (branch rules now live in `CLAUDE.md` or `.claude/rules/`), research (background `Agent`), and REFERENCES (memory-layer note)
- Retire `10x-engineer`

**Scope (out):** implement, multi-agent-implement, and code-review text (CP-06, CP-07, CP-10, CP-11); init and upgrade skill text (CP-02, CP-03); the README install section (CP-01)
**Touches:** skill text, README, REFERENCES

**Acceptance criteria:**
- [ ] The inventory regex finds nothing in the skills this ticket owns or in REFERENCES
- [ ] No owned file names `10x-engineer` or a catalog skill without the `/10x:` prefix
- [ ] Each listed skill ends its phase by naming the next `/10x:` command
- [ ] The skill-name check passes with `10x-engineer` removed

**Blocked by:** none
**Blocks:** CP-13
**Parallel-eligible:** yes
