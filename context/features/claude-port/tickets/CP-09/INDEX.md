---
key: CP-09
type: story
parent: claude-port
status: in_review
blocked_by: [CP-03]
blocks: [CP-13]
---

# CP-09: Upgrade moves a hand-ported Claude layout to `CLAUDE.10x.md`

**Title:** Upgrade moves a hand-ported Claude layout to `CLAUDE.10x.md`
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#upgrade-q7-q8)
**Seam(s):** 1 (Generator CLI)

**What it delivers:** In a Quota-shaped repo, upgrade moves the `10x-<slug>` project region under the import, deletes the pack rule, the `10x-<slug>` skill and the copied catalog skills, and leaves and lists the repo's own skills.
**Scope (in):**
- Detect the hand-ported layout
- Notes: the `10x-<slug>` project region moves under the import
- Delete `.claude/rules/<slug>-ai-native-engineering.md`, `.claude/skills/10x-<slug>/`, and the copied catalog skill folders, matched by catalog skill name
- List everything else under `.claude/`

**Scope (out):** the Cursor layout (CP-03)
**Touches:** upgrade script, fixtures, roundtrip tests

**Acceptance criteria:**

Superseded 2026-12-15: the three consumers were migrated once (jarvis and quota by the script plus hand work, the nested `chat` setup in braid-applets-monorepo by hand). The migration code, legacy templates and tests were removed at the user's request. Upgrade is now a plain refresh: protocol files, import line, `pack` bump, config and unknown-tool checks.

- [ ] ~~Quota-shaped fixture: the pack rule, `10x-<slug>`, and the copied catalog skills are gone, and the notes are under the import~~
- [ ] ~~The repo's own skills are untouched and listed~~
- [ ] ~~The config is migrated, `HEAD` and the index are unchanged, and a second run changes nothing~~

**Blocked by:** CP-03
**Blocks:** CP-13
**Parallel-eligible:** no
