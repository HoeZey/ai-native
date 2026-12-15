---
key: CP-03
type: story
parent: claude-port
status: in_review
blocked_by: [CP-02]
blocks: [CP-04, CP-09]
---

# CP-03: Upgrade moves a Cursor-layout consumer to `CLAUDE.10x.md`

**Title:** Upgrade moves a Cursor-layout consumer to `CLAUDE.10x.md`
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#upgrade-q7-q8)
**Seam(s):** 1 (Generator CLI)

**What it delivers:** In a Jarvis- or braid-shaped repo, upgrade moves the project notes under the import, deletes the Cursor files the pack wrote, lists everything else, migrates the config, and commits nothing.
**Scope (in):**
- Notes: the adapter's project region and the body of `<slug>-project.mdc` move into the user-owned file, under the import
- Delete `<slug>-ai-native-engineering.mdc`, `<slug>-project.mdc`, `graft.mdc`, `.cursorignore`, `.cursor/skills/10x-<slug>/`, and the graft entry in `.cursor/mcp.json` (the whole file if nothing else is left)
- List every other file left under `.cursor/`
- Config: remove `packs`, bump `pack`, drop `graft` from `tools`
- Overwrite `CLAUDE.10x.md` whole, and re-add the import line if it is gone
- Work clone: move init's old `.gitignore` entries to `.git/info/exclude`
- Upgrade's skill text says what it now does

**Scope (out):** the hand-ported layout (CP-09); running it in real consumers (PRD out of scope)
**Touches:** upgrade and init scripts, upgrade skill text, fixtures, roundtrip tests

**Acceptance criteria:**

Superseded 2026-12-15: the three consumers were migrated once (jarvis and quota by the script plus hand work, the nested `chat` setup in braid-applets-monorepo by hand). The migration code, legacy templates and tests were removed at the user's request. Upgrade is now a plain refresh: protocol files, import line, `pack` bump, config and unknown-tool checks. The last AC still holds.

- [ ] ~~Cursor fixture, personal and work: the notes are under the import and the Q7 pack files are gone~~
- [ ] ~~Other `.cursor/` files are untouched and listed in the output~~
- [ ] ~~A `.cursor/mcp.json` with another server keeps it and loses only graft. With only graft, the file is gone~~
- [ ] ~~The config has no `packs` and no `graft`, and `pack` is bumped~~
- [ ] ~~`HEAD` and the index are unchanged~~
- [ ] ~~Work fixture: init's old entries leave `.gitignore` and appear in `.git/info/exclude`~~
- [ ] With the import line deleted, upgrade puts it back. A second run changes nothing

**Blocked by:** CP-02
**Blocks:** CP-04, CP-09
**Parallel-eligible:** no
