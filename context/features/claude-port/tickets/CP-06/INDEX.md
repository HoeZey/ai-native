---
key: CP-06
type: story
parent: claude-port
status: in_review
blocked_by: [CP-07]
blocks: [CP-11, CP-12]
---

# CP-06: `/10x:implement KEY [KEY…]` runs the build, review and remediate loop until green

**Title:** `/10x:implement KEY [KEY…]` runs the build, review and remediate loop until green
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#agents-and-ownership-q5-q9-q13-q14)
**Seam(s):** 3 (Plugin package); a smoke run (the dogfood run is CP-13)

**What it delivers:** Given one to three tickets, the user's session acts as story-lead. The builder builds, three reviewers review, the session triages, the remediator fixes, and scoped re-review repeats until green or a human-only exit. ACs that need user-path verification are listed in the summary for you to check.
**Scope (in):**
- `implement` rewritten as the story loop, from multi-agent-implement's ticket mode plus the parts of the old solo implement worth keeping. The old solo implement is retired
- builder agent: full edit, preloads `tdd`, model `sonnet`, commits on the story branch, returns the head SHA and check results
- remediator agent, story-branch mode, model `opus`: a regression test per fix, sibling triggers tested, `needs-human` for contract changes or undeclared writes
- Launch prompts carry slots only. Role text lives in the agents. The slots include the absolute context root in your checkout, because a work clone's worktrees have no `context/`
- From round 2: reviewers get the session's rejections with reasons, mark each earlier finding ADDRESSED or NOT ADDRESSED, and review only the fix diff. Conventions reviews each new commit's delta
- Green: the focused checks pass, rerun by the session, and no gating finding is left. Exits on the five human-only classes, including no progress (the same finding after two remediations) and budget (six rounds by default)
- Needs-human stops the ticket. Two or three keys run in sequence or as one small wave
- "Needs user-path verification" never gates. The AC is listed in the summary as a follow-up
- `.runs/<id>/events.log` records each launch and round
- Minor: like `program run`, the skill says your session acts as story-lead and recommends opus for it (agreed with the user 2026-12-14; not in the PRD)

**Scope (out):** the lead-marker hook (CP-12); program mode (CP-10, CP-11); a separate final review (PRD non-goal); a per-story model override (deferred, Q14)
**Touches:** implement skill, builder and remediator agents, reviewer agents (round-2 text), package check

**Acceptance criteria:**
- [ ] On a toy ticket in a scratch repo, with the plugin loaded from this checkout, `/10x:implement` finishes. events.log shows one builder launch, three reviewer launches per round, and a remediator launch after each round with fixable items
- [ ] The round-2 reviewer prompts carry the session's rejections, and the reports mark earlier findings ADDRESSED or NOT ADDRESSED
- [ ] An AC marked "needs user-path verification" does not block green and appears in the summary as a follow-up
- [ ] The package check passes: builder and remediator preload `tdd`, nothing preloads `program` or `review`, and builder and remediator declare the `model:` listed in Q14
- [ ] `/10x:implement` is the only implement skill listed

**Blocked by:** CP-07
**Blocks:** CP-11, CP-12
**Parallel-eligible:** no
