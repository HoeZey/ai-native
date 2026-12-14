---
name: program
description: >-
  Long, multi-story build under one frozen manifest. `/10x:program plan`
  fills the manifest from a feature's tickets, writes
  .runs/<run-id>/manifest.md, and stops: no branch, no worktree, no agent.
  `/10x:program run <manifest>` is not available yet. Use when the user says
  /10x:program, program plan, many stories, long-running, or overnight.
argument-hint: plan [feature] | run <manifest-path>
disable-model-invocation: true
allowed-tools: Skill(10x:program-plan)
---

# Program

Many already-sliced Stories under one frozen manifest. The manifest is the
only run contract. Do not read ~/.claude/plans/ or write any other plan.

## Modes

| Invocation | Mode |
|---|---|
| `/10x:program plan [feature]` | Plan. Your first action is to call the Skill tool with skill `10x:program-plan` and args set to the feature slug (empty when none was given). Do nothing before it. Follow what it returns, then stop. |
| `/10x:program run <manifest-path>` | Run. Not available yet: say so and stop. Do not improvise a run from the plan text. |

With any other argument, show this table and stop.

## References

- [manifest-template.md](../program-plan/manifest-template.md): the manifest the plan step fills. It sits with `program-plan`, the only skill that reads it

## Run (not yet available)

`/10x:program run` is written by CP-11 (the manifest-driven run: story-lead per
story, a fresh integrator per wave, the final review). Until then this skill
only plans.

## Why the plan step is its own skill

The plan step must not launch an agent. `disallowed-tools: Agent` does that
mechanically, but a skill's frontmatter applies to every invocation of that
skill, and `run` must launch agents. So the guard sits on a plan skill the
user cannot call directly, `program-plan`, and this skill hands the plan step to
it through the Skill tool. A restriction declared that way holds for the rest
of that turn only; the next turn is unrestricted.

- Do not add `disallowed-tools` to this skill. It would block `run`.
- The plan procedure lives only in `program-plan`, so a plan cannot start
  without loading the guard.
- `allowed-tools` above pre-approves that one Skill call, so the user is not
  prompted for the hand-off.
- This guard covers the invoking turn. The marker-based hook gate (CP-12) is
  the check that lasts the whole session.
