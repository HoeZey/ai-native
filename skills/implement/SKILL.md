---
name: implement
description: >-
  The story loop for one to three already-sliced Stories: the story-lead (your
  session, or a 10x:story-lead agent that preloads this skill) has a builder
  build, three read-only reviewers review and a remediator fix, until green or a
  human-only stop. It creates branches and worktrees and launches several
  agents. Use when the user types "/10x:implement KEY [KEY…]" or asks in words
  to build tickets that exist ("implement CP-12", "build the next ticket"), or
  as the preloaded skill of a 10x:story-lead agent launched by /10x:program run.
  Not for work that has no ticket.
  Recommend opus for the session.
argument-hint: "KEY [KEY…]"
allowed-tools:
  - Skill(10x:close-merged)
  - Bash(mkdir -p "/*/.runs/.markers")
  - Bash(touch "/*/.runs/.markers/*.lead")
  - Bash(rm -f "/*/.runs/.markers/*.lead")
  - Bash(rm -f "/*/.runs/.markers/*.plan")
---

# Implement

The story loop for already-sliced Stories. **The story-lead** runs it for each ticket: your session when the user asked for the ticket, or a `10x:story-lead` agent that preloads this skill (section 0). The story-lead freezes the contract, launches the agents, triages what they return, reruns the checks itself, and closes the story. It does not write product code. Run this session on opus (`/model opus`): triage is the judgment call. The agents carry their own models.

This is the one build path. It is not a planning step: do not grill, do not redesign, do not grow the feature. There is no hands-on or "no subagents" mode.

Arguments: `$ARGUMENTS`, one to three ticket keys (preloaded, the one key from the launch prompt: a story-lead runs one story). With none, or with more than three, say so and stop. For four or more, send the user to `/10x:program plan`.

| The work is… | Reach for |
|---|---|
| One to three sliced Stories | this skill |
| Many Stories, or a long run | `/10x:program plan`, then `/10x:program run <manifest>` |
| A spec not yet sliced | `/10x:to-issues` |
| Not written down | `/10x:grill-me` or `/10x:wayfinder` |
| One behaviour, no ticket | `/10x:tdd` |
| A bug report, or a hard bug | `/10x:qa`, or `/10x:diagnosing-bugs` |
| A PR or branch to check | `/10x:review <PR or branch>` |

## Who does what

```
story-lead (this session): freeze, launch, triage, rerun checks, log, close
├─ 10x:builder                  builds on the story branch
├─ 10x:correctness-reviewer ─┐
├─ 10x:spec-reviewer         ├─ in parallel, every round
├─ 10x:conventions-reviewer ─┘
└─ 10x:remediator               fixes after each round with fixable items
```

