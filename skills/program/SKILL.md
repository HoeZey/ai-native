---
name: program
description: >-
  Long, multi-story build under one frozen manifest. `/10x:program plan`
  fills the manifest from a feature's tickets, writes
  .runs/<run-id>/manifest.md, and stops: no branch, no worktree, no agent.
  `/10x:program run <manifest>` runs it: your session is the program-lead, which
  launches a story-lead per story, a fresh integrator per wave, the
  program-branch remediator and a review-lead for the final three-axis review,
  and never runs a story loop or edits code. Run it on opus. Use when the user says /10x:program,
  program plan, program run, many stories, long-running, or overnight.
  Start `run` only when the user asks for the run: a finished plan is not that.
argument-hint: plan [feature] | run <manifest-path>
allowed-tools:
  - Skill(10x:program-plan)
  - Read(/${CLAUDE_SKILL_DIR}/scoreboard-template.md)
  - Bash(mkdir -p "/*/.runs/.markers")
  - Bash(touch "/*/.runs/.markers/*.lead")
  - Bash(rm -f "/*/.runs/.markers/*.lead")
  - Bash(rm -f "/*/.runs/.markers/*.plan")
---

# Program

Many already-sliced Stories under one frozen manifest. The manifest is the
only run contract. Do not read ~/.claude/plans/ or write any other plan.

## Modes

| Invocation | Mode |
|---|---|
| `/10x:program plan [feature]` | Plan. Your first action is to call the Skill tool with skill `10x:program-plan` and args set to the feature slug (empty when none was given). Do nothing before it. Follow what it returns, then stop. |
| `/10x:program run <manifest-path>` | Run. Everything under "Run" below. Execute only that file. Text after the path is the user's answers to parked stories (section 8). |

With any other argument, show this table and stop.

## References

- [manifest-template.md](../program-plan/manifest-template.md): the manifest the plan step fills. It sits with `program-plan`, the only skill that reads it.
- [scoreboard-template.md](scoreboard-template.md): the scoreboard you copy at preflight. Read it from `${CLAUDE_SKILL_DIR}/scoreboard-template.md`, in the first turn of the run; this skill's frontmatter pre-approves that one read.

## Run

You are the **program-lead**: your own session, so you pick its model. Opus is recommended (`/model opus`), because triage, parking and the final review are judgment calls. Every other agent declares its model in its definition.

```
program-lead (this session)
├─ 10x:story-lead ×N   one per story, in parallel within a wave; preloads the implement skill
│   ├─ 10x:builder
│   ├─ 10x:correctness-reviewer, 10x:spec-reviewer, 10x:conventions-reviewer (each round)
│   └─ 10x:remediator (story mode)
├─ 10x:integrator      fresh for each wave; merges and measures, fixes nothing
├─ 10x:remediator      program mode: integration and smoke failures
└─ 10x:review-lead     once, after the last wave: the final program review
    ├─ 10x:correctness-reviewer, 10x:spec-reviewer, 10x:conventions-reviewer (each round)
    └─ 10x:remediator (program mode, the final review's fixes)
```

**You** launch everything in the top level of that tree, and nothing else. You own the manifest (read only), `scoreboard.md` (you are its only writer), `events.log`, the field guide and `summary.txt`. You create the story and program branches and worktrees from one unchanging program head, and you close them. You run smoke, rerun every check yourself, rule on every declined-to-judge item of a wave, and park a story that needs a human. The review-lead rules on the final review's.

**You never run a story loop and never edit product code or tests.** You never launch a builder, never a reviewer, and never a remediator for a story or for the final review: the story-lead launches those for its story, and the review-lead for the final review. You write only under `.runs/<run-id>/` and the isolated smoke resources. A one-line fix is still the remediator's.

**Role text lives in the agent definitions.** A launch prompt carries slots only: SHAs, branch, paths, the frozen contract, the checks, the items. Fill every slot, with absolute paths. Do not restate how to build, review, integrate or fix.

**No automatic worktree isolation.** Do not use `isolation: worktree` or the EnterWorktree tool: they branch from the default branch. You create each worktree with `git worktree add` from a named SHA.

**The context root is in your checkout.** A work clone's worktrees have no `context/`, so every launch prompt carries `Context root:`, the absolute path of the context folder in the user checkout.

**Fix forward.** A fixable item is never a stop and never a question to the user.

