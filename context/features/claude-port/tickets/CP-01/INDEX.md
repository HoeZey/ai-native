---
key: CP-01
type: story
parent: claude-port
status: in_review
blocked_by: []
blocks: [CP-04, CP-07, CP-08, CP-10]
---

# CP-01: Install `10x` from this repo's marketplace

**Title:** Install `10x` from this repo's marketplace
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#plugin-10x-q2-q8)
**Seam(s):** 3 (Plugin package); 2 for the SessionStart hook

**What it delivers:** The user adds this repo as a marketplace and installs `10x`. Every catalog skill appears as `/10x:<skill>`. A session in a repo with `context/INDEX.md` starts with that file's front matter printed.
**Scope (in):**
- Plugin manifest and marketplace manifest at the repo root, plugin source `./`
- release-please bumps the plugin version with the pack version
- README: install, pin with `#vX.Y.Z`, update. The `npx skills add` route and the Cursor shadowing note are removed
- SessionStart hook in the plugin's hook config: prints the `context/INDEX.md` front matter, silent when the file is missing

**Scope (out):** agents and guardrail hooks (CP-07, CP-08); retiring skills (CP-05, CP-06, CP-07, CP-11); pack presets (CP-02)
**Touches:** plugin and marketplace manifests, release config, hook config and script, README, tests, CI

**Acceptance criteria:**
- [ ] `claude plugin validate` passes. CI runs it, or the ticket records why the CLI can't run there
- [ ] Added as a marketplace from this checkout, `10x` installs and lists `/10x:<skill>` for every user-invocable skill folder (hidden helpers with `user-invocable: false`, such as `program-plan`, are not listed)
- [ ] The release-please config bumps the plugin manifest version together with the pack version
- [ ] SessionStart hook test: with `context/INDEX.md` the output holds its front matter; without it the output is empty and the exit code is 0
- [ ] The README names only the marketplace install

**Blocked by:** none
**Blocks:** CP-04, CP-07, CP-08, CP-10
**Parallel-eligible:** yes