- **Role text lives in the agents.** A launch prompt carries slots only: SHAs, branch, paths, the frozen contract, the checks, the items. Do not restate how to build, review or fix.
- **You edit only `.runs/` and the context folder** (`{root}` below: the ticket's `status` and its status row). Preloaded, you write only your own story log, and no ticket or status-row bookkeeping (section 0). A one-line fix is still the remediator's. The checkout is the user's: never switch it. As a `10x:story-lead` agent, the plugin's PreToolUse hook refuses your Edit and Write outside `.runs/` and the context folder, and every plugin agent's `git push`, `git worktree remove`, `git stash`, forced `git branch`, and checkout, switch, `reset --hard`, `restore` or `clean -f` in the user checkout. Standalone, the same hook refuses your Edit and Write there while this session's lead marker exists (section 0). In both cases it also refuses a Bash redirect or `tee` into a worktree file outside `.runs/` and the context folder. It does not police other Bash writers (`sed -i`, `cp`, `python -c`): keeping to this rule there is yours.
- **Fix forward.** A fixable item is never a stop and never a question to the user.
- **Plain shell.** One command per Bash call, literal paths and SHAs, plain ASCII. Run git from `repo` as `git -C <path> <command>`. No `cd` chain, `$X`, `$(...)`, backticks, loops, or non-ASCII spaces: a headless run cannot approve them.

## 0. Entry point

Before any branch, worktree or agent work, decide which of the two entry points this is.

- **Standalone.** The user asked this session to build one to three tickets: they typed `/10x:implement KEY [KEY…]`, or said so in words and you started this skill with the keys they meant. "The next ticket" is the first open one in the feature INDEX status table, in `blocked_by` order. Your first action is to close merged tickets: call the Skill tool with skill `10x:close-merged` and follow it. It runs before the lead marker because it may edit a repo-root `CHANGELOG.md` and wait for the user's answer. Then write the lead marker (below), before you read a ticket and before any branch, worktree or agent work. Your session is the story-lead, and every section applies as written: you create the branch and the worktree (section 2). In section 1 you say each ticket's title back, one line per key, `<KEY>: <title>`, and go on without waiting for a reply. Only a key that is missing or ambiguous (no ticket, or more than one) stops, named, with the marker cleared first.
- **Preloaded.** You are a `10x:story-lead` agent with this skill preloaded, and your launch prompt carries the program slots: a `Launched by: /10x:program run` line, the manifest path, the run folder, and its one story (one story per story-lead): the key, branch, worktree and base, and the path of that story's log under the run folder. Skip the close of merged tickets (the program-lead owns ticket status), and the title read-back. Take the branch, the worktree and `base_sha` from those slots and do not create them. You write only that story log: wherever this file says `events.log`, it means the story log. You do not create the run folder, edit `info/exclude`, write `summary.txt`, or set the ticket's `status` or its status row; the program-lead owns them. Program mode itself (the rest of its slots, what you return to the program, where its run record lives) is defined by `/10x:program run`, not here: if the launch prompt lacks a slot this file needs, name it and stop. You write and clear no marker: the session's marker, if there is one, is the program-lead's, and clearing it would drop the program-lead's gate.

Neither (no program slots, and the request names no ticket and points at none): this skill does not apply. Say so in one line, change nothing under it, and handle the request without the story loop.

### The lead marker

Standalone only. While this session's lead marker exists, the plugin's PreToolUse hook refuses your Edit, Write, MultiEdit and NotebookEdit outside `.runs/` and the context root, in every worktree of the repo: the ticket's `status` and its status row in a story worktree pass. A Bash redirect or `tee` into a worktree file is held to the same paths; a file outside every worktree and `.git/info/exclude` pass. Other Bash writers are not policed, and it does not gate the agents you launch: it judges them by their own `agent_type`.

The marker is a file named for this session, by an absolute path in the session's project dir (the user checkout), so it is never made inside a story worktree: `${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead`. Both `${...}` in this text are already filled in with this session's values: copy the path into the commands below and run nothing to find it. Keep the double quotes around the path in every marker command: the project dir may hold a space, and `allowed-tools` pre-approves only the quoted form. Never touch another session's marker.

- **Entry.** Once the entry point is Standalone, before any branch, worktree or agent work, and again whenever you go on after a stop or a wait, three Bash calls: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan"` (a plan marker this session left behind would refuse every launch), `mkdir -p "${CLAUDE_PROJECT_DIR}/.runs/.markers"`, then `touch "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"`. Repeating them is harmless. If one fails or is refused, stop and say so, with the exact command for the user to run: a run does not start without its gate.
- **Every end of the run clears it first**: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"`, then the final status, in the same turn. That is every ticket `COMPLETE` (section 8); a stop that leaves no ticket to run, a needs-human `STOPPED` included (sections 1, 2 and 4); and `WAITING_PERMISSION` when the turn ends on it (section 7).
- **A refused clear is reported, never silent.** This skill's `allowed-tools` pre-approve the marker commands only in the turn that loaded it: a later turn (a run's end usually is one) asks for an approval, and a headless one is refused. If the clear is refused or not approved, still end, and put the exact command in the final status for the user to run: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"`. A refused rewrite on going on is the entry rule above.

## 1. Read the Stories

For each key, in order:

