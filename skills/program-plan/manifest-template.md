# Manifest

`/10x:program run` takes this file's path. It records the file's SHA-256 at
preflight and executes only this file. It does not read ~/.claude/plans/.
Execution never edits this file. A later edit stops the run until the user
accepts the changed file.

## Identity

- run-id: {date}-{slug}
- repository root: {absolute path}
- created: {ISO-8601}

## Git

- delivery-base branch: {branch}
- delivery-base SHA (full 40): {sha}
- program branch: {branch}
- stable branch: {branch or none}
- worktree layout: {repository rule or path pattern}

## Board

`wave` is derived from `blocked_by`, which stays the source of truth: a ticket
with no open blockers is wave 1, any other is one more than its latest
blocker's wave.

| id | title | issue reference | PRD reference | blocked_by | wave |
|---|---|---|---|---|---|
| {id} | {title} | {reference} | {reference} | {ids or empty} | {number} |

- waves: {one line per wave: number, then ids}
- critical path: {longest blocker chain, ids joined by →}

## Checks

| story | focused commands | production factory/handler if touched |
|---|---|---|
| {id} | {commands} | {symbol/path or none} |

- full integration commands: {commands}
- required user-path smoke: {path and method, or none}
- isolated smoke resources: {ports/data paths the agent may use}

## Protected and allowed

- user checkout: {absolute path}
- protected processes / ports / data: {or none}
- allowed local writes: {exact paths/actions}
- allowed external writes: {exact actions or none}
- allowed live mutations: {exact actions or none}
- follow-up issues for out-of-scope findings: {allowed path/provider, or no}
- push: no unless the user later says yes
- delivery/stable promotion: no unless the user later says yes

## Agent

- model preference: {or default}. The program-lead is the user's own session;
  every other agent declares its model in its definition
- max parallel stories per wave: {number}
- review round budget per story: {number, default 6}

## Fix forward and completion

- triage every failed check, finding, smoke failure, and conflict by the
  Triage rules `/10x:program run` carries;
- fix every fixable item, including check failures already on the base, and
  in-scope blocking findings; record follow-ups, nits and pre-existing
  findings;
- park a story only for a human-only class: contract, permission, no
  progress (same finding after 2 remediations, or no blocking drop for 2
  rounds), budget, or infrastructure after 2 safe retries;
- a parked story does not stop other runnable stories;
- smoke exercises every acceptance path the isolated resources allow; each
  unexercised path has a stated reason;
- complete only when every manifest story is integrated, full checks pass,
  final program review is green, no fixable item is open, and user-path
  state is explicit;
- one fresh integrator per accepted wave; the program-lead launches the
  remediator for integration, smoke, and final-review failures;
- never merge story branches into each other.

## Notes

{anything the coordinator must not infer}
