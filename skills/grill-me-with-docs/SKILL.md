---
name: grill-me-with-docs
description: >-
  Run the `/10x:grill-me` loop while grounding every question in the project glossary
  and ADRs, updating the glossary inline. Use when the user says "grill me with docs",
  "grill-with-docs", or works in a mature codebase with established conventions.
---

# Grill Me (with docs)

Same loop as `/10x:grill-me` (one question per turn, ungrillable → `/10x:prototype`, design tree), calibrated to the project's language and past decisions.

## Prerequisites

- **Project glossary** — the `## Glossary` section of the project's `CLAUDE.md`, or of `CLAUDE.local.md` when that is the file that imports `CLAUDE.10x.md`. Terms only (no implementation, no spec). It is already loaded: every session and agent in the repo gets that file. So keep it short.
- A root `CONTEXT.md` is where older versions kept the glossary. If there is one, read it, and offer once to move its terms into the section and delete the file.
- **Decision records** — final history, when it exists, is `{root}/decisions/` (or a legacy `docs/adrs/` / `docs/adr/` folder). In-flight choices are not written there under the pack default. `root` comes from `context/` or `docs/` INDEX.

If neither exists, ask once: *"No glossary or ADRs found — scaffold as we go, or run plain `/10x:grill-me`?"*

## Workflow

1. Read the ADR index before the first question. Use the glossary's terms.
2. Run the `/10x:grill-me` loop (see that skill). Challenge terms that conflict with the glossary immediately.
3. **Update the glossary inline** when a term resolves — one-line definition + example. Add the `## Glossary` heading with the first term, and touch nothing else in that file. Show the diff before writing. Do not batch until the end. Do not put implementation in the glossary.
4. **Record a decision** only when **all three** are true:
   - hard to reverse
   - surprising without context
   - the result of a real trade-off
   Read `{root}/.ai-native.yml` `decision_policy` when that file exists.
   - `locked_on_record`: write where the project adapter or companion rule says. Do not rewrite an existing record. Supersede if that project already does; otherwise stop and ask. Do not move records into a new tree.
   - `preliminary_until_feature_merge`, or the key is absent and no project instruction locks the store: on `layout: features`, add or update `features/<feature>/decisions/<id>.md` with status `preliminary`. Do not create an accepted file under `{root}/decisions/`. On `sprints` or `epics`, update that folder's `decisions.md` log. On `flat`, record the choice in the handoff or ticket plan, not as accepted history.
   If you replace a record, update references that cite the old id.
5. Close with the same decisions log as `/10x:grill-me`, plus glossary additions and preliminary records touched. Do not list them as accepted ADRs.

Skip the record if any of the three is missing. Most sessions add glossary lines and few or no decisions.

## Next

Shared understanding reached and the decisions log closed: the last line of the message names the next command.

> Next: `/10x:write-a-prd`

Name it; do not run it from here. When the grilling ended differently, name that command instead:

- Too big for one sitting: `/10x:wayfinder`.
- A branch talking cannot settle: `/10x:prototype`, then `/10x:handoff`.
- The session is long, or will reset before the PRD: `/10x:handoff` first.
