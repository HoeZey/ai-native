# Scoreboard {run-id}

Authoritative run state, written only by the program-lead. `events.log` is the
audit history. Conversation memory is neither. Every manifest story stays
visible, todo rows included.

```text
status: PLANNING | RUNNING | WAITING_PERMISSION | STOPPED | COMPLETE
on: {story id, wave, gate, or none}
next: {specific action}
program_branch: {branch}
program_head: {full sha}
program_worktree: {absolute path, or removed}
manifest_sha256: {hash}
delivery_base: {branch}@{full sha}
round_budget: {number}
final_review_budget: {the total review-round budget of the final review: the manifest's review round budget, or after a final-review Budget stop the review rounds already used plus the rounds granted}
final_review_agent: {the review-lead's agent id, or none}
final_review_log: {absolute path of final-review.log, or none}
final_review_round: {the review rounds the review-lead reported, or 0}
started: {ISO-8601}
updated: {ISO-8601}
```

## Stories

Status: todo, running (a story-lead is launched), accepted (green, not yet
integrated), parked (a human-only stop), integrated, stopped (a run that ended
with the story still running).

`agent` is the story-lead's agent id, which `SendMessage` resumes. `round` is
the review rounds the story-lead reported. `parent` is the program head the
story branched from. `log` is the story-lead's own log under the run folder.

| id | status | wave | round | open findings | parent | head | worktree | agent | log | checks | fixture | user-path | next |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| {id} | todo | {wave} | 0 | | | | | | | | | | |

## Waves

One fresh integrator per wave. `integrator` is its agent id. It is never
resumed.

| wave | parent | stories | integrator | integrated_at | program_head |
|---|---|---|---|---|---|
| 1 | {sha} | {ids} | | | |

## Final review

One review-lead for the final program review, launched once after the last wave
integrates. `final_review_agent` is its agent id, which `SendMessage` resumes. A
check or smoke failure at the head it returns goes back to it, not to a new
launch. Its own log is `final_review_log`; it writes nothing else.

## Recorded, not fixed

Rejected findings stay in the story logs and the summary. Here go the items that
are real and left alone.

| when | story or gate | kind (follow-up / nit / out-of-scope / pre-existing) | finding | follow-up |
|---|---|---|---|---|

## Stops

Class: contract, permission, no-progress, budget, infrastructure.

| when | class | on | next human action |
|---|---|---|---|
