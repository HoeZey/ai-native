---
name: review
description: >-
  Three-axis review of a PR or branch (Correctness, Spec, Conventions) from the
  three read-only reviewer agents, run in parallel. Finds the spec from the
  ticket's INDEX and plan, else the PR body or linked issue. Reports only; posts
  one comment with gh only when asked. Use when the user says "/10x:review",
  "review this PR", or "review this branch", or after /10x:implement.
argument-hint: "<PR number or branch>"
allowed-tools: Bash(git diff *) Bash(git log *) Bash(git show *) Bash(git grep *) Bash(git ls-tree *) Bash(git ls-files *) Bash(git rev-parse *) Bash(git merge-base *) Bash(git cat-file *) Bash(git status *) Bash(git symbolic-ref *) Bash(git branch --show-current) Bash(gh pr view *) Bash(gh pr diff *) Bash(gh pr list *) Bash(gh issue view *)
disallowed-tools: Edit NotebookEdit
---

# Review

Run the three reviewer agents over one PR or branch and print what they return, one section per axis. This skill reports. It does not fix.

The axes stay separate. Do not merge, re-rank, or soften findings across them, and do not pick a winner. A change can pass Conventions and fail Spec (the wrong thing, written cleanly), or the reverse. That split is the point.

## 1. Pin the target

The argument is a PR number or URL, or a branch. With none, use the current branch. If that is the default branch, ask which PR or branch. Only an explicit PR number or URL reviews a PR. A branch argument always reviews the local branch, never a PR's remote head.

- **A PR:** `gh pr view <n> --json number,title,body,state,baseRefName,headRefName,baseRefOid,headRefOid,closingIssuesReferences,url`. `head` is `headRefOid`. `base` is `git merge-base <baseRefOid> <headRefOid>`. This works for open and merged PRs.
- **A branch:** `head` is `git rev-parse <branch>`, the local branch's SHA, unpushed commits included. `base` is `git merge-base <default> <head>`, where `<default>` is the ref `git symbolic-ref refs/remotes/origin/HEAD` prints, without `refs/remotes/` (for example `origin/main`), else `main`. If there is no local branch by that name, say so and stop; a remote-only branch is reviewed by its PR number. Then look for an open PR on that branch only: `gh pr list --head <branch> --state open --json number,title,body,headRefOid,closingIssuesReferences,url`. Never `--state all`: a closed or merged PR is not this branch's review. An open PR may supply the spec (step 2) and is the only place a post can go (step 5). It never changes `base` or `head`. If its `headRefOid` is not `head`, put `PR #<n> head: <short>, not the reviewed head` under the `Range:` line.

If a commit is not in the repo (`git cat-file -t <sha>`), fetch it without touching the checkout: `git fetch origin pull/<n>/head` or `git fetch origin <baseRefName>`. If it still cannot be had, save `gh pr diff <n>`, hand the reviewers that text, and say they saw the diff only.

`git diff <base>...<head>` must not be empty. If it is, say so and stop. Uncommitted changes are not reviewed; name them. Do not switch branches, check out, stash, or add a worktree. Note whether the working tree is at `head` (`git rev-parse HEAD`, `git status --short`). If it is not, the reviewers read the commit with `git show` and `git grep`.

Run each git or gh command on its own, with the literal SHAs. The permission check cannot approve `$(...)`, loops, or shell variables.

## 2. Find the spec

First match wins. Record which one you used. It goes in the report.

