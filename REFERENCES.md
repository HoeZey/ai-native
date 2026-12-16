# References

Human-facing credits. Skills do not include this file; agents should not load it.

## Process skills (10x)

Inspired by [Matt Pocock's skills](https://github.com/mattpocock/skills) (grill, destination maps, spec, tickets, implement-as-orchestrator) and Theo Depraetere’s [BONDage](https://www.linkedin.com/feed/update/urn:li:activity:7463151557669228546/) write-up.

Local deltas in this catalog:

- `/10x:tdd` keeps **Beck** (refactor while green). Later Matt TDD is red-green only.
- The skills default to **Jira** wording where a tracker is named. Local-ticket / `context/` remaps live in the generated `CLAUDE.10x.md`, not in the skills.
- `/10x:review` is report-only (three axes: Correctness, Spec, Conventions).
- No separate close command: `/10x:implement` and `/10x:program plan` first close the tickets that merged (changelog line, `done` on the ticket and its INDEX row). A Jira tracker is written only when you ask.

## Memory layer

Ticket-dir contract (`INDEX.md` spec + `plan.md` implementer SoT) and an INDEX router with `layout` as a parameter. A work clone excludes `context/` through `.git/info/exclude`. `grep -r` and `find` still see it, and an `.ignore` holding `!/context/` re-includes it for a plain `rg`. Claude Code's search is ripgrep-based, so no tool-specific ignore file is needed. Worked through personal repos (Jarvis, Quota) after a Braid-shaped `epics/` pack.