1. Find the context root: `context/INDEX.md`, else `docs/INDEX.md`. `{root}` is that folder, and `{context_root}` is its **absolute path in the user checkout**. Launch slots carry that path because a work clone's worktree has no `context/`. Read `layout`, `board`, and `default_branch` from `{root}/INDEX.md` and `{root}/.ai-native.yml`.
2. The ticket is `{root}/features/<feature>/tickets/<KEY>/` on `layout: features`, else `{root}/planning/tickets/<KEY>/`. Read its `INDEX.md`, and `plan.md` if there is one. When `board` is not markdown, read the ticket through the tracker; if it cannot be read, stop and name what is missing.
3. Stop for a ticket that is a decision (a `/10x:wayfinder` map entry) rather than a Story, or is already `done`. Refuse a ticket whose `blocked_by` names an open ticket that is not an earlier key of this run, and name the blocker. A stop here that leaves no ticket to run ends the run: clear the marker first (section 0).
4. Read the PRD section its `From PRD` field names, and the `Testing / seams` the ticket's Seam(s) point at. Name the seams.
5. Restate in one line what each Story delivers. Standalone, this is where you say the titles back (section 0).

**Freeze the contract** per ticket: the Scope (in and out) and the acceptance criteria, copied verbatim from the ticket, plus the Seam(s), `Touches`, and what `plan.md` fixes. You paste this text into every launch, because reviewers read commits and `context/` may be uncommitted or excluded.

**Focused checks** per ticket: the commands `plan.md` or the ticket name (its test matrix, its seams), else the repo's documented test command (`CLAUDE.md`, `CLAUDE.10x.md`, the CI workflow), plus its typecheck and lint when it has them. Name the production composition root if the ticket changes one, else `none`.

An acceptance criterion marked "needs user-path verification" never gates anything. Keep a list of them for the summary; the builder's `User-path ACs` join it.

## 2. Preflight, once per run

