# Review shape: what the runs show

Question: is the two-axis review (Standards vs Spec) in `code-review` and `multi-agent-implement/prompts.md` the right shape, or should it change?

## Evidence

The `.runs/<id>/events.log` and `summary.txt` of 16 real runs, read 2026-12-14. Log formats drift between skill versions, so counts are approximate. Raw copies were pulled into a session scratchpad; they are not committed (client work).

| Where | Runs |
|---|---|
| `bbh-hosted-dev-vm` (tunnel): `braid-applets-monorepo`, `braid-connection-designer` | `2026-11-01-braid-mcp` (9 stories, 3 repos, 2 stops), `2026-11-12-parallel-cards` (MC-16 parked), `2026-11-25-output-model-notices`, `2026-11-12-MC-12`, `2026-11-12-MC-17`, `2026-11-11-TCD-4003`, `2026-11-12-TCD-4740`, `2026-11-13-TCD-3996` |
| `~/ml6/ml6-tasks` | `2026-10-20-ah-orders` |
| `art-club-international` | `2026-11-18-zine-archive-v1`, `2026-11-18-za-09-11` |
| `guided-pr-review` | `2026-09-27-demo-home`, `2026-09-28-guide-quality`, `2026-11-10-comment-rework`, `2026-11-10-review-briefing` |

Not read: the hosts behind port 2222 (`bbh-ml6-dev-vm`, the `*-eus-02` VMs). Their tunnels were down. The user's own messages in the Cursor agent transcripts are summarised in [Transcripts](#transcripts).

## Current shape

- Two fresh reviewers per round, in parallel. Each sees the full three-dot diff and returns under 400 words.
- **Standards**: repo guidance plus an engineering baseline. Correctness is one bullet among clarity, coupling, KISS/YAGNI, test proportionality, and so on. Severity is major / minor / nit.
- **Spec**: against INDEX + plan + PRD. Classes are missing / partial / scope-creep / incorrect.
- Green means no blocking finding and **no in-scope major or minor** on either axis.

## What the runs show

### 1. Standards is a bug finder

Almost every fixable Standards item is wrong behaviour, mostly on failure paths:

- "Invite send hides every failure"
- "Name lookup can attach the wrong row"
- "Invalid session input becomes a server error"
- "Create map skips validation"
- "Failed version list throws in the output panel"
- "Validation failures render as object text"

Severity labels don't match: zine-archive-v1 logged 13 minors, most of them bugs.

### 2. The expensive failure: stateful and async stories, one interleaving per round

This is where the time and the stops went.

| Story | What happened | Finding titles, round by round |
|---|---|---|
| MC-04 (braid-mcp) | Stopped twice | `open_replaces_inflight_send` → `late_open_replaces_transcript` → `late_open_after_new_or_other_pick` → `load_drops_send_started_first` |
| MC-08 (braid-mcp) | About 7 Standards rounds | `stopped_approval_sticks` → `stop_before_event_finalizes_write` → `stop_during_write_cannot_resume` → `resume_error_leaves_pause` → `stop_before_event_cannot_resume` → `stop_reload_keeps_cleared_decision` |
| MC-16 (parallel-cards) | **Parked**: no-progress + round budget 6 spent | the same approve/reject/stop area ("a thrown or stopped approve that already stored the reject…") |
| za-09-11 final review | 5 rounds walking one flow | redirect → modal → `next` → silent errors → `[object Object]` |

Each finding was real. The reviewer is doing a state-space search by sampling, one counterexample per round, at 15–60 minutes a round. More review rounds cannot fix that. The state space has to be enumerated before or during implementation.

### 3. Conventions do gate, when the repo has written rules

`output-model-notices`: 5 fixable findings and 2 extra rounds, all citing `.agents/standards/primeng-elements.md`:

- `p-message` for notices
- `p-tag` for version labels
- no native buttons
- no custom error markup

`parallel-cards` has another ("refused-file line is custom error markup"). One appeared only in round 2, in code the remediation wrote. In the personal repos, with no written rules, conventions findings stayed nits. So the gate is "a cited written rule", and these findings are **preventable upstream**: the implementer never saw the rule file.

