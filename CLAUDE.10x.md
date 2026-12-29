# AI-native engineering (ai-native)

Pack-owned: `/10x:upgrade` overwrites this whole file. Keep project notes in `CLAUDE.md`, under the import line that loads this file.

Planning, design, or implementation in this repo: run the `10x` plugin's skills, one per turn, as `/10x:<skill>`. Do not invent a workflow. Do not restate a skill's steps here. Each skill names its own next command when its phase ends.

**Next session.** Every skill ends by naming the next command on its last line. That line is the default and always stays. Only when a tool that suggests a new session is in your tool list (in VS Code: `suggestSession`), also suggest that command there, if the next step reads all it needs from the repo. That covers `/10x:implement`, `/10x:program plan`, `/10x:program run <manifest>`, `/10x:review`, and `/10x:to-issues` once the PRD is written. Without such a tool, or when you are unsure, write the last line only. The prompt is the command with its arguments filled in, then the branch and the paths it reads: the new session does not see this one. Do not suggest one when the next step needs this conversation: after a grill with nothing written down, name `/10x:write-a-prd` only. Do not start the next phase's skill on your own; when the user asks for one, by command or in words, run it. An agent never suggests a session.

This repo has no Jira. Product, PM, and engineering contract live under `context/`.

`board`, `default_branch`, and `decision_policy` live in `context/.ai-native.yml`. When `board` is jira, the `tracker` object is there too.

## Read order

If `context/INDEX.md` exists, read it. Honor `layout`, `current`, `current_feature`, and path keys (`features_dir`, `sprint_planning_dir`, `sprints_dir`, `tickets_dir`). Then read that folder INDEX. Honor `phase`, `skill`, and `ticket`. Then run that named skill as `/10x:<skill>`; its text loads when it runs.

If `context/TOOLS.md` exists, use those tools. Skip tools that are missing.

Lookup: `context/README.md` → `TOOLS.md` → INDEX (via `layout`) → one ticket `INDEX.md` (under `features/<feature>/tickets/` when `layout` is `features`, otherwise `planning/tickets/`) then that ticket's `plan.md`.

## Phase map

| Phase | Command |
|---|---|
| Too big for one session | `/10x:wayfinder` |
| Idea | `/10x:grill-me`, or `/10x:grill-me-with-docs` with the glossary and decisions inline |
| Research or prototype (optional) | `/10x:research`, `/10x:prototype` |
| PRD | `/10x:write-a-prd` |
| Tickets | `/10x:to-issues` |
| Build one to three stories | `/10x:implement KEY [KEY...]` |
| Build many stories | `/10x:program plan`, then `/10x:program run <manifest>` |
| Review a PR or branch | `/10x:review <PR or branch>` |
| After merge | Nothing to type: Claude runs `/10x:close-merged` (see Rules) |
| Bug report, hard bug | `/10x:qa`, `/10x:diagnosing-bugs` |
| Sprint schedule | `/10x:sprint-planning` |
| Context will reset | `/10x:handoff` |

## Rules

- Preliminary decisions can change until the feature merges. Decisions that apply are inlined in `plan.md`.
- Ticket status lives in each ticket's `INDEX.md` front matter. The feature INDEX status table mirrors it, one row per ticket.
- Next work comes from the feature INDEX status table, in `blocked_by` order. Mutate `context/` per `README.md`.
- A planning session writes the spec and `plan.md`. `/10x:implement` and `/10x:program run` execute; the ticket goes to `in_review` when its story is green (set by `/10x:implement`; a program run sets it only when the manifest's allowed writes name it). `/10x:review` reports only.
- `done` only after merge into the ticket's base branch: `base:` in its front matter, else `main`. Run `/10x:close-merged` without being asked when the session-start note names merged work, and right after a merge in this session. It also removes the merged story and program branches.
- Do not promote feature decisions from a ticket close.
- Ticket state lives in `context/`. Do not store it in Claude auto-memory.
- No ticket AC in this file. No copy of skill text. `context/` is committed working memory.

## Path remaps

Skills name these defaults. Here they map to:

| Skill default | Here |
|---|---|
| Project glossary | the `## Glossary` section of `CLAUDE.md`, terms only |
| `docs/adrs/` | `context/decisions/` after the whole feature has merged and promotion evidence passes. Until then: preliminary records for this `layout` |
| Jira board | the feature INDEX status table, `context/features/<feature>/INDEX.md` |
| Jira issue | `layout: features` → `context/features/<feature>/tickets/<ID>/INDEX.md` + `plan.md`. Otherwise `context/planning/tickets/<ID>/INDEX.md` + `plan.md` |
| Working memory | `context/` (`context/INDEX.md` router) |
| Changelog | `context/CHANGELOG.md` or `CHANGELOG.md` |

Per skill:

- **grill-me-with-docs**: new terms go in the glossary section above. Pack default: new decisions are preliminary, not accepted history. If `decision_policy` is `locked_on_record`, honor that store and do not relocate it.
- **wayfinder**: one destination, one map. A markdown map is `context/features/<feature>/map.md`: the destination is a feature, so the map starts its folder. A Jira epic only when `tracker.kind` is `jira` and the user asks to publish.
- **to-issues**: quiz, then write the ticket dir for this `layout` (`features/<feature>/tickets/<ID>/` or `planning/tickets/<ID>/`) with `## current` / `## ac`, and a row on the feature INDEX status table. Parent/child grouping is links, not nested directories. `plan.md` comes from the planning session, not this skill. Tracker writes only when the user asks.
- **implement**, **program**: a Story is a `KEY` argument, else `context/INDEX.md` `current_feature` → that feature INDEX's `ticket`. Its dir is `features/<feature>/tickets/<KEY>/`: INDEX.md + `plan.md`. Execute the plan; the ticket ends at `in_review`, not `done`.
- **review**: the spec source is INDEX.md + `plan.md`. Report only.
- **qa**: a missing feature or bug goes to that layout's ticket dir, and a row on the feature INDEX status table.

## Do not

- Run grill, PRD, or build skills from inside another skill
- Invent a WIP limit. A project that wants one sets it in `CLAUDE.md`
- Write the tracker unless the user explicitly asks
