---
name: handoff
description: >-
  Package discovery-phase decisions, research, and prototype outcomes into a
  single file so nothing is lost when context is reset. Use when the user says
  "handoff", "package this for the next session", after `/10x:grill-me`,
  `/10x:wayfinder`, or `/10x:prototype`, or before `/10x:write-a-prd`.
---

# Handoff

Prevent LLM context rot. Decisions, not code. Link, don't duplicate. Cross-cutting — not a prototype phase.

## When to run

- After `/10x:prototype` produces a decision, before the next planning skill.
- After a long `/10x:grill-me` or `/10x:wayfinder` session, before a new session (`/clear`) or the next day.
- Any time the next phase will run in a fresh context window.

## Workflow

1. Pick a location: `.handoff/<feature-slug>.md` (committed if days away; tmp if same-session).
2. Pull in: the grilling decisions log, the `/10x:wayfinder` map's Decisions so far (link the map), `research.md` (link), prototype **decisions** only, new `CONTEXT.md` entries, and preliminary decision records. Do not copy preliminary records into `{root}/decisions/` as accepted history.
3. Write using the template below.
4. Tell the user where it is and name the next command (see Next).

## Template

```markdown
# Handoff: <feature>

## Goal
<one sentence>

## Decisions made
- <decision> — because <reason>

## Research artifacts
- [research.md](path) · [preliminary decision](path) · [map](path-or-tracker-url)

## Prototype outcomes
- Question: <probed> · Decision: <learned>

## Open questions (intentionally deferred)
- <thing> — and why

## Domain language additions
- <term> — <definition>

## Next command
`/10x:write-a-prd` | `/10x:wayfinder` | `/10x:grill-me` | `/10x:implement KEY` | `/10x:program plan` | other

## Watch out
- <gotcha future-you would forget>
```

## Hard rules

- **Decisions, not code snapshots.**
- **Link to `research.md`, ADRs, prototype files, Jira — don't inline.**
- **Redact** API keys, passwords, tokens, and personally identifiable information.
- **Name the next command.** Planning chain next is usually `/10x:write-a-prd` or `/10x:wayfinder`, not `/10x:tdd`.
- **One handoff per feature.** Update in place; no `handoff-v2.md`.

## Next

Handoff written: the last line of the message gives the path and the command to run in a new session (`/clear`), with the path as its argument.

> Next: `/10x:write-a-prd .handoff/<feature-slug>.md`

That is the usual command once the decisions are settled. If the route is still foggy, name `/10x:wayfinder`. If questions remain open, name `/10x:grill-me`. Name it; do not run it from here.