**Quiet in chat.** The user follows the run in `scoreboard.md` and `events.log`, not in chat, and every word you write stays in your context until the run ends. Between tool calls, write nothing except one line per wave event: `wave <N> claimed: <ids>`, `wave <N> integrated: <short SHA>`, `park <KEY> <class>`. Do not announce plans, restate an agent's return, or narrate checks. A stop, a question or a permission request is still said in full.

### The lead marker

While this session's lead marker exists, the plugin's PreToolUse hook refuses your Edit, Write, MultiEdit and NotebookEdit outside `.runs/` and the context root. A Bash redirect or `tee` into a worktree file is held to the same paths. Appending to `info/exclude` and writing the isolated smoke resources outside the repo's worktrees pass: do both with Bash. It does not gate the agents you launch: it judges them by their own `agent_type`.

The marker is a file named for this session, by an absolute path in the session's project dir (the user checkout), so it is never made inside a story worktree: `${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead`. Both `${...}` in this text are already filled in with this session's values: copy the path into the commands below and run nothing to find it. Keep the double quotes around the path in every marker command: the project dir may hold a space, and `allowed-tools` pre-approves only the quoted form. Never touch another session's marker.

- **Entry.** In section 1, step 1, once the manifest path is valid, and again whenever you go on with the run after a stop, a wait or a compaction, three Bash calls: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.plan"` (a plan marker this session left behind would refuse every launch), `mkdir -p "${CLAUDE_PROJECT_DIR}/.runs/.markers"`, then `touch "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"`. Repeating them is harmless. If one fails or is refused, stop and say so, with the exact command for the user to run: a run does not start without its gate.
- **Every end of the run clears it first**: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"`, in the same turn as the final status. That is `COMPLETE`; `STOPPED`, a needs-human stop included; `WAITING_PERMISSION` when nothing else can run; a stop in preflight (section 1); and a manifest change that stops the run (section 2, step 1). Clear it, then show the final status.
- **A refused clear is reported, never silent.** This skill's `allowed-tools` pre-approve the marker commands only in the turn that loaded it: a later turn (a run's end usually is one) asks for an approval, and a headless one is refused. If the clear is refused or not approved, still end, and put the exact command in the final status for the user to run: `rm -f "${CLAUDE_PROJECT_DIR}/.runs/.markers/${CLAUDE_SESSION_ID}.lead"`. A refused rewrite on going on is the entry rule above.

### Run directory

```text
.runs/<run-id>/
  manifest.md      the frozen contract; execution never edits it
  scoreboard.md    authoritative state; you write it, nobody else
  events.log       audit history, one line per event, appended by you
  field-guide.md   1-3 line surprises of this run, injected into launch prompts via its path
  story-<KEY>.log  one per story, written only by that story's story-lead
  final-review.log the final review, written only by the review-lead
  summary.txt      written at the end
```

`<run-id>` and the run folder come from the manifest path (`.runs/<run-id>/manifest.md`). Keep `.runs/` local: if `git check-ignore -q .runs` fails, append `.runs/` to the file `git rev-parse --git-path info/exclude` prints. If that edit is refused, say so in the summary and go on.

### 1. Preflight, once

A run whose `scoreboard.md` already exists is a recovery (section 8), not a new preflight. Otherwise:

