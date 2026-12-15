# Board

Active sprint: **00** (seed the engineering contract)
Goal: Land INDEX + ticket dir + `CLAUDE.10x.md` import. No product-feature work.
Capacity: TBD
Dates: TBD

Cards are thin. Bodies: [features/seed/tickets/](../features/seed/tickets/).

## Todo

claude-port ([feature](../features/claude-port/INDEX.md)):

- [ ] **CP-01**: Install `10x` from this repo's marketplace ([ticket](../features/claude-port/tickets/CP-01/INDEX.md))
- [ ] **CP-02**: Init writes `CLAUDE.10x.md` and one import line, and no Cursor files ([ticket](../features/claude-port/tickets/CP-02/INDEX.md))
- [ ] **CP-03**: Upgrade moves a Cursor-layout consumer to `CLAUDE.10x.md` ([ticket](../features/claude-port/tickets/CP-03/INDEX.md)) — blocked by CP-02
- [ ] **CP-04**: Dogfood: this repo runs on the plugin and `CLAUDE.10x.md` ([ticket](../features/claude-port/tickets/CP-04/INDEX.md)) — blocked by CP-01, CP-03
- [ ] **CP-05**: Every skill names its next `/10x:` command, and none talks Cursor ([ticket](../features/claude-port/tickets/CP-05/INDEX.md))
- [ ] **CP-06**: `/10x:implement KEY [KEY…]` runs the build, review and remediate loop until green ([ticket](../features/claude-port/tickets/CP-06/INDEX.md)) — blocked by CP-07
- [ ] **CP-07**: `/10x:review <PR|branch>` gives a three-axis report from the reviewer agents ([ticket](../features/claude-port/tickets/CP-07/INDEX.md)) — blocked by CP-01
- [ ] **CP-08**: Plugin agents can't push, remove worktrees, or switch the user's checkout, and the story-lead can't edit code ([ticket](../features/claude-port/tickets/CP-08/INDEX.md)) — blocked by CP-01
- [ ] **CP-09**: Upgrade moves a hand-ported Claude layout to `CLAUDE.10x.md` ([ticket](../features/claude-port/tickets/CP-09/INDEX.md)) — blocked by CP-03
- [ ] **CP-10**: `/10x:program plan` writes the manifest and stops ([ticket](../features/claude-port/tickets/CP-10/INDEX.md)) — blocked by CP-01
- [ ] **CP-11**: `/10x:program run <manifest>` runs a story-lead per story and a fresh integrator per wave ([ticket](../features/claude-port/tickets/CP-11/INDEX.md)) — blocked by CP-06, CP-10
- [ ] **CP-12**: `/10x:program plan` can't branch or launch agents, and a lead session can't edit code ([ticket](../features/claude-port/tickets/CP-12/INDEX.md)) — blocked by CP-06, CP-08, CP-10, CP-11
- [ ] **CP-13**: Release check: `10x` installs from a tag and runs its own loop on this repo ([ticket](../features/claude-port/tickets/CP-13/INDEX.md)) — blocked by CP-04, CP-05, CP-09, CP-12

## In progress

## Blocked

## Done

- [x] **S00-01**: Seed INDEX, ticket dir, `CLAUDE.10x.md` import ([ticket](../features/seed/tickets/S00-01/INDEX.md))