### 4. False positives are real, and fresh reviewers repeat them

| Run | What the reviewer got wrong | Coordinator's correction |
|---|---|---|
| TCD-3996 | "Latest published version is the first list row", raised **twice**, by two fresh reviewers | rejected both times, citing the router docstring and the repo `order_by` |
| MC-12 | a Standards major on the pagination walk | reclassified, with a worked example |
| MC-13 | a Spec item | reclassified |
| MC-16 | a Standards item | reclassified |
| braid-mcp MC-02 | a blocking finding | declined: the frozen contract requires `0.0.0.0` |

The coordinator verified well, reading code and citing evidence. But each new round's fresh reviewer had no memory of a rejection.

### 5. Spec earns its place, and once missed

Real Spec catches:

- MC-01: header schema ignores the pipe delimiter and UTF-8 BOM
- MC-16: 2 incorrect
- MC-12: an empty page ends the walk
- MC-04: partial
- za-09-11: the PRD redirect, caught only at the final program review
- demo-home: 2

One false negative: on MC-12, Spec reported a finding absent, and the coordinator caught it ("Spec missed the loading-at-finish path"). Spec is cheap (5–10 minutes), and most passes are 0/0/0/0.

### 6. The long-run artifacts paid off

- `braid-mcp` recovered on a different host after compaction, from `scoreboard.md` (manifest SHA-256 unchanged).
- `output-model-notices` was interrupted for 16 hours and resumed from the scoreboard.
- Two programs spanned 2–3 repos at once (monorepo + connection designer + frontend).

That is the case for keeping the artifact-heavy long-run entry point separate from the one-ticket loop.

### 7. Checks are often taken on trust

Several runs log "implementer-reported … coordinator-did-not-rerun". `MC-17` closed with "this closeout did not rerun them".

## Verdict

Keep the split between "right thing" (Spec) and "built right". Change three things:

1. Make the second axis an explicit bug hunt.
2. Move state-space and conventions work **upstream** into planning and implementation, where the evidence says the rounds were lost.
3. Give later-round reviewers memory of what was rejected.

## Proposed shape

| Axis | Job | Output | Gates? |
|---|---|---|---|
| **Correctness** (replaces Standards) | Bug hunt over the diff: failure paths, invalid input, state and ordering, data integrity, integration seams, trust boundaries. For a stateful flow, audit the plan's state × event table against the code and tests, and report **every** uncovered cell in one go | each finding carries a failure scenario (state/input → wrong result) and a path | yes: every in-scope bug |
| **Spec** | Per-AC checklist against INDEX + plan (+ PRD at program level), plus scope creep | one row per AC: met / partial / missing, with evidence | yes: partial, missing, scope creep |
| **Conventions** | Written repo rules (`CLAUDE.md`, `.claude/rules/`, `.agents/standards/`), then maintainability and test proportionality | findings citing a rule file, or a smell | only a cited written rule. The rest is recorded |

Upstream changes (these will likely save more rounds than the reviewer changes):

- **State × event table in `plan.md`** for any story that touches async or stateful UI or server flow: states, events (send, open, stop, reload, error, late response), expected result per cell, a test per cell. The implementer writes the tests up front. Correctness audits the table. This targets MC-04, MC-08, MC-16, and za-09-11 directly.
- **Rules reach the implementer.** In Claude Code, path-scoped `.claude/rules/*.md` (`paths: ["**/*.html"]`) load automatically when the implementer edits matching files. Repo standards like `primeng-elements.md` become a rule file instead of a review finding. `ai-native-init` can seed the pattern.

Loop changes:

- **Gate on blocking / follow-up / nit**, not major/minor.
- **Rejected findings go forward.** From round 2, reviewers get the coordinator's rejections with reasons: "do not re-raise unless you have new evidence". That fixes the TCD-3996 repeat.
- **Remediation sweeps the flow.** For each bug, list and test the sibling failure paths or table cells, not only the reported one.
- **Conventions reviews each new commit's delta.** It does not re-review the whole diff each round.
- **The coordinator reruns the focused checks** before review.
- **The coordinator stays the verifier**, as it already is in the logs. Make it explicit in the skill. No extra verification agents.
- Optional, A/B first: two Correctness reviewers in round 1 with different focus (inputs and failure paths, versus state and ordering).

