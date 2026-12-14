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

## Recorded, not fixed

Rejected findings stay in the story logs and the summary. Here go the items that
are real and left alone.

| when | story or gate | kind (follow-up / nit / out-of-scope / pre-existing) | finding | follow-up |
|---|---|---|---|---|

## Stops

Class: contract, permission, no-progress, budget, infrastructure.

| when | class | on | next human action |
|---|---|---|---|
