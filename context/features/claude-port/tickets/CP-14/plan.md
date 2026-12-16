# CP-14 plan

Planned 2026-12-16 from the simple-excel run analysis. The branch is `feat/program-review-lead`, cut from `main`. The "Quiet in chat" edit to `skills/program/SKILL.md` is already in its working tree: keep it, and commit it with this story.

## Decisions that apply (preliminary)

- **Q13, amended 2026-12-16:** a ninth agent, `review-lead`. The program-lead launches it once, after the last wave integrates, in place of launching the final-review reviewers and the final-review remediator itself. Nesting stays at two levels: program-lead → review-lead → reviewers and remediator.
- **Q9, amended 2026-12-16:** the final program review's round 1 is the full range. Later rounds are scoped re-reviews, the same as the story loop's. "The full diff is reserved for the final review" still holds: it means round 1 of the final review.
- **Q14:** the review-lead runs on `opus`, because triage is a judgment call, as it is for the story-lead.
- **Smoke stays with the program-lead.** The program-lead owns the isolated smoke resources. The review-lead reruns the integration checks after each remediation. The program-lead runs smoke once on the head the review-lead returns. A smoke failure goes back to the same review-lead as a fixable item.

## Design

### `agents/review-lead.md` (new)

Model it on `agents/story-lead.md`: frontmatter, launch prompt slots, what you write, when the loop stops, return shape. It preloads no skill: `check-agents.py` forbids preloading `program`. So the loop text lives in the agent file. That text is section 6 of the program skill, plus the part of section 4 (triage) that applies to final-review findings.

Launch slots, filled by the program-lead. Every path is absolute.
- `Launched by: /10x:program run`
- `Manifest`, `Run folder`, `Review log` (`<run folder>/final-review.log`), `Relaunch: no | crash`
- `Program branch`, `Program worktree`, `Delivery base`, `Head` (the program head after the last wave)
- `User checkout`, `Context root`
- `Goal` (the manifest's goal, one line), `Spec source`, `Frozen contracts` (every integrated story's scope and criteria, verbatim), `Not integrated`
- `Integration checks`, `Check evidence` (the program-lead's own run at `Head`, smoke included), `Composition root`
- `Review round budget`, `Rejected findings` (the program-lead's earlier rulings, or none), `Next F id` (so run-wide `F<n>` ids stay unique)
- the three guard blocks, `Answers` (after a stop only)

Loop:
1. Round 1: three reviewers in one message, in the foreground. Send the slots the program skill's "Final-review reviewers" block lists today, with `Scope: full range`.
2. Triage each report by the five human-only classes and the fixable, out-of-scope, follow-up and rejected classes. Rule on every declined-to-judge item.
3. Fixable items go to one program-mode remediator (its slots as in the program skill today, `Reference` = delivery base). Check its return: head descends from `Current head`, the branch points at it, the worktree is clean. Rerun the integration checks itself.
4. Round N ≥ 2: the same reviewer slots, but `Base` = the head reviewed last round, `Head` = the new head, plus `Round: N`, `Earlier findings`, `Rejected findings` and `Fix commits`. Send no `Scope:` line.
5. Green: the checks pass at your own rerun, no gating finding is left, and every declined-to-judge item has a ruling. Stop on a human-only class or a spent budget, and return `STOPPED`.

Writes: only `Review log`, one line per event. It runs no `git worktree add/remove`, no reset, no push.

Return (compact, like the story-lead's): `Result`, `Head`, `Rounds`, `Checks (rerun by you at Head)`, `Fixed`, `Rejected findings`, `Follow-ups`, `User-path ACs`, `Needs-human`, `Stop`, `Review log`, `Remaining risks`. Each finding is one line. Give no full reviewer reports.

### `skills/program/SKILL.md`

- Section 6 shrinks to:
  - launch the review-lead in the foreground and log it
  - check `Head` (`rev-parse refs/heads/<program branch>` prints it, it descends from the head it was launched with, the program worktree is clean)
  - rerun the integration checks and the smoke yourself
  - when a check or smoke fails, `SendMessage` the same review-lead with the failure as an item
  - `STOPPED` is a run stop with its class
  - when the review-lead died, relaunch it with `Relaunch: crash`
- Section 3: replace the "Final-review reviewers" block with a "Review-lead" slot block. Move the reviewer and remediator slot details into the agent file. Keep the program-mode remediator block: integration and smoke failures still use it.
- Run tree diagram and the "**You** launch…" paragraph: the review-lead replaces the final-review reviewers. The remediator line keeps integration and smoke, without final-review.
- Section 8 (recovery): a scoreboard field for the review-lead's agent id and its log, and a `final-review` event line format.
- Section 8 resume: the "A final-review stop" bullet sends `Answers` to the review-lead (`SendMessage`), or relaunches it with `Relaunch: crash` and `Answers`.
- `skills/program/scoreboard-template.md`: add the review-lead row or fields.

### Reviewer agents

In `correctness-reviewer.md`, `spec-reviewer.md` and `conventions-reviewer.md`, the `Scope: full range` paragraph says "the program-lead rules on it". Change that to "the lead that launched you rules on it". Nothing else changes: round N ≥ 2 arrives without `Scope:`, so their scoped re-review applies.

### Hook

`hooks/pre_tool_use.py`:
- `RULE_AGENTS = ("story-lead", "review-lead")`.
- Replace the single `EDIT_GUARDED_AGENT` with a set of both. Name the agent in the refusal text (`the review-lead`).
- Update the module docstring paragraph that names the story-lead.

`scripts/check-hooks.py` reads `RULE_AGENTS` as a literal. Check that it accepts the new tuple. It also checks that each named agent has a file.

### Package check

`scripts/check-agents.py`: add `"review-lead": "opus"` to `MODELS`. Update the docstring if it lists agents.

## Test matrix (focused checks)

Run from the repo root:
- `python3 scripts/check-skills.py`
- `python3 scripts/test_check_agents.py`: add a passing case for `review-lead` on `opus` and a failing case on `sonnet`
- `python3 scripts/test_check_hooks.py`
- `python3 scripts/test_pre_tool_use_hook.py`: add cases where `agent_type: 10x:review-lead` gets an Edit and a `>` redirect outside `.runs/`. Both are refused. An Edit under `.runs/` passes.
- `python3 scripts/check-skill-refs.py`
- `python3 scripts/test_program_plan.py`
- `python3 scripts/check-plugin.py`
- `claude plugin validate .`

## Toy run (AC 1, 2, 5)

The toy program fixture from CP-11/CP-13 (`/private/tmp/10x-smoke-*-final-program-toy` pattern): two stories, two waves. Plant one fixable defect that only the final review catches, so the review takes 2 rounds. Check the following in the session transcript:
- the reviewers' and remediator's parent is the review-lead
- the round 2 prompts have `Round: 2` and `Earlier findings`, and no `Scope: full range`
- the program-lead's text between tool calls is only `wave …` and `park …` lines

## Composition root

`none`: no product entry point. The program skill and the agents are the contract.
