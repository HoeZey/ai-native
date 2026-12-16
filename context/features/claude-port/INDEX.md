---
key: claude-port
type: feature
phase: implement
skill: multi-agent-implement
ticket: CP-14
layout: features
---

# Claude port

Move the catalog from Cursor to Claude Code as the `10x` plugin. One release makes it load (P0–P2) and turns the guardrails, now written as prose, into subagents, hooks, and tool limits ([Q4](decisions/Q4.md)).

The active feature: `context/INDEX.md` routes here (switched 2026-12-14). Tickets are under [tickets/](tickets/).

## Read

0. [prd.md](prd.md): the contract, signed off 2026-12-14. Read this first.
1. [inventory.md](inventory.md): every Cursor coupling, with file:line and severity (P0 / P1 / P2 / OK).
2. [claude-facts.md](claude-facts.md): Claude Code behaviour the port relies on, with doc links, checked 2026-12-12.
3. [opportunities.md](opportunities.md): redesign proposals given Claude's subagents, hooks, worktrees, and plugins.
4. [review-evaluation.md](review-evaluation.md): the review shape, checked against 16 run logs and the user's messages in 72 Cursor sessions.
5. [review-comparison.md](review-comparison.md): how the built-in `/code-review`, Anthropic's plugin, CodeRabbit, Greptile, Copilot, Bugbot, PR-Agent, and superpowers review, compared with ours.

## Decided (preliminary)

- [Q1](decisions/Q1.md): Claude Code only. Drop Cursor.
- [Q2](decisions/Q2.md): distribute as a Claude Code plugin.
- [Q4](decisions/Q4.md): one release. The port and the redesign (agents, hooks, review shape, entry points) ship together.
- [Q5](decisions/Q5.md): no solo implement. `/10x:implement KEY [KEY…]` (1–3 tickets, no manifest), `/10x:program plan | run`, and a thin `/10x:review <PR|branch>`.
- [Q6](decisions/Q6.md): no plan mode. `program plan` stays: it writes the manifest and stops, guarded mechanically (no `Agent` tool, a hook refuses branch and worktree commands).
- [Q7](decisions/Q7.md): upgrade moves the project notes over, deletes the Cursor files the pack owns, lists the rest, and does not commit.
- [Q8](decisions/Q8.md): one plugin, `10x`. Packs are retired. Graft is no longer shipped.
- [Q9](decisions/Q9.md): Correctness / Spec / Conventions reviewers, scoped re-review. User-path acceptance (the ac-tester) is deferred (2026-12-14): "needs user-path verification" ACs become follow-ups in the summary.
- [Q10](decisions/Q10.md): no router skill and no adapter. The pack-owned `CLAUDE.10x.md` is imported with one line from `CLAUDE.md` (personal clone) or `CLAUDE.local.md` (work clone). Work-clone ignores go to `.git/info/exclude`.
- [Q11](decisions/Q11.md): in a work clone with a team `AGENTS.md` and no `CLAUDE.md`, also import `@AGENTS.md` (decided in the PRD, 2026-12-14).
- [Q12](decisions/Q12.md): guardrails are PreToolUse hooks in the plugin's hooks config, keyed on `agent_type` or a per-session `.runs/` marker (decided in the PRD, 2026-12-14). The CP-P2 experiment kept the marker (2026-12-14).
- [Q13](decisions/Q13.md): agents are program-lead, story-lead, builder, the three reviewers, remediator, and integrator. The program-lead launches a story-lead per story, a fresh integrator per wave, and the program-branch remediator. The story-lead runs the `implement` loop. In a standalone `/10x:implement`, your session is the story-lead (decided in the PRD, 2026-12-14).
- [Q14](decisions/Q14.md): a model per agent. Opus for the story-lead, correctness-reviewer, and remediator; sonnet for the builder, spec-reviewer, conventions-reviewer, and integrator (decided 2026-12-14).
- [Q15](decisions/Q15.md): no `/10x:ship-ticket`. A standalone `/10x:implement` and `/10x:program plan` first close the `in_review` tickets that merged, after one confirm (decided 2026-12-15).
- Release shape (old question 3): no release planning for now. Ship when ready.

## Open questions

None from the grill (2026-12-14).

## Tickets

Published 2026-12-14 by `to-issues`. Research CP-P1 and CP-P2 were run as experiments the same day ([claude-facts.md](claude-facts.md) §11), so they are not tickets. The ac-tester is deferred ([Q9](decisions/Q9.md)).

| key | status | blocked_by | title |
|---|---|---|---|
| [CP-01](tickets/CP-01/INDEX.md) | in_review | — | Install `10x` from this repo's marketplace |
| [CP-02](tickets/CP-02/INDEX.md) | in_review | — | Init writes `CLAUDE.10x.md` and one import line, and no Cursor files |
| [CP-03](tickets/CP-03/INDEX.md) | in_review | CP-02 | Upgrade moves a Cursor-layout consumer to `CLAUDE.10x.md` |
| [CP-04](tickets/CP-04/INDEX.md) | in_review | CP-01, CP-03 | Dogfood: this repo runs on the plugin and `CLAUDE.10x.md` |
| [CP-05](tickets/CP-05/INDEX.md) | in_review | — | Every skill names its next `/10x:` command, and none talks Cursor |
| [CP-06](tickets/CP-06/INDEX.md) | in_review | CP-07 | `/10x:implement KEY [KEY…]` runs the build, review and remediate loop until green |
| [CP-07](tickets/CP-07/INDEX.md) | in_review | CP-01 | `/10x:review <PR|branch>` gives a three-axis report from the reviewer agents |
| [CP-08](tickets/CP-08/INDEX.md) | in_review | CP-01 | Plugin agents can't push, remove worktrees, or switch the user's checkout, and the story-lead can't edit code |
| [CP-09](tickets/CP-09/INDEX.md) | in_review | CP-03 | Upgrade moves a hand-ported Claude layout to `CLAUDE.10x.md` |
| [CP-10](tickets/CP-10/INDEX.md) | in_review | CP-01 | `/10x:program plan` writes the manifest and stops |
| [CP-11](tickets/CP-11/INDEX.md) | in_review | CP-06, CP-10 | `/10x:program run <manifest>` runs a story-lead per story and a fresh integrator per wave |
| [CP-12](tickets/CP-12/INDEX.md) | in_review | CP-06, CP-08, CP-10, CP-11 | `/10x:program plan` can't branch or launch agents, and a lead session can't edit code |
| [CP-13](tickets/CP-13/INDEX.md) | in_review | CP-04, CP-05, CP-09, CP-12 | Release check: `10x` installs from a tag and runs its own loop on this repo |
| [CP-14](tickets/CP-14/INDEX.md) | todo | — | A review-lead runs the final program review, and its later rounds review only the fixes |

Waves: (1) CP-01, CP-02, CP-05 → (2) CP-03, CP-07, CP-08, CP-10 → (3) CP-04, CP-06, CP-09 → (4) CP-11 → (5) CP-12 → (6) CP-13. Critical path: CP-01 → CP-07 → CP-06 → CP-11 → CP-12 → CP-13.
