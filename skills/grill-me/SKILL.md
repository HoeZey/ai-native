---
name: grill-me
description: >-
  Interrogate an idea, feature, or refactor one question at a time, each with
  a recommended answer and rationale. Codebase exploration before asking. Use
  when the user says "grill me", "stress-test this plan", or before writing a
  PRD for any non-trivial change that still fits one session.
---

# Grill Me

Keep asking until you and the user share an understanding. Then stop.

If the route is still foggy and will not fit this sitting, stop and recommend `/10x:wayfinder` instead of grinding two hundred questions.

Start in a **new session**, not on top of a plan an agent already wrote.

This skill is **stateless**: it does not write `CONTEXT.md` or ADRs. The decisions log may be spoken or handed to `/10x:handoff` / `/10x:write-a-prd`. For glossary + ADRs, use `/10x:grill-me-with-docs`.

## Hard rules

1. **One question per turn.** Never bundle.
2. **Recommended answer + one-sentence rationale** every time. You go first; the user reacts.
3. **No questions the codebase (or environment) can answer.** Read it, search it, or run the tests first.
4. **Walk the design tree.** The frontier is every decision whose prerequisites are already settled. Ask the highest-leverage frontier question; resolve the branch before opening dependents.
5. **Ungrillable → `/10x:prototype`.** "How should this feel?", "one long form or three pages?" — talking will not get you there. Stop grilling that branch, time-box a prototype, come back and answer in one line.
6. **Stop at shared understanding**, not when questions run out. Do not start implementing.

## Asking

Ask with the AskUserQuestion tool, one question per call. Use it even though a recommended default exists.

- `question`: `Q<N>. <question>`, plus the one fact from the code it hinges on. The dialog can hide earlier text.
- First option: the recommended answer, label ending `(Recommended)`, the Why as its description.
- Other options: real alternatives only (the tool needs 2–4). "Other" is built in for free-text answers.
- Longer evidence (file:line findings) goes in the message text before the call.

No AskUserQuestion on this host: print the text format below.

```
Q<N>. <question>
  Recommended: <default answer>
  Why: <one-sentence rationale>
  Alternatives: <opt-in, only if real>
```

## Workflow

1. Read the brief once. Map the decision tree silently.
2. For each candidate question, try reading, searching (`rg`, `grep -r`), or running the tests first. Examples:
   - *"What auth library?"* → search the manifest files.
   - *"Does X exist?"* → `find` or search for it.
   - *"What's the schema?"* → read the latest migration.
3. If the question is ungrillable, say so and switch to `/10x:prototype`.
4. Ask the highest-leverage unresolved frontier question.
5. Record the answer. Loop.
6. Close with a bullet-list **decisions log** — feeds `/10x:write-a-prd`, `/10x:prototype`, `/10x:handoff`, or a `/10x:wayfinder` ticket.

## Next

Shared understanding reached and the decisions log closed: the last line of the message names the next command.

> Next: `/10x:write-a-prd`

Name it; do not run it from here. When the grilling ended differently, name that command instead:

- Too big for one sitting: `/10x:wayfinder`.
- A branch talking cannot settle: `/10x:prototype`, then `/10x:handoff`.
- The session is long, or will reset before the PRD: `/10x:handoff` first.

## Credit

Original mental model: [Matt Pocock's grilling skill](https://github.com/mattpocock/skills). One-question-per-turn kept (BONDage / May 2026 Matt); current Matt default is frontier rounds.