1. **The ticket.** Find a ticket key (`CP-07`, `S00-02`) in the PR title, the head branch, or the commit subjects. Find the context root: `context/INDEX.md`, else `docs/INDEX.md`. Find it with `find {root} -path '*/tickets/<KEY>/INDEX.md'` (the `features` layout puts it under `{root}/features/<feature>/tickets/<KEY>/`, the older one under `{root}/planning/tickets/<KEY>/`). Read it from the working tree: `{root}` may be uncommitted or ignored, so it can be absent at `head`. Read the `plan.md` beside it if there is one. The ticket's acceptance criteria are the spec.
2. **The PR body and linked issues.** With no ticket, use the PR body (for a branch, the open PR step 1 found; with none, skip to 3), and the body of each linked issue: `closingIssuesReferences`, plus any `#<n>` in the PR body (`gh issue view <n> --json title,body,url`). The stated outcomes and the test plan are the criteria.
3. **Nothing.** Say there is no spec. The spec reviewer then judges nothing and says so. Do not write acceptance criteria for it.

## 3. Run the reviewers

Launch all three in one message, in the foreground (not `run_in_background`), so they run in parallel and you have all three reports before you print. Use the Agent tool with these `subagent_type` values:

- `10x:correctness-reviewer`
- `10x:spec-reviewer`
- `10x:conventions-reviewer`

Each prompt carries only slots: `base` and `head` (full SHAs), whether the working tree is at `head`, the PR title, a line on what the change is for, and, for the spec reviewer, the spec text in full and where it came from. Role text lives in the agent definitions. Do not restate it. Do not add a worktree for them.

If an agent fails or returns something that is not its report, show that axis as `not run` with the reason. Do not fill it in yourself.

## 4. Print the report

Plain Markdown. Code spans for identifiers, paths, and flags. No raw HTML. Each Totals line is that reviewer's `Counts:` line, copied as returned; all three carry the same four severities.

```
# Review: <PR #n title | branch>
Range: <base short>...<head short>, <N> commits
Spec source: <ticket path | PR body | PR body and issue #n | none>

## Correctness      (the reviewer's section, as returned)
## Spec             (the reviewer's section, as returned)
## Conventions      (the reviewer's section, as returned)

## Totals
Correctness: blocking N, follow-up N, nit N, pre-existing N
Spec: blocking N, follow-up N, nit N, pre-existing N
Conventions: blocking N, follow-up N, nit N, pre-existing N

## For you to check
The criteria marked needs user-path verification, each with what to check. These never block.

Posted: nothing.
```

The declined-to-judge items stay in each section. The user rules on them. Pre-existing findings are listed in their section and never count against the change.

## 5. Posting

Post only when the user asked for it in this request ("post it", "comment on the PR").

For a branch target, post only to the open PR step 1 found, and only if its `headRefOid` equals the reviewed `head`. Otherwise refuse and say why: "no open PR for `<branch>`", or "PR #<n> head is `<short>` but this review is of local `<short>`; push the branch, or review `#<n>`". A closed or merged PR for the branch does not count.

1. Save the report with the Write tool to a file outside the repository working tree: in the session scratchpad directory if your environment names one, else in the system temp directory (`/tmp`), as `10x-review-<n>-<head short>.md`. Use the absolute path. Never write it inside the repository (`git rev-parse --show-toplevel`), not even in an ignored folder. Save from the `# Review` line down, without the `Posted:` line. A report this long does not survive a shell heredoc.
2. Post one comment: `gh pr comment <n> --body-file <that absolute path>`. Run it once.
3. If the call fails, check `gh pr view <n> --json comments` for your comment before any retry, so you never post twice. If `gh` cannot post, say so and stop. Post only through `gh`: no GitHub MCP tool, no `gh api`, no `gh pr review`, no inline comments, no labels, no edit of an earlier comment.
4. Replace the last line of the printed report with `Posted: <url>`.

Without that ask, post nothing and end with `Posted: nothing.`

## Report only

Do not write or edit any repository file in this session: no product code, tests, patches, ticket, or context files, even when the user agrees with a finding or asks. Agreeing is not a request to patch here, and the user can edit after the review. That is why `Edit` is disallowed. The only file you write is the post body, outside the repository (step 5). If the user asks for a fix, point at `/10x:implement KEY` for a ticket.

## Next

Blocking findings on a ticket: `/10x:implement KEY` fixes them. After the PR merges: `/10x:ship-ticket`.
