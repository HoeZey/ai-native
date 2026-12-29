---
name: tdd
description: >-
  Red / green / refactor loop at a public seam. Agent runs the tests each
  step. Use when the user says "/10x:tdd" or "TDD this", or when a
  `/10x:implement` run's builder drives it on a Story. Not Matt Pocock's current
  TDD skill (refactor stays in this loop).
---

# TDD

The test **loop**, not the session orchestrator. `/10x:implement` owns the story loop: the checkout, the focused checks, review, and close-out. Its builder and remediator preload this skill, which owns red → green → refactor. The conventions reviewer preloads it too, and gates on its [Test rules](#test-rules).

**Not Matt's current TDD skill.** His later skill is red → green only; refactor moved to a separate review step. This fork keeps **Beck**: refactor **while green**, toward deep modules. `/10x:review` is a three-axis check (correctness, spec, conventions) after the work, not a substitute for that refactor step.

Invoke `/10x:tdd` directly only for one behaviour with no Story. Otherwise the `/10x:implement` loop drives this.

## The loop, per behavior

1. **Confirm the behavior** (Story acceptance criteria).
2. **Confirm the seam** — public interface from the PRD `Testing / seams` field. No test at an unconfirmed seam. Use the project glossary's names (`## Glossary` in the project's `CLAUDE.md` or `CLAUDE.local.md`).
3. **Write one failing test.** Run it. Watch it go **red**.
4. **Implement minimum to pass.** Run it. Watch it go **green**.
5. **Refactor while green.** Product code **and tests**. Deep modules. Collapse overlapping tests from this loop. No new behavior. Rerun after each step.

Then back to 3 for the next behavior.

## Diagnostics

- **No red in step 3** → test isn't testing what you think.
- **Green needs lots of code in step 4** → testing too much at once; split.
- **Refactor breaks tests** → undo; smaller step. If they break repeatedly, tests are coupled to implementation — rewrite against the public interface.
- **Two new tests that differ only by a field name** → one parametrized test or dual asserts, in this refactor step. Not a later cleanup ticket.

## Hard rules

- **One behavior per loop.** No bulk-adding. A behavior is a distinct production path or contract, not a field-name swap on the same path.
- **Symmetric fields are one test.** Input/output, left/right, create/update on one helper: parametrize or assert both in one test. Do not run two loops that only rename a field.
- **Prefer an extra assert** on an existing test of that function over a new dedicated test.
- **The agent runs the tests** — every red and green verified.
- **No new behavior in refactor.**
- **No mocks of code you own.** Mock at trust boundaries (HTTP, FS, time, external SDKs).
- **No tautological tests.** Expected values come from a spec, a worked example, or a known-good literal — not by reimplementing the code in the assertion.
- **Tests survive internal refactors.** Behavior through the seam, not private methods. Distinct call sites that each changed independently get one wiring test each (Test rule 2).

## Test rules

The plugin's written test rules. They hold across stories: a test that repeats one at the base or in an earlier story breaks them too. The conventions reviewer cites them by number. A rule the repo writes that says otherwise wins for that point.

1. **Test a branch once, in the module that owns it.** When that module has no confirmed seam (loop step 2), the test at the PRD seam owns the branch.
2. **A caller of a shared function gets one wiring test:** it passes the right arguments and handles the result. It does not run the callee's branches or failures again: those are tested once, by the test that owns them (rule 1). A failure the caller handles itself, such as an error it maps to a status code, is the caller's own case (rule 4). A test through the composition root's real factory or handler is not a repeat when the change alters production composition there. Each acceptance criterion may have one.
3. **A route test pins the wire contract** (shape, field names, status codes). Exception to rules 1 and 2: when the route is the service function's only production caller and the route test runs the same lines, the route test owns the branch and the service test goes. Otherwise the service test stays.
4. **A sibling trigger is its own case only when it runs code the first case does not:** another branch, another except clause, or handling the caller owns.
5. **No added test of unchanged behavior** (one that never calls changed production code: insert a row, reload, assert an unrelated FK stayed put; or a fixture that only opens), **and no test of code no production caller reaches.**

Before you cut a test these rules forbid, prove that the cut loses nothing:

- **Rules 1 to 4:** name the kept tests. Together they must run every line the cut test ran. Often that is two: the owner's test for the branch and the caller's wiring test for the call.
- **Rule 5:** no kept test is needed. Show that the change (the whole story or program) added the test and that the test calls no production code the change touches, or show that no production caller reaches the path.

Without that proof, keep the test. A cut made with it is a collapse, not a weakened check.

## Per-ticket flow (outside a `/10x:implement` run)

```
1. List acceptance criteria as a checklist.
2. For each: red → green → refactor.
3. Full suite green → commit → `/10x:review <branch>` → PR if asked → link the Story.
4. Bugs that aren't this ticket → `/10x:qa` (not a guess-fix).
```

## Lineage

Kent Beck (red/green/refactor). John Ousterhout (deep modules). Deliberately **not** aligned with current [Matt Pocock's TDD skill](https://github.com/mattpocock/skills) on where refactor lives.
