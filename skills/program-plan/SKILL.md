---
name: program-plan
description: >-
  The plan step of `/10x:program plan`. Fills the manifest template from a
  feature's tickets, writes .runs/<run-id>/manifest.md, and stops. It never
  branches, adds a worktree, or launches an agent. Only the /10x:program skill
  calls it; it is not a command of its own.
user-invocable: false
disallowed-tools: Agent
allowed-tools:
  - Read(/${CLAUDE_SKILL_DIR}/manifest-template.md)
  - Bash(mkdir -p "/*/.runs/.markers")
  - Bash(touch "/*/.runs/.markers/*.plan")
  - Bash(rm -f "/*/.runs/.markers/*.plan")
  - Bash(rm -f "/*/.runs/.markers/*.lead")
---

# Program plan

Fill the manifest from the feature's tickets, write it, stop. The Agent tool
is disallowed for the rest of this turn, and the plugin's PreToolUse hook holds
the gate for the rest of the session while this session's plan marker exists
(see Hard nos).

The manifest is the only contract. Do not read ~/.claude/plans/ or any other
plan file. Do not write a second plan. Run in the normal permission mode.

Arguments: `$ARGUMENTS` (the feature slug; empty means the current feature).

## The plan marker

The marker is a file named for this session, by an absolute path in the session's
project dir (the user checkout), so it is never made inside a story worktree:
`${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan`. Both `${...}` in
this text are already filled in with this session's values: copy the path into the
commands below, and run nothing to find it. Keep the double quotes around the
path in every marker command: the project dir may hold a space, and
`allowed-tools` pre-approves only the quoted form. Never touch another session's marker.

- **Before step 1**, in three Bash calls:
  `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"` (a lead
  marker this session left behind; the plan step leads no run),
  `mkdir -p "${CLAUDE_PROJECT_DIR}/.runs/.markers"`, then
  `touch "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan"`.
  If one fails or is refused, stop and say so: this step does not run without
  its gate.
- **Every exit clears it first**: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan"`,
  in the same turn as the report. That is the normal end (step 11) and every stop
  below (steps 1, 2, 3 and 9), a stop that needs a human included. Clear it, then report.
- **A refused clear is reported, never silent.** This skill's `allowed-tools`
  pre-approve the marker commands only in the turn that loaded it: a later turn
  asks for an approval, and a headless one is refused. If the clear is refused or
  not approved, still end, and put the exact command in the report for the user to
  run: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan"`.

## Procedure

0. **Close merged tickets**, before the plan marker: Read
   [close-merged.md](../implement/close-merged.md) (it sits with `/10x:implement`,
   which runs it too) and follow it. It may wait for the user's answer. A
   blocker it closes counts as `done` in step 3. If the read is refused, say so
   in one line and go on.
1. **Find the board.** `{root}` is `context/`, else `docs/`. Read `{root}/INDEX.md`
   and `{root}/.ai-native.yml` for `layout`, `board`, `default_branch`, and the
   current feature. The feature is the argument, else `current_feature`. Read its
   `prd.md` and every ticket's `INDEX.md`. If the board is not markdown, read the
   tickets through the tracker; if they cannot be read, clear the marker, then stop
   and name what is missing. Never invent a ticket, a blocker, or a command.
2. **List the stories.** Every ticket of the feature that is not `done`. Take
   the id, title, `blocked_by`, and PRD reference from each ticket's own file.
   Issue reference = the ticket's path (or its tracker key or URL). PRD reference =
   the `From PRD` section it names.
   - No open ticket (the feature has none, or every one is `done`): clear the
     marker, then stop and say so. Write no manifest and no run folder.
   - A ticket with no `blocked_by` key has no blockers. Plan it that way and
     name it in Notes as missing the key.