1. Take the manifest path from the arguments. It must be a file inside the repository (`git rev-parse --show-toplevel`, the user checkout). With none, show the Modes table and stop. Otherwise write the lead marker now (the lead marker, above).
2. Read it. Verify: its repository root is this checkout; the delivery-base SHA is a commit (`git cat-file -e <sha>^{commit}`); the blocker graph is acyclic and every blocker is a board row or `done`; every issue and PRD reference exists. Record its SHA-256 (`shasum -a 256`, else `sha256sum`). A mismatch stops before any launch: clear the marker, then name it.
3. Record the dirty files of the user checkout (`git status --short`) without changing them. Record the protected resources, the allowed writes and the permissions from the manifest. Do nothing it does not allow.
4. Find the context root: `context/INDEX.md`, else `docs/INDEX.md`. `{context_root}` is its absolute path in the user checkout.
5. If the program branch or the program worktree (the branch and the path from the manifest's Git section) already exists, clear the marker, then stop as a Permission item and name it. Do not reset or remove it.
6. Read the scoreboard template and write `.runs/<run-id>/scoreboard.md` from it, before you create anything in Git: `status: PLANNING`, `program_branch`, `program_worktree`, every manifest story as one row (`todo`, its wave), `manifest_sha256`, `delivery_base`, `round_budget`, `final_review_budget` (the manifest's number too), `started`. Write `field-guide.md` with a heading and one seeded line: "One command per Bash call, literal paths, plain ASCII: no `cd` chain, `$X`, `$(...)`, loops, or non-ASCII spaces, because a headless run cannot approve them. Run git elsewhere as `git -C <absolute path> <command>`; give other tools a path flag (`npm --prefix <path>`) or an absolute path. A reviewer reads from its current directory with plain git, as its definition says." Write `events.log`, then log `run start`.
7. Create the program branch and its worktree without switching the user checkout: `git worktree add -b <program branch> <program worktree> <delivery-base SHA>`. Set `program_head` and `status: RUNNING`, and log `preflight`. A crash between step 6 and here is recovered in section 8.

A mismatch in any of this stops before the first launch, with the marker cleared.

### 2. The wave loop

A wave is the dependency-ready stories, up to the manifest's maximum parallel stories. Story branches never merge each other. Parallelism comes only from `blocked_by`.

1. **Claim.** Recompute the manifest's SHA-256: a change stops the run (clear the marker first) until the user accepts the changed file, and the accepted hash goes in the scoreboard. A story is ready when its status is `todo` and every blocker is `integrated`. A parked story's dependants stay `todo`. Take the ready stories in board order, up to the cap. `parent` is the program head now (`git rev-parse refs/heads/<program branch>`). Every story `accepted` and not `integrated` (a resumed parked story) joins this wave's integration, whether or not a `todo` story is ready: with none ready, the wave is those accepted stories alone, so add the wave row and go straight to step 5. Go to the final review (section 6) only when nothing is ready, nothing is running, and no story is `accepted` and not `integrated`. Mark the claimed rows `running` and add the wave row.
2. **Create the worktrees**, from the user checkout, all from the same `parent`: `git worktree add -b <story branch> <story worktree> <parent>`, with the names the manifest's layout gives. If the branch or the folder exists, stop that story as a Permission item and name it.
3. **Launch the story-leads.** One `10x:story-lead` per claimed story, all in one message, in the foreground, so they run in parallel and you hold every return before you go on. Record each agent id the launch reports in the story's `agent` cell.
4. **Take each return** (section 3). `COMPLETE` with a head that passes the acceptance check: `accepted`. The acceptance check is the head checks `/10x:implement` uses, run from the user checkout with `git -C <story worktree>`: `rev-parse --verify <Head>^{commit}` succeeds; `<Head>` is not the story's `Base`; `merge-base --is-ancestor <Base> <Head>` exits 0; `rev-parse refs/heads/<story branch>` prints `<Head>`; and the story's focused checks pass when you rerun them yourself in the story worktree. A head that fails it is a fixable item: send the failure to the same story-lead with `SendMessage`, and accept only a head that then passes. `STOPPED`: `parked`, with its class (section 4). A story-lead that died or returned nothing usable is relaunched fresh (section 8). Record each story's rejected findings, follow-ups and user-path criteria for the summary.
5. **Integrate.** When every claimed story is `accepted` or `parked`, run section 5 for the accepted ones. A wave with none accepted launches no integrator: log that.
6. **Unlock.** When integration, the checks and smoke are green, mark the stories `integrated`, record the wave's program head, and close each story worktree of the wave (section 7). A parked story's worktree is closed too when it is clean. The user checkout is read-only to the run, so you set a ticket's `status: in_review` with `base: <the delivery-base branch>`, and its folder INDEX status row, only when the manifest's allowed writes name that write; otherwise leave them. Either way the ticket goes to `done` once the program branch has merged into the delivery base: `/10x:close-merged` reads the `integrated` rows of this scoreboard. Then claim the next wave.

A parked story does not stop the others. When the user answers one, resume it (section 8): once it is `accepted`, it joins the next wave's integration, which step 1 forms even when no `todo` story is ready.

### 3. Launch prompts

Slots only. Every path is absolute. If you cannot fill a slot, say so and stop: do not leave it for an agent to guess. Every prompt ends with three guard blocks: `Protected resources:` and `Allowed exact actions:` copied from the manifest, and `Field guide:` followed by the field guide's own lines (read `<run folder>/field-guide.md` before each launch). The agents read the prompt, not the file, so the lines must be in it.

**Story-lead**, one per story:
```
Launched by: /10x:program run
Manifest: <manifest path>
Run folder: <run folder>
Story log: <run folder>/story-<KEY>.log
Relaunch: no | crash
Story: <KEY> <title>
Story branch: <branch>
Worktree: <story worktree>
Base: <parent, full 40-character SHA>
User checkout: <repo>
Context root: <context_root>
Ticket: <context_root>/<path to the ticket folder>   PRD: <context_root>/<path to the PRD> § <section>
Satisfied blockers: <ids integrated into Base, or none>
Focused checks: <the manifest's commands for this story, in order>
Composition root: <the manifest's factory or handler, or none>
Review round budget: <the manifest's number>
Protected resources: <manifest>
Allowed exact actions: <manifest>
Field guide: <the lines of <run folder>/field-guide.md>
Answers: <only after a needs-human: the user's ruling under each F<n>>
```
A story-lead returns `Result`, `Head`, `Rounds`, `Checks`, `Fixed`, `Rejected findings`, `Follow-ups`, `User-path ACs`, `Needs-human`, `Stop`, `Story log`.

**Integrator**, one fresh per wave:
```
Wave: <N>
Worktree: <program worktree>
User checkout: <repo>
Context root: <context_root>
Program branch: <program branch>
Expected program head: <full SHA>
Wave parent: <the same SHA>
Commit rule: <the repository's rule, from CLAUDE.md or .claude/rules/>
Accepted stories, in board order:
<id> <title> <story branch> <accepted head> <the story's Base> <issue reference>
Frozen contracts: <each accepted story's scope and acceptance criteria, verbatim>
Integration checks: <the manifest's full integration commands and each accepted story's focused commands, in order>
Protected resources / Allowed exact actions / Field guide: <as above>
```

**Remediator, program mode**, for integration and smoke failures:
```
Mode: program
Worktree: <program worktree>
User checkout: <repo>
Context root: <context_root>
Manifest: <manifest path>
Program branch: <program branch>
Current head: <full SHA>
Reference: <the wave parent>
Frozen contracts: <the scope and criteria of every story the items touch, verbatim>
Integrator report: <the integrator's return for this wave, verbatim, or none>
Checks to rerun: <the integration commands in order, and the smoke command when an item is a smoke failure>
Items:
F<n>: <source (integration check, smoke path, review finding, declined-to-judge item); where; the failing output or trigger; your reading, if it differs>
Protected resources / Allowed exact actions / Field guide: <as above>
```
Give the items run-wide ids `F1`, `F2`, ... that stay with an item across rounds. Keep the next unused id: the review-lead's `Next F id` is that id. After every review-lead return, set your next unused id to its `Next F id`, which the `final-review` event logs: it numbered its own items from yours.

**Review-lead**, once, after the last wave integrates:
```
Launched by: /10x:program run
Manifest: <manifest path>
Run folder: <run folder>
Review log: <run folder>/final-review.log
Relaunch: no | crash
Program branch: <program branch>
Program worktree: <program worktree>
Delivery base: <the delivery-base SHA, full>
Head: <program head, full SHA>
User checkout: <repo>
Context root: <context_root>
Goal: <the manifest's goal, one line>
Spec source: <manifest path>, and each integrated story's ticket path
Frozen contracts: <every integrated story's scope and acceptance criteria, verbatim; what the tickets mark intentional>
Not integrated: <the parked or todo stories: their criteria are not missing>
Integration checks: <the manifest's full integration commands, in order>
Check evidence: <each integration check and each smoke path, pass or fail, from your own run at Head>
Composition root: <every factory or handler the manifest names, or none>
Review round budget: <the scoreboard's `final_review_budget`, the total: the manifest's number, or after a Budget stop the review rounds already used plus the rounds granted>
Rejected findings: <your earlier rulings on final-review items: F<n>, the item, your reason; or none>
Next F id: F<n>
Protected resources: <manifest>
Allowed exact actions: <manifest>
Field guide: <the lines of <run folder>/field-guide.md>
Answers: <only after a stop: the user's ruling under each F<n>>
```
A review-lead returns `Result`, `Head`, `Rounds`, `Checks`, `Fixed`, `Rejected findings`, `Follow-ups`, `User-path ACs`, `Needs-human`, `Stop`, `Next F id`, `Review log`. Its agent file defines the reviewer and remediator slots, the rounds and the triage of its findings.

### 4. Triage

Fix forward. Put every failed check, finding, smoke failure and conflict in exactly one class. A merge conflict never reaches the remediator: the integrator resolves those that fit the contracts, and each one it returns `Unresolved` is Contract.

- **Fixable.** Resolvable inside the frozen contracts with allowed writes: failing checks, including failures already on the base (tag the fix `pre-existing`); in-scope blocking findings; a declined-to-judge item you settle in favour of a defect; a smoke failure that breaks an acceptance criterion. Send it to the program-branch remediator. Never a stop, never a question.
- **Out of scope.** Real, but outside the frozen contracts. Record it. Do not fix it. Not a stop.
- **Follow-up or nit.** Record only. A pre-existing finding never gates and goes to the follow-ups. An acceptance criterion that needs user-path verification goes on the user-path list and never gates.
- **Rejected.** The reviewer is wrong, or a declined-to-judge item is not a defect. Say why in one line in `events.log`, and in the next round's `Rejected findings`.
- **Human-only.** Only these five:
  1. **Contract.** The fix needs a change to a frozen acceptance criterion, the PRD or a product decision, or two criteria contradict (an integrator `Unresolved` conflict is this).
  2. **Permission.** The fix needs an undeclared write, push, live mutation, process termination or protected resource.
  3. **No progress.** The same finding or failing check (its key: the reviewer's axis, path and title, or `check|<command>`, or the smoke path) comes back after 2 remediations, or the blocking count does not drop for 2 rounds in a row. An integration check a remediator leaves not fixed counts as coming back unless you close it as flaky (section 5, step 4).
  4. **Budget.** The manifest's review round budget is spent with a fixable item open. In the final review it is `final_review_budget`, and it counts the final review's own rounds.
  5. **Infrastructure.** The same step still fails after 2 documented safe retries.

You own triage. Read the code a finding points at, and run its trigger when you can, before you send it on or reject it. A reviewer can be wrong, and a disagreement between a reviewer and a remediator is not a stop. When a remediator returns `needs-human`, check each item against the five classes: one that fits stops that gate or parks that story; one that does not is fixable, restated by your reading of the contract. Rule on every declined-to-judge item. A story-lead's `STOPPED` is human-only by construction: park the story with the class it names.

**Parking.** A parked story keeps its branch and, when dirty, its worktree. Add a row to Stops with the class, the exact question and the next human action. Its dependants stay `todo`. The other stories go on.

### 5. Integration and smoke, once per wave

1. **Launch one fresh `10x:integrator`** for the wave's accepted stories. Never resume an earlier one. Record its agent id in the wave row.
2. **Check its return.** `Head` is what `refs/heads/<program branch>` prints; `git rev-list --count <wave parent>..<Head>` equals the number of stories it squashed; the program worktree is on the program branch with an empty `git status --porcelain`. An integrator that fails these, or returns `Blocked`, gets `git -C <program worktree> reset --hard <wave parent>` (the only reset you run) and a fresh integrator: one safe retry, and after 2, stop as Infrastructure. Each `Unresolved` story is parked as Contract.
3. **Rerun every integration check yourself**, from the program worktree at the new head (as your working directory, or with a path flag or an absolute path; `git -C <program worktree> <command>` for git; no `cd` chain, as the field guide says). Your result counts; the integrator's report does not. Every failure is fixable, including one that also fails on the wave parent.
4. **Remediate.** With any fixable item, launch one `10x:remediator` in program mode with all of them and the integrator's report. Check its return: `Head` is a commit that descends from `Current head`, the branch points at it, and the worktree is clean. Rerun the checks yourself. Repeat until green. A remediator retry is an infrastructure retry; a remediation counts toward No progress. Log each fix with its `pre-existing` tag.

   **A flaky check.** One passing rerun does not close an integration check returned `not fixed`, and the wave is not green while it is open. Rerun its command yourself 3 times in a row, at the accepted head. It closes as flaky only when all 3 runs pass, the output of the failure that opened it names the test or file that failed, and the change (`git -C <program worktree> diff --name-only <wave parent> <head>`) touches neither that test or file nor any code it runs. Then log `flaky`, list it under the follow-ups with that output, and do not count this remediation toward No progress for it. It is neither fixed nor rejected. Otherwise it stays open, and the next remediation also gets what the remediator tried, the rerun counts and each failing output. A check closes as flaky once per run: when it fails again, in this wave or a later one, it is open under its key, this remediation counts after all, and only a fix closes it.
5. **Smoke.** Run the manifest's required user-path smoke yourself, from the program worktree at the program head, using only the isolated resources it allows. It exercises every acceptance path those resources allow, including failure paths through fixtures, stubs or fault injection. A path left unexercised needs a stated reason: it needs an undeclared live permission, or the host cannot produce the case. A smoke failure that breaks an acceptance criterion is fixable: remediator with a regression test, then smoke that path again. Record fixture-green and user-path-green separately, and never describe a user-path criterion as verified.

### 6. The final program review

When no story is ready, none is running, and none is `accepted` and not `integrated` (section 2, step 1), the program head holds every integrated story. The program worktree stays until this review is green or stopped.

1. **Launch one `10x:review-lead`** in the foreground (section 3), and log it. Record its agent id and log path in the scoreboard. It runs the loop (its agent file): the three reviewers over `delivery base...program head` in round 1, scoped re-reviews of the fixes after, triage, the program-mode remediator, and a rerun of the integration checks after each remediation. You launch none of those.
2. **Check its head**, the acceptance check: `Head` is a commit; it descends from the head you launched it with (`merge-base --is-ancestor`); `rev-parse refs/heads/<program branch>` prints it; the program worktree's `status --porcelain` is empty. When it passes, set the scoreboard's `program_head` to that `Head`, for `COMPLETE` and `STOPPED` alike: a resume checks the program worktree against it. A head that fails is a fixable item: log `resume 10x:review-lead answers=head`, then `SendMessage` the failure to the same review-lead under your next unused `F<n>` (its last `Next F id`).
3. **`COMPLETE` with an accepted head:** rerun every integration check yourself, then run the smoke once (section 5, step 5), at that head. Record the result. A failing check or smoke goes back to the same review-lead: log `resume 10x:review-lead answers=checks` (or `smoke`), then `SendMessage` it, as a fixable item with its failing output under your next unused `F<n>` (its last `Next F id`); a smoke failure also carries the smoke command and the isolated resources it uses. It remediates, reruns the checks, has the fix reviewed, and returns a new head. Check that head (step 2) and rerun the checks and the smoke.
4. **`STOPPED`:** the run stops with the class it names, as a human-only stop (section 7). Record each of its `Needs-human` items in Stops.
5. **A review-lead that died** or returned nothing usable is relaunched fresh with every slot and `Relaunch: crash`. Two failed relaunches stop the run as Infrastructure. Before that stop, and before any other stop with no review-lead return, run the step-2 head check on the branch's current head (`rev-parse refs/heads/<program branch>`) against the scoreboard's `program_head`, the head you launched it with: it descends, the branch points at it, and the program worktree's `status --porcelain` is empty. A remediator may have committed before the review-lead died. When it passes, set `program_head` to that head; when it fails, keep `program_head` and name both SHAs in the stop.
6. **Green** is: the review-lead returned `COMPLETE` on an accepted head, the checks pass, rerun by you, and the smoke is explicit. Record all three axes' results before `COMPLETE`, and take its rejected findings, follow-ups and user-path criteria for the summary.

### 7. Completion, stops and worktrees

Clear the lead marker (the lead marker, above) before you show `COMPLETE`, `STOPPED`, or `WAITING_PERMISSION` as the end of the run. The user's answer starts the run again with `/10x:program run`, and section 1, step 1 writes the marker again.

- **COMPLETE** only when every manifest story is integrated, the full checks pass, the final review is green, no fixable item is open, and the user-path state is explicit.
- **STOPPED** only when no runnable work remains and parked stories, or a human-only final-review item (any of the five classes), need a decision. Name each question and the next human action: rerun `/10x:program run <manifest>` with the answers, which resumes from the scoreboard (section 8): parked stories go back to their story-leads, and final-review answers go to the review-lead.
- **WAITING_PERMISSION** is for the Permission class: name the exact approval. The other stories go on while they can. When none can, the run ends there, with the marker cleared.
- Compaction is not a stop. Recover from the artifacts (section 8) and go on. When the user returns, go on unless they pause or redirect.

Close a story worktree when its story no longer needs a checkout: after the wave integrates, or after it parks. At every terminal state close each run worktree whose porcelain status is empty, the program worktree included. From the user checkout, not from inside the worktree: if `git -C <path> status --porcelain` prints anything, leave it and name it; otherwise `git worktree remove --force <path>`, set that scoreboard cell (or `program_worktree`) to `removed`, and log it. Remove only a path this run created. Leave every branch: `/10x:close-merged` removes them after the merge. Do not `rm -rf`, and do not remove the user checkout.

`summary.txt` holds: elapsed time; the counts of events, stories, reviews and remediations; the rounds per story; the fixes tagged `pre-existing`; every check and its result; the follow-ups and out-of-scope items; each story's rejected findings with their reasons; each acceptance criterion that needs user-path verification, quoted, with what to check (under **For you to check**); the program head; the worktrees left in place; and the exact stop or next action. In chat, show only the terminal status, the **For you to check** list, the stop or next action, and the path of `summary.txt`. The rest stays in the file. The next step is yours to name, never to take: open a PR from the program branch, `/10x:review <program branch>` for another read, and that after the merge into the delivery base the tickets close and the run's story branches, program branch and leftover worktrees are removed: the next session in this repo does it on its own. Do not push, merge, or promote a decision. When the user then asks this session to merge, run `/10x:close-merged` right after the merge. Program completion is not merge evidence for a feature.

After every agent returns, continue or show:

```text
RUNNING | WAITING_PERMISSION | STOPPED | COMPLETE
on: <wave, story or gate>
next: <specific action>
```

Do not offer the user a choice between continuing and fixing. Fix, then continue. A returned agent never ends your turn.

### 8. State and recovery

`scoreboard.md` is authoritative. Per story row: id, status, wave, round, open findings, parent, head, worktree, agent, log, checks, fixture, user-path, next. The final review has its own fields in the header: `final_review_agent` (the review-lead's agent id, which `SendMessage` resumes), `final_review_log`, `final_review_round` and `final_review_budget` (the total review-round budget of the final review). Update it after every event that changes it, and set `updated`. `events.log` is audit history: append one line per event, in two Bash calls: get the time with `date -u +%Y-%m-%dT%H:%M:%SZ`, then `echo "<that time> <line>" >> <run folder>/events.log`. Never put `$(...)` or backticks in the `echo`, and never type a time yourself. Use full SHAs.

```text
run start run=<run-id> manifest=<path> sha256=<hash> base=<sha>
preflight ok program_branch=<branch> program_worktree=<path>
claim wave=<N> stories=<ids> parent=<sha>
worktree <KEY> <path> branch <branch>
launch 10x:story-lead <KEY> relaunch=<no|crash> base=<sha>
story-lead <KEY> result=<COMPLETE|STOPPED> head=<sha> rounds=<n> log=<path>
accept <KEY> head=<sha>
park <KEY> class=<contract|permission|no-progress|budget|infrastructure> <the question>
resume 10x:story-lead <KEY> answers=<F1,F2>
launch 10x:integrator wave=<N> parent=<sha> stories=<ids>
integrator wave=<N> head=<sha> squashed=<ids> unresolved=<ids|none>
checks wave=<N> pass|fail head=<sha>
launch 10x:remediator mode=program head=<sha> items=F1,F2
remediator mode=program head=<sha> fixed=<n> pre-existing=<ids|none>
smoke wave=<N> pass|fail head=<sha> <paths exercised, and each unexercised path with its reason>
gate wave=<N> integration=green program_head=<sha>
launch 10x:review-lead relaunch=<no|crash> head=<sha> log=<path>
final-review result=<COMPLETE|STOPPED> head=<sha> rounds=<n> next=F<n> log=<path>
checks final pass|fail head=<sha>
smoke final pass|fail head=<sha> <paths exercised, and each unexercised path with its reason>
resume 10x:review-lead answers=<F1,F2|smoke|checks|head>
reject F<n> <one-line reason>
flaky F<n> head=<sha> <the test or file that failed, and why it is outside the change>
worktree removed <path>
stopped class=<class> <the question>
run end status=<COMPLETE|STOPPED>
```

**After compaction, a crash, or a new session** on the same run: touch the lead marker again (the lead marker, above), then read `manifest.md` (recompute its SHA-256), `scoreboard.md`, Git, `field-guide.md` and the last lines of `events.log`. Reconcile each active row against Git (`rev-parse refs/heads/<branch>`, the worktree's `git status`, the story log) before you launch anything. Do not infer state from conversation memory. A `removed` worktree is gone: add a new one only when that story or the program still needs one. Then:

- A final review in flight (`final_review_agent` set, and no `final-review` event after the last `launch 10x:review-lead` or `resume 10x:review-lead` event): the review-lead died or cannot be reached with `SendMessage`. Relaunch it fresh with every slot and `Relaunch: crash`, and the same `Answers` when that last event was a `resume` with answers. It reads `final-review.log` and the program worktree and goes on. Two failed relaunches stop the run as Infrastructure, as section 6, step 5 says, after its head check.
- A story `running` with no live agent (or an agent you cannot reach with `SendMessage`): relaunch a fresh `10x:story-lead` with the same slots and `Relaunch: crash`. It reads its story log and the worktree and goes on. Two failed relaunches stop the story as Infrastructure.
- A parked story the user has answered: first give it a worktree again. Its worktree was closed at parking when it was clean, and its branch was kept, so when the `worktree` cell is `removed` or the path is gone, add it back from the existing branch, from the user checkout: `git worktree add <story worktree> <story branch>` (no `-b`: the branch exists). Check that `git -C <story worktree> rev-parse HEAD` prints the row's `head`; if it prints another SHA, do not reset anything: stop as a Permission item and name both SHAs. Otherwise write the path in the `worktree` cell, set the row `running`, and log `worktree`. Then `SendMessage` the story-lead's agent with `Answers:` and `Worktree: <story worktree>`. If it cannot be reached, relaunch fresh with every story-lead slot, `Answers:` and `Relaunch: crash`. Log `resume`. Take its return as section 2, step 4 does; an `accepted` story joins the next wave's integration (section 2, step 1).
- A run that ended `STOPPED`, when the user answers: they run `/10x:program run <manifest>` again, in this session or a new one, with their answers after the path or in the next message. The scoreboard exists, so section 1 sends it here. Set `status: RUNNING`. When `program_worktree` is `removed` or the path is gone, add it back from the existing program branch: `git worktree add <program worktree> <program branch>` (no `-b`), and check that `git -C <program worktree> rev-parse HEAD` prints the scoreboard's `program_head`; if it prints another SHA, do not reset anything: stop as a Permission item and name both SHAs. Otherwise write the path in `program_worktree` and log `worktree`. Then:
  - **Parked stories.** Resume each answered story as above, then go on from section 2, step 1. A story whose question is still open stays `parked`.
  - **A final-review stop** (any of the five classes). Log `resume 10x:review-lead answers=<their F ids>`, then `SendMessage` the review-lead's agent from `final_review_agent` with `Answers`, under their `F<n>`: for No progress a hint or a ruling on the repeating item, for Infrastructure the news that the environment is fixed, for Budget the new total review-round budget, never the increment (set `final_review_budget` in the scoreboard first, to the new total: the review rounds already used plus the rounds granted), and for the other classes the ruling. When it cannot be reached, relaunch it fresh with every review-lead slot, `Answers` and `Relaunch: crash`, with `Head` the scoreboard's `program_head`, and log its `launch`. Take its return, or its failure to return, as section 6 does: check its head, then rerun every integration check and the smoke yourself.
- A crash in preflight: the scoreboard says `status: PLANNING`. When `field-guide.md` or `events.log` is missing, write it again as section 1, step 6 says. A program branch that is missing is created as section 1, step 7 says; but when the program worktree path exists without that branch, stop as a Permission item and name the path. A program branch that exists and whose head is the delivery-base SHA is this run's: preflight writes `scoreboard.md` with `status: PLANNING` (step 6) before it creates the branch (step 7), so a branch at that SHA under a PLANNING scoreboard can only have come from this run's step 7. Add its worktree without `-b` when the path is gone, then finish step 7. A program branch at any other head is not this run's: stop as a Permission item and name it.
- The wave in flight is recovered from its row: stories `accepted` and not `integrated` go to the integrator; one fresh integrator per wave, even after a crash, after you reset the program worktree to the wave parent.

`field-guide.md` holds 1-3 line surprises of this run (a path an agent could not read, a command that needs a flag). Add a line when one costs a retry, before the next launch. It is not a lessons file for other runs.

## Hard nos

- No launch without a manifest file inside the repository, and none after the manifest changed unaccepted.
- No second execution plan, and no read of ~/.claude/plans/. The manifest is the only run contract.
- No story loop, and no edit of product code or tests, by this session.
- No stop and no user question for a fixable item. No `COMPLETE` while a fixable item or manifest work remains.
- No user-checkout switch, `git stash`, push, promotion of a decision, or tracker transition the manifest does not name.
- No agent removes a worktree. You close only the worktrees this run created.
- No undeclared external or live mutation, no process termination, no silent stop after an agent returns.
- No checks taken on trust: your own rerun is the result.

## Why the plan step is its own skill

The plan step must not launch an agent, but `run` must, so the `disallowed-tools: Agent` guard sits on `program-plan`, not here. Do not add `disallowed-tools` to this skill. Rationale: Q6 and Q12 in `context/features/claude-port/decisions/`.
