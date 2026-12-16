# Close merged tickets

The first step of a standalone `/10x:implement` and of `/10x:program plan`. It closes every ticket that sits at `in_review` and has merged to the default branch: the changelog gets a line, and the ticket and its status row get `done`. Then the skill that ran it goes on with its own work. It does not promote feature decisions, and it does not start a ticket.

## Discover

Discover the memory root: `context/INDEX.md` then `docs/INDEX.md`. `{root}` is that folder. Read `{root}/.ai-native.yml` for `default_branch`, `layout`, and `decision_policy`. Changelog: `{root}/CHANGELOG.md` or repo-root `CHANGELOG.md`; with none, skip the changelog line. Do not write the tracker unless the user explicitly asks in this conversation.

Merge is judged against `default_branch` from that file. If it is missing, say so in one line and skip the close. Do not infer the branch from the repo's branch rules (`CLAUDE.md` or `.claude/rules/`).

Ticket files, by `{root}/INDEX.md` `layout`:

- `features`: `{root}/features/<feature>/tickets/<ID>/INDEX.md`, in every feature. Its status row is in that feature's `INDEX.md`.
- `sprints` or `epics`: `{root}/planning/tickets/<ID>/INDEX.md`. Its status row is in the sprint or epic `INDEX.md` that lists it.
- `flat`: `{root}/planning/tickets/<ID>/INDEX.md`, or the legacy flat file `{root}/planning/tickets/<ID>.md`. There is no status row.

## Candidates and merge evidence

Candidates: every ticket whose frontmatter `status` is `in_review`. None: say nothing and go on.

If `git remote` lists `origin`, run `git fetch origin <default_branch>` and judge against `origin/<default_branch>`. With no remote, judge against the local `<default_branch>`. If the fetch fails, go on with the refs you have and say so in one line. That ref is `<target>` below.

A candidate has merged when any of these holds:

1. **Story branch.** `story/<KEY>` (a standalone `/10x:implement`) or `story/<feature>/<KEY>` (a program run) exists, and `git merge-base --is-ancestor <that branch> <target>` exits 0.
2. **Merged PR.** When `gh` is available: `gh pr list --state merged --base <default_branch> --search <KEY> --json number,title,headRefName,url` finds a PR whose title, body or head branch names the key.
3. **Commit.** `git log <target> --grep=<KEY> --format="%h %s"` finds a commit that names the key as a whole word (`CP-1` does not match `CP-10`). This covers a squash merge. It is the weakest: count it only when the commit is the ticket's own change. A commit that only lists keys (`tickets CP-01..CP-13`), or that touches nothing outside `{root}` (`git show --stat <sha>`), is planning or bookkeeping, not merge evidence.

No evidence: not merged. Leave that ticket alone and do not mention it.

## Confirm once

Show one table of the merged candidates: key, title, evidence. The evidence names the check and what it found: `story/<KEY> in <target>`, `PR #<n>`, or `<sha> "<subject>"` with how you judged that commit. Then ask one question: close these, yes or no, and which keys to skip. Close only the confirmed keys.

## Close

For each confirmed ticket, in its local ticket dir:

1. When a changelog exists, under `## Unreleased`, then **Fixed** when the ticket is a fix (a `BUG-` key, `type: bug`, or a title that starts with Fix), else **Added**, append `- **<ID>**: <title from the ticket>`. If that ID already has an Unreleased bullet, update it instead of adding a second one.
2. Set front matter `status: done` on `INDEX.md`, and on `plan.md` when it exists.
3. When `layout` is `features`, move `features/<feature>/tickets/<ID>/` to `features/<feature>/done/<ID>/`.
4. Set the ticket's status row to `done`. When step 3 moved the dir, point that row's link at the new path.

Then:

- Do not promote feature decisions while closing, and do not start another ticket. A sprint label is not merge evidence and does not belong in a decision record.
- Do not commit. Leave the edits uncommitted and say so in one line, then go on with the skill that ran this.

## Promote feature decisions

Not part of the close. After closing, if every row of a feature's INDEX status table is now `done`, `parked`, `dropped`, or `dup`, name promotion of that feature's decisions as an option in one line. Run it only when the user asks. If `decision_policy` is `locked_on_record`, stop. Do not move or rewrite that store.

Positive evidence, all required:

1. The feature INDEX status table is the agreed scope.
2. Every row is `done`, `parked`, `dropped`, or `dup`. Any other or unknown status blocks promotion.
3. Every `done` row has a ticket record (under `tickets/` or `done/`, or a tracker key on the row) whose status is `done`, and this conversation has confirmed its merge to `default_branch` (the close table counts). A missing record blocks promotion.
4. Nested children listed on a row or ticket must each be `done`, `parked`, `dropped`, or `dup`. An open child blocks promotion.
5. At least one in-scope row is `done`. An empty table or an empty `tickets/` directory is not evidence.
6. Parked, dropped, and dup rows stay out of accepted history.

Then, for `layout: features`, copy each preliminary file to `{root}/decisions/`, set status `accepted`, and leave a pointer in the old file (same id, status `promoted`, link to the new path) so references still resolve. Stop if the destination filename exists. Do not delete the pointer. On `sprints` or `epics`, copy the settled entries out of that folder's `decisions.md` log the same way, and leave a pointer line in the log.
