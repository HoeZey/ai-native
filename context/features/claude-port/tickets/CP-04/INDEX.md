---
key: CP-04
type: story
parent: claude-port
status: in_review
blocked_by: [CP-01, CP-03]
blocks: [CP-13]
---

# CP-04: Dogfood: this repo runs on the plugin and `CLAUDE.10x.md`

**Title:** Dogfood: this repo runs on the plugin and `CLAUDE.10x.md`
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#testing--seams)
**Seam(s):** 4 (Dogfood)

**What it delivers:** This repo is upgraded by its own upgrade. A Claude session here is routed by `CLAUDE.10x.md` and lists the `/10x:` commands. No Cursor file is left.
**Scope (in):**
- Run upgrade on this repo (personal clone, Cursor layout), review the result, and commit it
- `context/README.md` and `context/TOOLS.md` come from upgrade, not hand edits
- release-please excludes no `.cursor` path

**Scope (out):** the `/10x:implement` and `/10x:program run` dogfood runs (CP-13)
**Touches:** this repo's generated files, release config

**Acceptance criteria:**
- [ ] No `.cursor/` and no `.cursorignore` in the repo
- [ ] The release-please config excludes no `.cursor` path
- [ ] `CLAUDE.md` imports `CLAUDE.10x.md`. The config has no `packs` and no `graft`
- [ ] A headless session here, outside any scratchpad and with `10x` installed from this checkout, shows the `CLAUDE.10x.md` text and lists the `/10x:` commands

**Blocked by:** CP-01, CP-03
**Blocks:** CP-13
**Parallel-eligible:** no
