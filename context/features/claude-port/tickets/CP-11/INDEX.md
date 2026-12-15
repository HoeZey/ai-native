---
key: CP-11
type: story
parent: claude-port
status: in_review
blocked_by: [CP-06, CP-10]
blocks: [CP-12]
---

# CP-11: `/10x:program run <manifest>` runs a story-lead per story and a fresh integrator per wave

**Title:** `/10x:program run <manifest>` runs a story-lead per story and a fresh integrator per wave
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#agents-and-ownership-q5-q9-q13-q14)
**Seam(s):** 3 (Plugin package); a toy program run (the dogfood run is CP-13)

**What it delivers:** The user's session, as program-lead, runs a manifest. It launches a story-lead per story in parallel within a wave, a fresh integrator per wave, the program-branch remediator, and the final three-axis review. It never runs a story loop or edits code.
**Scope (in):**
- `program run`, from multi-agent-implement's program mode. The scoreboard template moves with it, and `multi-agent-implement` is retired
- story-lead agent: preloads `implement`, model `opus`, writes only its own `.runs/<id>/` log, and returns the head SHA, rounds, rejected findings with reasons, follow-ups, ACs that need user-path verification, and needs-human items. Resumed with `SendMessage` after a needs-human answer, relaunched fresh from the scoreboard after a crash
- integrator agent, model `sonnet`: squash-merges a wave's accepted stories, reconciles inside the frozen contracts, runs every integration check, and reports which failures also fail on the wave parent. Fixes nothing
- Remediator's program-branch mode: one commit per fix, failures already on the base tagged `pre-existing`, the integrator's report as a slot
- The skill says the program-lead is your own session, so you pick its model, and recommends opus
- program-lead duties: sole scoreboard writer; creates story branches and worktrees from one unchanging program head and closes them; runs smoke; writes the summary; parks needs-human stories
- The final program review covers the full range. The program-lead rules on declined-to-judge items
- Claude Code's automatic worktree isolation is not used. Launch slots carry the absolute context root in your checkout, because a work clone's worktrees have no `context/`

**Scope (out):** the lead-gate hook (CP-12); unattended `claude -p` runs (deferred); a per-story model override in the manifest (deferred, Q14)
**Touches:** program skill, story-lead and integrator agents, remediator agent, scoreboard template, package check

**Acceptance criteria:**
- [ ] A toy manifest with two waves, in a scratch repo with the plugin loaded from this checkout, finishes. Its log shows every builder, story-round reviewer and story remediator launched by a story-lead, one integrator per wave, and the final review launched by the program-lead
- [ ] Only the program-lead writes the scoreboard
- [ ] The package check passes: only the story-lead preloads `implement`, and story-lead and integrator declare the `model:` listed in Q14
- [ ] `multi-agent-implement` is no longer listed

**Blocked by:** CP-06, CP-10
**Blocks:** CP-12
**Parallel-eligible:** no