1. `repo` is `git rev-parse --show-toplevel`, the user checkout. Record `base_sha` as `git rev-parse HEAD` there (preloaded: the launch slots' base), the **base branch** as `git branch --show-current` (the branch the stories merge back to, for every key of the run; `default_branch` when it prints nothing), and the dirty files from `git status --short`, without changing them. Each story branches from `base_sha`, so the committed ticket files are in its worktree.
2. The run id is `<yyyy-mm-dd>-<KEY>`; with several keys, join them with `_`. The run folder is `{repo}/.runs/<run-id>/` (`mkdir -p` it). Keep `.runs/` local: if `git check-ignore -q .runs` fails, append `.runs/` to the file `git rev-parse --git-path info/exclude` prints (in a linked worktree or a submodule it is not `.git/info/exclude`). Preloaded: skip this step. The run folder is the one the launch slots name; do not create it and do not edit `info/exclude`.
3. Per story, from `repo`, create the branch and worktree (preloaded: skip this step and use the launch slots' branch and worktree; `story/<KEY>` below then means that branch): `git worktree add -b story/<KEY> <repo>.worktrees/<run-id>/<KEY> <base_sha>`. Do not use Claude Code's automatic worktree isolation: it branches from the default branch. If the branch or the folder already exists, stop that ticket as a Permission item and name it; do not reset or remove it. When that leaves no ticket to run, clear the marker first (section 0).
4. Start `events.log` (section 8; preloaded, the story log).

**Several keys.** Read every ticket first. A key blocked by an earlier key of this run starts after that story is accepted, and its worktree branches from that story's accepted head, which is also its `base_sha`. Independent keys run in the order given, one after another, or as one small wave: each stage's launches for all of them go out in one message, and each story keeps its own worktree, rounds and log lines. A stopped ticket does not stop an independent key. A key blocked by a stopped one does not start.

## 3. The story loop

Round 0 is the build: the builder, any relaunch of it, and every remediation before the first review. Round N, from 1, is one launch of the three reviewers and the remediation after it. The budget is 6 **review** rounds per Story, so the last review round is round 6. Round 0 does not count toward it: the Infrastructure limit (2 safe retries of a step) and the No-progress limit (2 remediations per key) bound it instead (section 4).

1. **Build (round 0).** Launch `10x:builder` in the foreground with the builder slots, then route every part of its return:
   - **Head.** Prove it is a new commit on the story branch, each from `repo` with `git -C <worktree>`: `rev-parse --verify <head>^{commit}` succeeds; `<head>` is not `base_sha`; `merge-base --is-ancestor <base_sha> <head>` exits 0; and `rev-parse refs/heads/story/<KEY>` prints `<head>`. A head that passes all four is a usable commit, and the bullets below route the rest of the return. A `Blocked` line beside a usable commit is not a relaunch: your own check rerun (step 2) decides.
   - **No usable commit** (`Head: none`, or a head that fails a check above). It is a builder relaunch, never a remediation: the remediator fixes built work and does not build criteria. Route it in this order, and take the first route that applies:
     1. Before any relaunch, check each `Needs-human` item, and a `Blocked` line marked `refused:` (a permission denied, a tool use refused by the harness or a hook, an undeclared write), against the five human-only classes (section 4). One that fits stops the ticket with the question; nothing is relaunched. A refusal that needs an approval is the Permission class: `WAITING_PERMISSION`, naming the exact approval (section 7). A `failed:` block (a tool or check failure) goes on to route 2 or 3 as an infrastructure retry.
     2. After 2 relaunches, stop the ticket: as No progress when the same `builder|<item title>` came back each time, else as Infrastructure.
     3. Otherwise launch a fresh `10x:builder` with the same slots, plus `Relaunch reason:` and `Answers:`. The reason is `blocked` when `Blocked` is not `none` (a failure, or a refusal that fits no class: quote it), else `bad-head` when it returned a SHA that failed a head check (name the check), else `no-commit`. `Answers:` holds your ruling on each `Needs-human` item, under its `F<n>` with the key `builder|<item title>`, restated by your reading of the frozen contract; or `none`. Log `builder relaunch reason=<no-commit|bad-head|blocked> answers=<F1,F2|none>`. The relaunch works in the same worktree, which may hold the earlier launch's commits and uncommitted work; its relaunch rule says what to keep.
     Each relaunch is one safe retry under the Infrastructure limit, whatever its reason, and counts toward No progress for each `builder|` item it answers (section 4).
   - **Needs-human**, with a usable commit. Triage each item as in section 4. A fixable one goes to the round-0 remediator under an `F<n>` with the key `builder|<item title>`, restated by your reading of the frozen contract.
   - **User-path ACs.** Add each to the user-path list for the summary. They are not `needs-human`, never stop the loop and never gate. A user-path AC the builder put under `Needs-human` is moved here, not routed as a stop.
   - **Production path.** When `Composition root` is not `none` and `git -C <worktree> diff --name-only <base_sha> <head> -- <composition root>` prints anything, production composition changed: `Production path` must name a test, `file:line` at `head`, that goes through the real factory or handler at that root. Read it with `git show <head>:<file>`. A missing, `none`, or inner-adapter-only answer is a fixable item for the remediator before review, not a review finding, with the key `production-path|<composition root>`.
   If the build left any fixable item, launch one `10x:remediator` with them (round 0) and check its return (below). Then repeat the production-path check on its head, reading the test the builder named or the regression test the remediator named for that item: if it is still missing, it is the same item, and you launch the remediator again before review. A round-0 remediation counts toward the 2 remediations of the No-progress class like any other. Continue at step 2 from the last head.
2. **Rerun the checks yourself.** Run each focused check in the worktree: as your working directory, or with the tool's path flag or an absolute path (`git -C <worktree>` for git), never with `cd` chained before it. Your result counts; the agent's report does not. A failing check is an item for triage, including one that already failed on `base_sha`.
3. **Review (round N).** Launch the three reviewers in one message, in the foreground, so they run in parallel. Round 1 sends `base_sha...head`, the full diff. From round 2 it is the scoped re-review (below).
4. **Triage** every failed check and every finding (section 4). Triage also the items still open from the last remediation (not fixed, or fixable `needs-human`; below): each one you do not reject or close as flaky goes to the next remediator with this round's items. Give each distinct finding, each failed check, and each declined-to-judge item an id `F1`, `F2`, … that stays with it across rounds. Ids from the build (step 1) keep counting.
5. **Decide.**
   - A human-only item: stop the ticket (section 4).
   - A fixable item open after round 6, the sixth review round: that is the budget class, stop.
   - Any other fixable item open: launch one `10x:remediator` with all of them, each under its `F<n>`. Check its return (below), rerun the checks yourself (step 2), and start round N+1 at step 3.
   - Otherwise it is green (section 5).

**Check a remediator's return**, in round 0 and in every later round. Compare heads first: compare its `Head` with the `Current head` you launched it on, and when they differ, run the step-1 head checks on it with `Current head` in place of `base_sha`.

- **A usable new head** (a new head that passes the head checks): accept it. The new head is the story's head, whatever the item lines say, and you route its item lines below. A `Blocked` line beside it is not a retry: read its text as a failing check, which your own check rerun (step 2) decides, and which becomes a fixable item with the key `check|<command>` for the next remediation.

With no usable new head, first route a `Blocked` line that is not `none`: check a `refused:` block against the five human-only classes (section 4), exactly as in step 1, route 1, and stop the ticket when one fits (a refusal that needs an approval is Permission: `WAITING_PERMISSION`, naming the exact approval, section 7). A `failed:` block, or a refusal that fits no class, is one infrastructure retry: log `remediator retry reason=blocked`, then relaunch the remediator with the same items and `Current head` under its own `launch 10x:remediator` line. Otherwise:

- **The same head, every item `needs-human` or not fixed** (it could not reproduce the item and says what it tried): accept it, with no head-advance check.
- **The same head while it marks any item `fixed`**: one infrastructure retry. Log `remediator retry reason=same-head-fixed`, then relaunch the remediator with the same items under its own `launch 10x:remediator` line.
- **A new head that fails a head check**: one infrastructure retry. Log `remediator retry reason=bad-head`, then relaunch it with the same items and `Current head` under its own `launch 10x:remediator` line.

A remediator retry is an infrastructure retry, not a remediation: it does not count toward No progress. After 2 retries of the same remediation, stop the ticket as Infrastructure.

Then route each item line of an accepted return, at either head:

- **`fixed`**: closed for now. The reviewers confirm it in the next review round (ADDRESSED or NOT ADDRESSED), and the step-1 recheck confirms a `production-path|` item.
- **not fixed**: check the finding against the code again yourself, with the remediator's reason. When the finding itself is wrong (its trigger does not reproduce when you run or trace it, or the test it wants cut breaks no Test rule), reject it (section 4): it is closed, and this remediation does not count toward No progress for it. That the remediator failed, or could not prove a cut safe, does not make a finding wrong. Only a reviewer's finding or a declined-to-judge item can be rejected here, never a `check|`, `builder|` or `production-path|` item. A `check|` item can close as flaky instead (below). Otherwise the item stays open under its `F<n>` and its key, whatever its source (a finding, `builder|`, `check|` or `production-path|`), and this remediation counts toward No progress for it (section 4). It goes into the next remediation's `Items` with what the remediator tried. It is not dropped, and it does not wait for a reviewer to raise it again. The next remediation is the round-N remediation after the next review, except for a `production-path|` item, which goes back to the remediator before review (step 1).
- **`needs-human`**, and each item under `Needs-human` (section 4). Each keeps the `F<n>` and key it already has. A human-only one stops the ticket. A fixable one is open, like a not-fixed item, and goes into the next remediation.

**A flaky check.** One passing rerun does not close a `check|` item returned not fixed. Rerun its command yourself 3 times in a row, at the accepted head. It closes as flaky only when all 3 runs pass, the output of the failure that opened it names the test or file that failed, and the change (`git -C <worktree> diff --name-only <base_sha> <head>`) touches neither that test or file nor any code it runs. Then log `flaky`, list it under the follow-ups with that output, and do not count this remediation toward No progress for it. It is neither fixed nor rejected. Otherwise it stays open, and the next remediation also gets the rerun counts and each failing output. A check closes as flaky once per ticket: when it fails again, it is open under the same `F<n>` and key, this remediation counts after all, and only a fix closes it.

Then continue. After a round-0 remediation, at either head: the step-1 production-path recheck, then step 2. After a round-N remediation at a new head: step 2, then round N+1 on the new head. After a round-N remediation at the same head there is nothing to re-review: decide again at step 5 instead of starting a round.

Show the status block after every agent returns (section 7). A returned agent never ends your turn.

### Launch prompts

Slots only. Paths are absolute. If you cannot fill a slot, say so and stop; do not leave it for the agent to guess.

**Builder**
```
Story: <KEY> <title>
Worktree: <worktree>
User checkout: <repo>
Context root: <context_root>
Story branch: story/<KEY>
Base: <base_sha>
Ticket: <context_root>/<path to the ticket folder>   PRD: <context_root>/<path to the PRD> § <section>
Frozen contract: <scope and acceptance criteria, verbatim>
Out of scope: <the ticket's out-of-scope list>
Focused checks: <commands, in order>
Composition root: <path or none>
Relaunch reason: <relaunch only: no-commit | bad-head: <the failed head check> | blocked: <the Blocked text>>
Answers: <relaunch only: F<n>, the earlier builder's needs-human item, your ruling by the frozen contract; or none>
```

**Reviewers**, all three, round 1
```
Base: <base_sha>
Head: <head_sha>
Working tree at head: no (read through git show and git grep)
Story: <KEY> <title>. What the change is for: <one line>
Spec source: <ticket path>
Frozen contract: <scope and acceptance criteria, verbatim; what the ticket marks intentional>
Check evidence: <each focused check, pass or fail, from your own run>
Composition root: <path or none>
```
The reviewers run in the user checkout, which is not at `head`. Write `no` exactly as shown, every round, and do not give them the worktree path: they read the commit with `git show` and `git grep`.

**Reviewers, round 2 and later.** The same slots, with `Round: N` added and two changes: `Base` is the head the reviewers saw last round, and `Head` is the new head. Add:
```
Earlier findings: <this reviewer's own findings from last round, each as F<n> with its text and its triage class>
Rejected findings: <every finding you rejected and every declined-to-judge item you ruled not a defect or out of scope, any axis: F<n>, the item, your reason>
Fix commits: <the commits of base..head, for the conventions reviewer>
```
The reviewers mark each earlier finding ADDRESSED or NOT ADDRESSED and review only the fix diff. Write `Rejected findings: none` when there are none.

**Remediator**
```
Mode: story
Worktree: <worktree>
User checkout: <repo>
Context root: <context_root>
Story branch: story/<KEY>
Base: <base_sha>
Current head: <head_sha>
Ticket: <context_root>/<path to the ticket folder>   PRD: <context_root>/<path to the PRD> § <section>
Frozen contract: <scope and acceptance criteria, verbatim>
Out of scope: <the ticket's out-of-scope list>
Focused checks: <commands, in order>
Composition root: <path or none>
Items:
F<n>: <source (finding, failing check, declined-to-judge item, builder or remediator needs-human, production path); where; the trigger or failing output; your reading, if it differs from the finding>
```
The remediator returns one result per `F<n>`, under the same id.

## 4. Triage

Judge each item against the frozen contract. Put every failed check and every finding in exactly one class.

- **Fixable.** It can be resolved inside the frozen contract with allowed writes: failing checks (including failures already on the base), every in-scope **blocking** finding (a `/10x:tdd` Test-rule finding included: cutting or merging a test changes no acceptance criterion), a declined-to-judge item you settle in favour of a defect, a builder or remediator `needs-human` item that fits no human-only class, and a missing production-path test (section 3, step 1). Send it to the remediator, except a builder `needs-human` item from a build with no usable commit: that goes back to the builder relaunch as an answer (section 3, step 1). A builder or remediator `Blocked` line with no usable new commit is not an item: a `refused:` block is checked against the human-only classes, and a `failed:` block is an infrastructure retry of that step (section 3).
- **Out of scope.** Real, but outside the frozen contract. Record it for the summary. Do not fix it. Not a stop.
- **Follow-up or nit.** Record only. A pre-existing finding never gates and goes to the follow-ups. A criterion that "needs user-path verification" goes on the user-path list and never gates.
- **Rejected.** The reviewer is wrong, or a declined-to-judge item is not a defect. Say why in one line, in `events.log` and in the next round's `Rejected findings`, so the reviewers do not raise it again.
- **Human-only.** Only these five stop a ticket:
  1. **Contract.** The fix needs a change to a frozen acceptance criterion, the PRD, or a product decision, or two criteria contradict.
  2. **Permission.** The fix needs an undeclared write, push, live mutation, process termination, or a protected resource.
  3. **No progress.** The same gating finding comes back after 2 remediations, or the blocking count does not drop for 2 rounds in a row. An item a remediator leaves not fixed, at the same head or a new one, counts as coming back unless you reject it or close it as flaky (section 3). The finding's key is the reviewer's axis, path and title; for an item no reviewer raised it is `builder|<item title>`, `production-path|<composition root>` or `check|<command>`. An item keeps the key it was first given, even when a remediator later returns it as `needs-human`. Every remediation counts, round 0 included, and so does each builder relaunch for a `builder|` item. Only a gating finding counts: a blocking finding, or another you triaged in scope as fixable and sent to the remediator. A nit, follow-up, pre-existing or out-of-scope finding never counts, even when it comes back under `Earlier findings` as NOT ADDRESSED.
  4. **Budget.** Round 6, the sixth review round, ends with a fixable item open. Round 0 does not count: the Infrastructure and No-progress limits bound it.
  5. **Infrastructure.** The same step still fails after 2 documented safe retries.

You own triage, so do the work: read the code a finding points at, and run its trigger when you can, before you send it on or reject it. A reviewer can be wrong, and a disagreement between a reviewer and the builder is not a stop. Rule on every declined-to-judge item.

When a builder or a remediation returns `needs-human`, check each item against the five classes. If one fits, stop the ticket with the question. If none fits, it is fixable: send it on under its `F<n>` and key, restated by your reading of the contract, to the remediator, or, from a builder that returned no usable commit, back to the builder relaunch as an answer (section 3, step 1). Do not ask the user. "Needs user-path verification" is never `needs-human`: it goes on the user-path list and the loop goes on.

A stop is `STOPPED` with the exact question and the next human action. Close the worktree if it is clean (section 6), leave the branch, and record the stop in `events.log` and `summary.txt` (preloaded, the story log only). When no other ticket is left to run, the stop ends the run: clear the marker first (section 0).

## 5. Green

A ticket is green when, on its final head:

- every focused check passes, **rerun by you**. If the repo's full test command is wider than the focused checks and `CLAUDE.md` or the CI workflow names it, it also passes once; a failure there is a fixable item and the loop continues; and
- no gating finding is left: every blocking finding is ADDRESSED, rejected, or out of scope, no check fails or is still open as not fixed (section 3, a flaky check), and every declined-to-judge item has your ruling.

Nothing else gates. Follow-ups, nits, pre-existing findings, and user-path criteria never do. Record fixture-green and user-path-green separately, and never describe a user-path criterion as verified.

When it is green:

1. Preloaded: skip this step; the program-lead owns the ticket `status` and its status row. Otherwise, set the ticket `status: in_review` and `base: <base branch>` (section 2) in its front matter, and its row in the folder INDEX status table (the feature INDEX on `layout: features`; none on `flat`). Do not set `done`: `/10x:close-merged` does, once the story is in that base branch. If `{root}` is tracked in the worktree, edit it there and commit on the story branch under the repo's commit rules; otherwise edit the file at `{context_root}`. After a status commit, append a `status commit` line to `events.log` with its full SHA, then rerun every focused check on that head yourself and log a `checks` line. A failure is a fixable item: the ticket is no longer green, and the loop continues at section 3, step 5.
2. Close the story worktree (section 6).
3. Add the ticket to `summary.txt` (section 8). Preloaded: skip this; you return it to the program-lead instead.

There is no separate final review: the reviewers already covered the whole change.

## 6. Worktree close

A new worktree is cheap. Close each one when this run is done with it: after the story is accepted, or after it stops. You do this; the agents never do. Remove only a path this run created; a preloaded story-lead's worktree came from its launch slots, so leave it. Leave the branch. Do not `rm -rf` a directory, and do not remove the user checkout.

From `repo`, not from inside the worktree:

1. If `git -C <path> status --porcelain` prints anything, leave the worktree and name the path in the summary.
2. If it prints nothing, run `git worktree remove --force <path>`.
3. Append a `worktree removed` line to `events.log`.

## 7. Status

After every agent returns, continue or show:

```text
RUNNING | WAITING_PERMISSION | STOPPED | COMPLETE
on: <story or gate>
next: <specific action>
```

`WAITING_PERMISSION` is only for the Permission class: name the exact approval. When the turn ends on it, clear the marker first (section 0), and write it again when you go on. Do not offer the user a choice between continuing and fixing. Fix, then continue.

## 8. Run record

Everything lives under `{repo}/.runs/<run-id>/`. Preloaded, you write only the story log the launch slots name, under the run folder they name: the same lines below except `run start` and `run end`, and no `summary.txt` (section 0). Append to `events.log` with Bash, one line per event, when the event happens, in two calls:

1. Get the time with its own Bash call: `date -u +%Y-%m-%dT%H:%M:%SZ`.
2. Append the line with that output: `echo "<the time date printed> <line>" >> <log>`, where `<log>` is `<run folder>/events.log` (preloaded, the story log path).

Do not put `$(...)` or backticks inside the `echo`: a headless session blocks command substitution. Never type a time yourself; every time comes from a `date` call. Use full SHAs.

```text
run start keys=<KEYS> base=<sha> run=<run-id>
<KEY> worktree <path> branch story/<KEY>
<KEY> launch 10x:builder round=0
<KEY> builder head=<sha> needs-human=<n> user-path=<n> production-path=<ok|missing|not-needed>
<KEY> builder relaunch reason=<no-commit|bad-head|blocked> answers=<F1,F2|none>
<KEY> checks pass|fail head=<sha>
<KEY> launch 10x:correctness-reviewer round=<N> base=<sha> head=<sha>
<KEY> launch 10x:spec-reviewer round=<N> base=<sha> head=<sha>
<KEY> launch 10x:conventions-reviewer round=<N> base=<sha> head=<sha>
<KEY> triage round=<N> fixable=<n> rejected=<n> out-of-scope=<n> follow-up=<n> user-path=<n>
<KEY> reject F<n> <one-line reason>
<KEY> flaky F<n> head=<sha> <the test or file that failed, and why it is outside the change>
<KEY> launch 10x:remediator round=<N> items=F1,F2
<KEY> remediator head=<sha> unchanged=<yes|no>
<KEY> remediator retry reason=<same-head-fixed|bad-head|blocked>
<KEY> green round=<N> head=<sha>
<KEY> status commit head=<sha>
<KEY> stopped class=<contract|permission|no-progress|budget|infrastructure> <the question>
<KEY> worktree removed <path>
run end
```

Write `launch 10x:builder` once, when you launch the first builder, and a `builder head=` line only for a return that passes the head checks. A return with no usable commit gets a `builder relaunch` line instead, and the relaunch gets no further `launch` line. A remediator infrastructure retry gets a `remediator retry reason=` line, then its own `launch 10x:remediator` line with the same round and items. A round-0 remediation is `launch 10x:remediator round=0`.

`summary.txt` holds, per ticket: COMPLETE or STOPPED, the branch and head SHA, the rounds, the findings fixed, the rejected findings with their reasons, the follow-ups and out-of-scope items, each check and its result, any `needs-human` item, and **For you to check**: each user-path criterion, quoted, with what to check. Show the same in chat. Preloaded: write no `summary.txt` and show nothing in chat; return the same content to the program-lead instead.

Standalone, clear the marker (section 0) before the final status, on `COMPLETE` and on `STOPPED` alike. End with `COMPLETE` or `STOPPED`, the branch and head SHA per ticket, and the next step: open a PR or merge, `/10x:review <branch>` if the user wants another read, and that after the merge the ticket closes and its story branch is removed: the next session in this repo does it on its own. When the user then asks this session to merge, run `/10x:close-merged` right after the merge. Preloaded: return `COMPLETE` or `STOPPED`, the branch and head SHA to the program-lead instead, and name no next step; the program-lead owns the PR and the merge.

## Hard nos

- No stop and no question for a fixable item. No `COMPLETE` while a fixable item is open.
- Standalone, no end of the run with the lead marker still in place. Preloaded, no marker written or cleared. Never another session's.
- No edit of product code or tests by this session.
- No user-checkout switch, `git stash`, push, PR, promotion of feature decisions, or external tracker transition unless the user asks for it in this request.
- No agent removes a worktree. This session closes only the worktrees this run created.
- No undeclared external or live mutation, no process termination, no silent stop after an agent returns.
