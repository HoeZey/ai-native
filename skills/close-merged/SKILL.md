---
name: close-merged
description: >-
  Move tickets from in_review to done once their work has merged into their base
  branch, then remove what that work left behind: story branches, the program
  branch, and run worktrees. Use when the session-start note names merged
  tickets or leftovers, right after a story, program or PR merges in this
  session, or when the user says something merged or asks to clean up stories.
  First step of /10x:implement and /10x:program plan. Never merges or pushes.
allowed-tools:
  - Read(/${CLAUDE_SKILL_DIR}/scripts/merged.py)
  - Bash(python3 "/*/skills/close-merged/scripts/merged.py" --fetch)
  - Bash(python3 "/*/skills/close-merged/scripts/merged.py" --clean)
---

# Close merged tickets

A ticket leaves `in_review` when its work is in its **base branch**: the branch it was built from and merges back to, which may be a feature branch and not `default_branch`. This skill closes every such ticket and removes what its build left behind. It runs on its own whenever a merge is seen, and as the first step of a standalone `/10x:implement` and of `/10x:program plan`; then the work that called it goes on. It does not promote feature decisions, and it does not start a ticket.

Not during a `/10x:program run`, which treats the user checkout as read-only: run it before the run starts or after it ends.

## 1. Find what merged

From the user checkout, run:

`python3 "${CLAUDE_SKILL_DIR}/scripts/merged.py" --fetch`

It fetches `origin` when there is one, and prints one line per item:

- `close <KEY> | <ticket file> | <evidence>`: merged. Close it (step 2) without asking.
- `check <KEY> | <ticket file> | not found in <branches>`: `in_review`, and git alone does not show a merge. Look further (below).
- `leftover <branch> [and its worktree <path>] | <sha> | <evidence>`: the branch of a closed story, or a complete program's branch, that has merged. Step 3 removes it.
- `kept <branch> | <sha> | <reason>`: not safe to remove. Leave it and name it.

The script judges a ticket against its `base:` (or the delivery base of the program run that integrated it) and against `default_branch`. A story a program integrated closes with its program, whatever its status says: a run does not always write `in_review`.

**A `check` ticket** has merged when either of these holds:

1. **Merged PR.** When `gh` is available: `gh pr list --state merged --search <KEY> --json number,title,baseRefName,headRefName,headRefOid,url` finds a PR into its base or into `default_branch` whose title, body or head branch names the key. Close it without asking.
2. **Commit.** `git log <branch> --grep=<KEY> --format="%h %s"` finds a commit that names the key as a whole word (`CP-1` does not match `CP-10`) and is the ticket's own change. A commit that only lists keys (`tickets CP-01..CP-13`), or that touches nothing outside `{root}` (`git show --stat <sha>`), is planning or bookkeeping, not evidence. This is the weakest check, so ask once for the whole batch, with the commits shown, and close only what the user confirms.

Neither: not merged. Leave the ticket alone and do not mention it.

## 2. Close

`{root}` is `context/`, else `docs/`. The changelog is `{root}/CHANGELOG.md` or repo-root `CHANGELOG.md`; with none, or when it is generated (release-please writes it), skip that line. The status row is in the feature's `INDEX.md` (`layout: features`) or in the sprint or epic `INDEX.md` that lists the ticket; `flat` has none. Do not write the tracker unless the user explicitly asks in this conversation.

For each merged ticket, in its local ticket dir:

1. When a changelog exists, under `## Unreleased`, then **Fixed** when the ticket is a fix (a `BUG-` key, `type: bug`, or a title that starts with Fix), else **Added**, append `- **<ID>**: <title from the ticket>`. If that ID already has an Unreleased bullet, update it instead of adding a second one.
2. Set front matter `status: done` on `INDEX.md`, and on `plan.md` when it exists.
3. When `layout` is `features`, move `features/<feature>/tickets/<ID>/` to `features/<feature>/done/<ID>/`. Make the move its own Bash call, apart from the script commands: those are pre-approved, and the move may need an approval. If it is refused, keep the dir and its link where they are and say so.
4. Set the ticket's status row to `done`. When step 3 moved the dir, point that row's link at the new path.

Then:

- Do not promote feature decisions while closing, and do not start another ticket. A sprint label is not merge evidence and does not belong in a decision record.
- Do not commit. Leave the edits uncommitted.

## 3. Clean up

After the closes, because the script removes a branch only once its ticket is `done`, run:

`python3 "${CLAUDE_SKILL_DIR}/scripts/merged.py" --clean`

It removes the merged story branches, a complete program's branch, and the worktrees a run made for them, and prints each branch with the SHA it had (`git branch <name> <sha>` brings one back). It keeps a worktree with uncommitted files, a branch whose head did not merge, and every branch of a run that is not `COMPLETE`. It never touches a remote branch or `.runs/`, which holds the run's log and summary.

A `kept` branch whose merged PR has `headRefOid` equal to its SHA did merge: remove it with `git branch -D <branch>`. Leave every other `kept` branch.

## 4. Report

Two lines at most: the tickets closed and the branches removed, with the edits left uncommitted; then what was kept and why. Nothing closed or removed: say nothing. Then go on with what the user asked for.

## Promote feature decisions

Not part of the close. After closing, if every row of a feature's INDEX status table is now `done`, `parked`, `dropped`, or `dup`, name promotion of that feature's decisions as an option in one line. Run it only when the user asks. If `decision_policy` is `locked_on_record`, stop. Do not move or rewrite that store.

Positive evidence, all required:

1. The feature INDEX status table is the agreed scope.
2. Every row is `done`, `parked`, `dropped`, or `dup`. Any other or unknown status blocks promotion.
3. Every `done` row has a ticket record (under `tickets/` or `done/`, or a tracker key on the row) whose status is `done`, and whose merge to `default_branch` you have checked in this conversation. A ticket closed on another base counts only once that base is in `default_branch`. A missing record blocks promotion.
4. Nested children listed on a row or ticket must each be `done`, `parked`, `dropped`, or `dup`. An open child blocks promotion.
5. At least one in-scope row is `done`. An empty table or an empty `tickets/` directory is not evidence.
6. Parked, dropped, and dup rows stay out of accepted history.

Then, for `layout: features`, copy each preliminary file to `{root}/decisions/`, set status `accepted`, and leave a pointer in the old file (same id, status `promoted`, link to the new path) so references still resolve. Stop if the destination filename exists. Do not delete the pointer. On `sprints` or `epics`, copy the settled entries out of that folder's `decisions.md` log the same way, and leave a pointer line in the log.
