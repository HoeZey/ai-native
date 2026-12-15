---
key: CP-02
type: story
parent: claude-port
status: in_review
blocked_by: []
blocks: [CP-03]
---

# CP-02: Init writes `CLAUDE.10x.md` and one import line, and no Cursor files

**Title:** Init writes `CLAUDE.10x.md` and one import line, and no Cursor files
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#instructions-file-q10-q11)
**Seam(s):** 1 (Generator CLI)

**What it delivers:** Init in a fresh repo writes a pack-owned `CLAUDE.10x.md` and adds `@CLAUDE.10x.md` to the file the user owns: `CLAUDE.md` in a personal clone, `CLAUDE.local.md` in a work clone. It writes nothing under `.cursor/`, no `.mcp.json`, and no graft text.
**Scope (in):**
- Rewrite the consumer roundtrip test first, then add it to CI
- `CLAUDE.10x.md`: the protocol, a compact phase map, and the path remaps (the adapter's content moves here)
- Import line: create the file if missing, add the line only if absent, never edit the rest
- Work clone: ignores (`CLAUDE.10x.md`, `CLAUDE.local.md`, `context/`, init's other entries) go to `.git/info/exclude`. `.gitignore` is untouched
- Work clone: an `.ignore` holding `!/context/`, itself listed in `.git/info/exclude`, so a plain `rg` still searches `context/` ([claude-facts.md](../../claude-facts.md) §11)
- Work clone with a team `AGENTS.md` and no `CLAUDE.md`: also add `@AGENTS.md`
- TOOLS.md: the GitHub row reads `gh` or the GitHub connector. No graft row, and no Cursor path in any row
- `packs` retired in init: it stops reading and writing the key. The pack selector and the ENGINEERING / PLANNING presets are deleted
- Init's skill text stops reading the Cursor project rule. Ticket templates lose Cursor ACs

**Scope (out):** migrating existing consumers (CP-03, CP-09); this repo's own files (CP-04)
**Touches:** init script, profile, templates, init skill text, roundtrip tests, CI

**Acceptance criteria:**
- [ ] The roundtrip tests run in CI
- [ ] Personal init: `CLAUDE.10x.md` exists, `CLAUDE.md` holds `@CLAUDE.10x.md`, and init's entries are in `.gitignore`
- [ ] Work init: `CLAUDE.local.md` holds the line, the entries are in `.git/info/exclude`, and `.gitignore` is byte-identical
- [ ] Work init: `.ignore` holds `!/context/` and is listed in `.git/info/exclude`; in the test repo, `rg` with no flags finds a file under `context/`
- [ ] `AGENTS.md` case: `CLAUDE.local.md` also holds `@AGENTS.md`
- [ ] Re-running init does not duplicate the line and leaves user content unchanged
- [ ] No `.cursor/`, `.cursorignore`, `.mcp.json`, or graft text anywhere in the output
- [ ] The config init writes has no `packs` key
- [ ] The inventory regex finds nothing in init's scripts, templates, or skill text

**Blocked by:** none
**Blocks:** CP-03
**Parallel-eligible:** yes
