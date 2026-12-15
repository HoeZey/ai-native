# Close merged tickets

The first step of a standalone `/10x:implement` and of `/10x:program plan`. It closes every ticket that sits at `in_review` and has merged to the default branch: the board card goes to Done, the changelog gets a line, and the ticket gets `status: done`. Then the skill that ran it goes on with its own work. It does not promote feature decisions, and it does not start a ticket.

## Discover

Discover the memory root: `context/INDEX.md` then `docs/INDEX.md`. `{root}` is that folder. Read `{root}/.ai-native.yml` for `board`, `default_branch`, `layout`, and `decision_policy`. Board file, when `board` is markdown: `{root}/planning/board.md`. Changelog: `{root}/CHANGELOG.md` or repo-root `CHANGELOG.md`.

Merge is judged against `default_branch` from that file. If it is missing, say so in one line and skip the close. Do not infer the branch from the repo's branch rules (`CLAUDE.md` or `.claude/rules/`).

If `board` is `jira`, or the markdown board file is absent: do not stop for a missing board, and do not create one. Update the local ticket when it exists. Do not write the tracker unless the user explicitly asks in this conversation. With no changelog, skip the changelog line.

Ticket files, by `{root}/INDEX.md` `layout`:

- `features`: `{root}/features/<feature>/tickets/<ID>/INDEX.md`, in every feature. Sprint notes, optional: `{root}/sprint-planning/<sprint>/` from the ticket frontmatter `sprint:`.
- Otherwise: `{root}/planning/tickets/<ID>/INDEX.md`, or the legacy flat file `{root}/planning/tickets/<ID>.md`. Sprint folder, optional: `{root}/planning/sprints/<sprint>/` from the frontmatter `sprint:` or the ID prefix (`S00-02` is `S00`). Epic layout: `{root}/planning/epics/<KEY>/`.

Then the feature, sprint or epic `progress.md` and folder `INDEX.md`, if they exist.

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

## ID contract

Board card and changelog line share an ID. After `- ` (and the board's checkbox) the first token is `**TICKET-ID**:`.

```markdown
- [ ] **S01-01**: Boot Month 1 with real GameState fields
```

```markdown
- **S01-01**: Boot Month 1 with real GameState fields
```

Ids look like `S01-01`, `BUG-01` or `CP-01`. A markdown close requires the ID already on the board: a confirmed ticket with no card is skipped, and you say so. A tracker close uses the local ticket id or the tracker key the user named.

## Close

For each confirmed ticket. When `board` is markdown, update the board and changelog; otherwise skip those files. If a local ticket dir exists, update it. If it does not, do not invent one.

1. Changelog section: **Fixed** when the ticket is a fix (a `BUG-` key, `type: bug`, or a title that starts with Fix), otherwise **Added**.
2. On a markdown board, remove the card from Todo, In progress, or Blocked.
3. On a markdown board, append it under `## Done` as `- [x] **ID**: title`. Ticket link: the ticket `INDEX.md` path from `{root}`, after the move in step 5 when `layout` is `features`.
4. When a changelog exists, under `## Unreleased`, then the chosen `###` heading, append `- **ID**: <same title>`. If that ID already has an Unreleased bullet, update it instead of adding a second one.
5. Set frontmatter `status: done` on `INDEX.md`. If `plan.md` exists, set its `status: done` too. When `layout` is `features`, move `features/<feature>/tickets/<ID>/` to `features/<feature>/done/<ID>/`.
6. If the feature, sprint, or epic `progress.md` exists: move the key from `doing` / `in_review` to `done`.
7. If that folder `INDEX.md` has a status cell for the key, set it to `done`.

Then:

- Do not promote feature decisions while closing.
- Do not edit sprint-log or pm-state, and do not start another ticket. A sprint accounting label is not merge evidence and does not belong in a decision record.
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