Not recommended:

- More rounds or a larger budget. MC-16 shows the budget is not the constraint.
- Claude Code's built-in `/code-review` as the Correctness axis. It doesn't know the frozen contract or the state table.

## Transcripts

The user's own messages in 72 Cursor sessions that mention the skill: local `~/.cursor/projects/`, plus the VM's `~/.cursor/projects/home-tesseract-admin-*`. About 13 sessions were nested subagent prompts, and several were not runs; both were excluded. Counts are approximate, and messages are cut at about 550 characters at the source.

What the human had to do, most frequent first:

| Theme | ~Msgs | What it was | Claude Code answer |
|---|---|---|---|
| Resume after crashes, dropped VM connections, context limits; bridge chats with copy-paste prompts | 25 | "Ok kinda tired of having to start new chats" | `--resume`, auto-compaction, and the `.runs/` recovery the skill already has. Fewer human-gated chat hops (opportunities §5) |
| Tidy git after the run: close worktrees to check out the program branch; missing or unpushed branches; a squash carrying another story's docs | 15 | "Can you close the worktrees so I can check out the program brach?" | Worktree close is in the skill now. The summary must list branches and heads |
| Tell the coordinator a subagent had finished | 13 | "they don't send the proper signal that they're done" | Background agents notify the coordinator. This failure class goes away |
| Stops for fixable items or approvals it didn't need | 12 | "we need to change the definition of blocking"; "make a decision and continue and record" | Fix-forward triage (already in the skill) plus a project permission allowlist so runs don't stall on prompts (opportunities §7) |
| Problems found after the run: a wrong optional field, `make app-up` broken, odd Django layout, failing main tests | 10 | "This is not usable" | Not review-noise problems. Review **missed** them. See user-path evidence below |
| Clashes with other agents on shared ports, test data, or the AC test environment | 8 | "Maybe good to have different ports for dev" | Isolated resources per run. A `WorktreeCreate` hook can allocate ports |
| The coordinator editing code itself instead of delegating | 3 | "Why aren't you using subagents?" | `disallowed-tools: Edit, Write` on the coordinator skill makes delegation mechanical |

On reviews specifically:

- No complaints about reviewer noise.
- The complaints were about **what counted as blocking**, and those are already addressed by fix-forward.
- The user settled contested findings by discussion ("For L2, my instinct is to leave it in the dto").
- The user asked repeatedly for AC testing with evidence: Playwright, and screenshots to attach to PRs. Several post-run problems were user-path problems that no diff review would catch.

Other signals that bear on the open questions:

- **Plan mode** (open question 6): "why did you change to plan mode? … have plan just write the manifest directly", and "it should point to the manifest. It should not rely on cursor root level plans". → Drop the plan-mode requirement. Plan writes the manifest and stops.
- **Summary by default**: the user asked for state, features added, what's open, agent counts, and compactions after nearly every run. → The COMPLETE/STOPPED message shows `summary.txt` plus the run stats without being asked.
- **Naming and modes** (open question 5): the user's own words, 2026-11-11: "one regular multi-agent-implement and one long running". Also "Ah didn't need a whole manifest. Just a copy message". Small sets of 2–3 tickets sometimes ran as an ad-hoc parent coordinator with no manifest. → The one-ticket entry point should accept a few tickets (sequential or one small wave) without a manifest. The long run is for when the artifacts are worth it: many stories, multiple sessions, several repos, or an unattended run.

## Added to the proposal from the transcripts

- **User-path acceptance as a first-class step.** A Playwright (or equivalent) walk of the ACs, with screenshots saved under `.runs/<id>/`, before COMPLETE. Story-level when an AC is user-visible, and always at the final program review. It catches what diff review missed in theme E.
- **The coordinator cannot edit product code** (tool restriction).
- **The terminal message includes the summary and stats.**
