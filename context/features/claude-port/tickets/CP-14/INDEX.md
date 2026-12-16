---
key: CP-14
type: story
parent: claude-port
status: in_review
blocked_by: []
blocks: []
---

# CP-14: A review-lead runs the final program review, and its later rounds review only the fixes

**Title:** A review-lead runs the final program review, and its later rounds review only the fixes
**Type:** Story
**Parent:** claude-port
**From PRD:** [claude-port](../../prd.md#agents-and-ownership-q5-q9-q13-q14), amended by [Q13](../../decisions/Q13.md) and [Q9](../../decisions/Q9.md) (2026-12-16)
**Seam(s):** 3 (Plugin package); a toy program run

**What it delivers:** The program-lead no longer runs the final program review in its own context. It launches one `10x:review-lead` subagent. That agent runs the review rounds, triages, launches the program-mode remediator, reruns the integration checks, and returns a compact result, the way a story-lead does for a story. Round 1 reviews the full range. From round 2 on, the reviewers review only the fix diff, as in the story loop. The program-lead also stops narrating progress in chat.

**Why:** in the 2026-12-15 simple-excel run (6 stories, $73), the final review cost $20 (28%) and took 4 full-range rounds in 76 minutes. Its 16 reviewer launch prompts put 203K characters into the program-lead's context; the 6 story-lead prompts put in 22K. The program-lead's context peaked at 364K and compacted once. Its chat narration was 29 messages, about 29K characters.

**Scope (in):**
- New agent `agents/review-lead.md`, model `opus`, tools `Agent, Read, Grep, Glob, Bash, Write`. It launches only the three reviewers and the program-mode remediator. It writes only its own review log under the run folder. It never edits product code or tests, never asks the user, and never touches the scoreboard, the manifest, the marker or the summary
- Final review rounds: round 1 is `delivery base...program head` with `Scope: full range`. From round 2, `Base` is the head the reviewers saw last round, with `Round: N`, `Earlier findings`, `Rejected findings` and `Fix commits`, as the story loop sends them
- The review-lead reruns the integration checks itself after each remediation. It returns `COMPLETE` or `STOPPED`, the head, the rounds, the checks, fixed, rejected findings, follow-ups, user-path ACs, needs-human items and the stop class
- Program skill section 6 shrinks to: launch the review-lead, check its head (the acceptance check), rerun the integration checks and the smoke once, record the result. A failing check or smoke goes back to the same review-lead with `SendMessage` as a fixable item. `STOPPED` stops the run with the class it names. A review-lead that died is relaunched fresh with `Relaunch: crash`
- The program-lead's "Quiet in chat" rule and short chat summary (already in the working tree on this branch)
- The hook's edit guard covers the review-lead as it covers the story-lead
- The package check knows the review-lead and its model
- The reviewer agents' `Scope: full range` paragraph names the review-lead, not the program-lead, as the one who rules
- Q13 and Q9 note the change; the PRD's agent table gets the review-lead row

**Scope (out):** a different reviewer set or model for the final review; smoke run by the review-lead; a cap on final review rounds below the manifest budget; standalone `/10x:implement` (it has no final review)
**Touches:** program skill, new review-lead agent, three reviewer agents, `hooks/pre_tool_use.py`, `scripts/check-agents.py`, their tests, Q13, Q9, PRD

**Acceptance criteria:**
- [ ] A toy manifest run, in a scratch repo with the plugin loaded from this checkout, finishes `COMPLETE`. Its log shows the final review's reviewers and program-mode remediator launched by the review-lead, and none of them launched by the program-lead
- [ ] In a final review with 2 or more rounds, every round after the first sends the reviewers `Base` = the previous round's head and `Earlier findings`, and no `Scope: full range`
- [ ] The hook refuses the review-lead's Edit or Write outside `.runs/` and the context root, as it does the story-lead's (test)
- [ ] The package check passes with `review-lead` declared `opus`, and fails a `review-lead` that declares another model (test)
- [ ] Between tool calls, the program-lead's chat text in the toy run is only wave lines and park lines. The run ends with the terminal status, **For you to check**, the next action, and the path of `summary.txt`

**Blocked by:** none
**Blocks:** none
**Parallel-eligible:** yes