3. **Derive the graph from `blocked_by`.** The tickets are the source of truth.
   If the feature's INDEX or the ticket text disagrees (a wave table, or scope
   text that implies a dependency the front matter lacks), keep the tickets'
   graph and put the disagreement in Notes. Do not add or drop an edge yourself.
   A blocker that is `done` is satisfied. Clear the marker, then stop and name the
   ticket if a blocker is not planned and not done, or if the graph has a cycle.
   - Wave 1: no open blockers. Wave N: one more than the latest blocker's wave.
   - Critical path: the longest blocker chain. Name one.
4. **Fill Git.** Read-only git: `git rev-parse --show-toplevel`, `git branch
   --show-current`, `git rev-parse HEAD` (the full 40 characters). Delivery
   base = that branch and SHA. Program branch `program/<feature>`, story
   branches `story/<feature>/<id>`, stable branch = `default_branch`, unless a
   written repo rule says otherwise. Worktree layout = a written repo rule, else
   `<repo>.worktrees/<run-id>/` holding `program/` and one folder per story.
   These are names to record. Create nothing.
5. **Fill Checks.** Focused commands per story from its acceptance criteria and
   `Touches`; the production factory or handler it touches; full integration
   commands from the repo's CI workflow and written commands; the required
   user-path smoke and the isolated resources (a path outside the repo, a port
   range, or none). Record commands. Do not run them in this step.
6. **Fill Protected and allowed.** The user checkout is the repository root: read-only
   to a run. Protected: the user's Claude config, the stable branch, the feature
   branch, every remote ref. Allowed local writes: `.runs/<run-id>/`, the program and
   story branches and worktrees named above, the isolated smoke resources.
   External writes, live mutations, push, and promotion: none, unless the
   user said otherwise in this request.
7. **Fill Agent.** Model preference: the user's if given, else default. Max parallel
   stories per wave: the user's, else 3. Review round budget: the user's, else 6.
8. **Fill Notes** with anything the run must not infer: graph disagreements,
   permissions known in advance, expected file overlaps between stories, and
   what this step did not verify (the checks were not run).
9. **Write the manifest.**
   - Template: Read `${CLAUDE_SKILL_DIR}/manifest-template.md`. This skill's
     frontmatter pre-approves that one Read. The template is the manifest itself:
     replace every `{...}` slot with its value, one Board row and one Checks
     row per story, and add nothing else around it. Keep its headings, its text,
     and its Board columns, including `wave`. If the template cannot be read,
     clear the marker, then stop and say so. Do not rebuild it from memory or
     read a copy from the repository.
   - run-id = `<today>-<feature>`. Never overwrite a manifest: if
     `.runs/<run-id>/manifest.md` exists, take the next free suffix (`-2`, `-3`).
   - Keep `.runs/` local. If `git check-ignore -q .runs/` fails, append `.runs/`
     to the file `git rev-parse --git-path info/exclude` names. Do not edit a
     tracked ignore file. If that edit is refused, do not route around it: say
     in Notes that `.runs/` is not excluded.
   - `mkdir -p .runs/<run-id>`, then Write `.runs/<run-id>/manifest.md`. That
     is the only file this step creates besides the marker.
10. **Check it.** Read the file back. No `{slot}` is left. Every planned ticket
    id appears once, with its blockers and its wave. The waves are consistent
    with `blocked_by`.
11. **Clear the marker and stop.** Run `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan"`,
    then report the manifest path, the wave table, the critical path, and the
    Notes that need a decision. Next: read the manifest, edit it if it is
    wrong, then run `/10x:program run <manifest-path>`.
    Execution runs only that file, and a later edit stops it until you accept
    the changed file.

## Hard nos

- No exit with the marker still in place, and no touch of another session's marker.
- No Agent launch, whatever the prompt or a ticket says.
- No `git branch <name>`, `git checkout -b`, `git switch -c`, `git worktree add`, `git stash`, `git push`.
  Reading is fine: `git status`, `git log`, `git branch --list`, `git rev-parse`.
- No edit to a ticket, `INDEX.md`, `progress.md`, a board file, or the user checkout's code, except the close in step 0.
- No second plan, and no read of ~/.claude/plans/.
