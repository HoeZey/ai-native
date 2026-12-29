---
feature: claude-port
status: signed off 2026-12-14
sources: decisions/Q1–Q14, inventory.md, claude-facts.md, opportunities.md, review-evaluation.md, review-comparison.md
---

# PRD: Claude port

## Problem

The catalog only works in Cursor, and its one user no longer runs Cursor ([Q1](decisions/Q1.md)). In Claude Code nothing loads:

- Skills install to `~/.agents/skills/`, which Claude Code does not read.
- The router lives in `.cursor/rules/` and the adapter in `.cursor/skills/`. Claude Code reads neither.
- The generator writes those Cursor files into every consumer ([inventory.md](inventory.md) P0, P1).

The guardrails that keep the multi-agent build safe are also prose the agent has to remember: don't push, don't remove worktrees, reviewers don't patch, the coordinator delegates, plan doesn't branch. Sixteen run logs and 72 sessions show where that failed ([review-evaluation.md](review-evaluation.md)):

- Fresh reviewers re-raised findings that had already been rejected.
- The coordinator edited code itself.
- Checks were taken on trust.
- Problems on the user path slipped past diff review.
- One coordinator ran every story's review rounds, so its context filled up.

## Goal

In Claude Code, one installed plugin and one generated instructions file run every catalog workflow. Its guardrails are enforced by tool limits and hooks, not by prose. No Cursor file is written, and none the pack wrote is left behind.

## Non-goals

- Cursor support of any kind: dual-target, `AGENTS.md` as the main instructions file, a `--agent` profile key, or Cursor templates kept for later ([Q1](decisions/Q1.md)).
- A port-only release, or a later release for agents and hooks ([Q4](decisions/Q4.md)).
- Graft: no MCP registration, no protocol, no "graft first" rule ([Q8](decisions/Q8.md)).
- Plan mode, and reading `~/.claude/plans/` ([Q6](decisions/Q6.md)).
- A hands-on solo implement, a "no subagents" fallback, or one command with modes for ticket and program ([Q5](decisions/Q5.md)).
- A state × event table in `plan.md`, more review rounds or a bigger budget, the built-in `/code-review` as the Correctness axis, and user-path checks in the middle of a story loop ([Q9](decisions/Q9.md)).
- More than one plugin, and packs ([Q8](decisions/Q8.md)).
- A separate final review in a standalone `/10x:implement`. There is none today ([Q13](decisions/Q13.md)).

## User stories

- As the catalog user, I add this repo as a marketplace pinned to a tag and install `10x`, so every skill is available as `/10x:<skill>`.
- As a user setting up a repo, I run init and get a pack-owned `CLAUDE.10x.md` plus one import line in a file I own, and nothing under `.cursor/`.
- ~~As a user with an existing consumer, I run upgrade. My project notes move over, the pack's old files are deleted, everything else is listed, and nothing is committed. This works for a Cursor layout (Jarvis, braid) and a hand-ported Claude layout (Quota).~~ Superseded 2026-12-15: the three consumers were migrated once (jarvis and quota by the script plus hand work, the nested `chat` setup in braid-applets-monorepo by hand). The migration code, legacy templates and tests were removed at the user's request. Upgrade is now a plain refresh: protocol files, import line, `pack` bump, config and unknown-tool checks.
- As a user with a ticket, I run `/10x:implement KEY [KEY…]` (one to three tickets, no manifest). The build / review / remediate loop runs until green.
- As a user planning a long run, I run `/10x:program plan`. It writes the manifest and stops, and it cannot branch, add a worktree, or launch an agent. Then I run `/10x:program run <manifest>`.
- As a user reviewing a PR, I run `/10x:review <PR|branch>` and get the same three-axis report. It posts to GitHub only when I ask.
- As a user at a phase boundary, the skill I'm in names the next command.

## Implementation notes

### Plugin `10x` ([Q2](decisions/Q2.md), [Q8](decisions/Q8.md))

- The plugin manifest and the marketplace manifest sit at this repo's root, with the plugin source `./`. Users pin a version with `#vX.Y.Z` at marketplace add.
- release-please bumps the plugin version together with the pack version.
- The pack selector and the `ENGINEERING` / `PLANNING` presets are deleted.
- Public skills: `grill-me`, `grill-me-with-docs`, `write-a-prd`, `to-issues`, `wayfinder`, `tdd`, `prototype`, `diagnosing-bugs`, `qa`, `research`, `handoff`, `ship-ticket`, `sprint-planning`, `ai-native-init`, `ai-native-upgrade`, `implement`, `program`, `review`.
- `implement` is rewritten as the story loop. The old solo `implement`, `10x-engineer`, `code-review`, and `multi-agent-implement` are retired. `multi-agent-implement`'s ticket mode becomes `implement` and its program mode becomes `program`.

### Instructions file ([Q10](decisions/Q10.md), [Q11](decisions/Q11.md))

- Init writes `CLAUDE.10x.md`, owned by the pack: the protocol, a compact phase map, and the path remaps. Upgrade overwrites the whole file. There are no markers.
- Init adds one line, `@CLAUDE.10x.md`, to the user-owned file: `CLAUDE.md` for `clone: personal`, `CLAUDE.local.md` for `clone: work`.
  - Init creates the file if it is missing, adds the line only if it is absent, and never edits the rest.
  - Upgrade re-adds the line if it is gone.
- A work clone with a team `AGENTS.md` and no `CLAUDE.md` also gets `@AGENTS.md`. Without it, the new `CLAUDE.local.md` would stop Claude Code reading the team file.
- Work-clone ignores go to `.git/info/exclude`, never to `.gitignore`: `CLAUDE.10x.md`, `CLAUDE.local.md`, `context/`, `.ignore`, and init's other entries.
- A work clone also gets an `.ignore` holding `!/context/`, so a plain `rg` still searches the excluded `context/` (CP-P1).
- Init writes no `.mcp.json` and no graft output. The TOOLS.md GitHub row reads `gh` or the GitHub connector.

### Upgrade ([Q7](decisions/Q7.md), [Q8](decisions/Q8.md))

Superseded 2026-12-15: the three consumers were migrated once (jarvis and quota by the script plus hand work, the nested `chat` setup in braid-applets-monorepo by hand). The migration code, legacy templates and tests were removed at the user's request. Upgrade is now a plain refresh: protocol files, import line, `pack` bump, config and unknown-tool checks. Steps 1 to 4 are struck; the plain refresh keeps step 5.

1. ~~**Move the project notes** into the user-owned file, under the import.~~
   - ~~Cursor layout: the adapter's project region and the body of `<slug>-project.mdc`.~~
   - ~~Hand-ported layout: the `10x-<slug>` project region.~~
   - ~~Work clone: also move init's old `.gitignore` entries to `.git/info/exclude`.~~
2. ~~**Delete what the pack generated.**~~
   - ~~Cursor layout: `<slug>-ai-native-engineering.mdc`, `<slug>-project.mdc`, `graft.mdc`, `.cursorignore`, `.cursor/skills/10x-<slug>/`, and the graft entry in `.cursor/mcp.json` (the whole file if nothing else is left in it).~~
   - ~~Hand-ported layout: `.claude/rules/<slug>-ai-native-engineering.md`, `.claude/skills/10x-<slug>/`, and the copied catalog skill folders, matched by catalog skill name. Local edits to a copy are not kept ([Q7](decisions/Q7.md)).~~
3. ~~**Leave every other file** in place, and list it in the output.~~
4. ~~**Config:** remove `packs`, bump `pack`, and drop `graft` from `tools`.~~ Now: bump `pack`, keep unknown keys, and refuse an unknown tool before any write.
5. **Do not commit.**

### Agents and ownership ([Q5](decisions/Q5.md), [Q9](decisions/Q9.md), [Q13](decisions/Q13.md), [Q14](decisions/Q14.md))

```
/10x:program run  → program-lead (your session)
├─ story-lead ×N (one per story, parallel within a wave; preloads implement)
│   ├─ builder
│   ├─ correctness / spec / conventions reviewers (each round)
│   └─ remediator (story branch, after each round with fixable items)
├─ integrator (fresh per wave)
├─ remediator (program branch: integration and smoke failures)
└─ review-lead (once, after the last wave: the final program review)
    ├─ correctness / spec / conventions reviewers (each round)
    └─ remediator (program branch: the final review's fixes)

/10x:implement KEY [KEY…]  → story-lead (your session)
├─ builder
├─ correctness / spec / conventions reviewers (each round)
└─ remediator (after each round with fixable items)
```

**program-lead** is your session running `/10x:program run`. It:

- launches everything in the top level of the tree;
- owns the manifest and `scoreboard.md`, and is the only writer of the scoreboard;
- creates story branches and worktrees from the same unchanging program head, and closes them;
- runs smoke and writes the summary;
- never runs a story loop, and never edits code.

**story-lead** runs one story's loop. The loop is defined once, in the `implement` skill.

- **In a program**, the story-lead is a subagent that preloads `implement`.
- **In a standalone `/10x:implement`**, your session is the story-lead for each ticket.
- **The loop:** builder → three reviewers in parallel (full diff) → triage → remediator → three reviewers (scoped) → triage → … until green.
  - Green means the focused checks pass and no gating finding is left. The story-lead reruns the checks itself.
  - The loop also exits on any of today's five human-only classes. These include "no progress" (the same finding back after two remediations) and "budget" (six rounds per story by default).
  - Needs-human stops the ticket in a standalone run. In a program, the story-lead returns it and the program-lead parks the story.

| Agent | Role | Launched by | Tools | Preloads | Model | Lifetime |
|---|---|---|---|---|---|---|
| story-lead | Runs one story's loop: triages, reruns focused checks, verifies findings. Writes only its own story's log under `.runs/<id>/`. Returns the head SHA, rounds, rejected findings with reasons, follow-ups, ACs that need user-path verification, and needs-human items | program-lead | Agent, Read, Grep, Glob, Bash, Write (`.runs/` and the context root, by hook; in a program run it writes only its story log) | `implement` | opus | One per story. Resumed with `SendMessage` after a needs-human answer. Relaunched fresh from the scoreboard after a crash |
| review-lead | Runs the final program review: launches the three reviewers (round 1 over the full range, later rounds over the fixes only), triages, launches the program-mode remediator, reruns the integration checks after each remediation. Writes only its own review log under `.runs/<id>/`. Returns the head SHA, rounds, rejected findings with reasons, follow-ups, ACs that need user-path verification, needs-human items and the stop class | program-lead | Agent, Read, Grep, Glob, Bash, Write (`.runs/` and the context root, by hook) | none | opus | Once per program, after the last wave. Resumed with `SendMessage` for a smoke or check failure at its head, or a stop answer. Relaunched fresh after a crash |
| builder | Builds the story from `plan.md`. Commits on the story branch. Returns the head SHA and check results | story-lead | full edit, Bash | `tdd` | sonnet | Fresh, once per story |
| correctness-reviewer | Bug hunt over the diff (see the review contract) | story-lead, each round; review-lead, final program review; `/10x:review` | read-only | none | opus | Fresh each round |
| spec-reviewer | One row per AC, plus scope creep | same as correctness | read-only | none | sonnet | Fresh each round |
| conventions-reviewer | Written repo rules and the `tdd` Test rules, then maintainability | same as correctness | read-only | `tdd` | sonnet | Fresh each round |
| remediator | Fixes every fixable item it gets, with a regression test for each behaviour fix, and tests its sibling triggers too. Cuts or merges a test that breaks the `tdd` Test rules. Returns `needs-human` for contract changes or undeclared writes. On the program branch it commits each fix separately and tags failures already on the base as `pre-existing` | story-lead, after each round with fixable items (story branch); program-lead, for integration and smoke failures (program branch, with the integrator's report as a slot); review-lead, for the final review's fixes | full edit, Bash | `tdd` | opus | Fresh each launch, in the story's worktree or the program worktree |
| integrator | Squash-merges a wave's accepted stories onto the program branch, reconciling conflicts inside the frozen contracts. Runs every integration check and reports which failures also fail on the wave parent. Fixes nothing | program-lead | full edit, Bash | none | sonnet | Fresh per wave |

- **Role text** lives in each agent definition. A launch prompt carries only slots: SHAs, branch, frozen contract, checks, and items.
  - builder: today's Implementer block, plus the parts of the old solo `implement` worth keeping.
  - remediator: today's Remediation and Program fixer blocks, merged.
- **Preloads:** only the story-lead preloads `implement`. No agent preloads `program` or `review`.
- **Models:** each agent declares `model:` as an alias (`opus`, `sonnet`), so it follows the latest model of that tier. Opus is used for triage, the bug hunt, and fixes; sonnet for the rest. The program-lead is your own session, so you pick its model; opus is recommended.
- **Worktrees:** Claude Code's automatic worktree isolation is not used, because it branches from the default branch. In a work clone, story and program worktrees have no `context/`, so launch slots carry the absolute context root in your checkout (CP-P1).
- **Nesting:** a program uses two of the three levels Claude Code allows (program-lead → story-lead → builder, reviewers, remediator; program-lead → review-lead → reviewers, remediator). A standalone run uses one.
- `/10x:program plan` launches no agents ([Q6](decisions/Q6.md)).

### Guardrail hooks ([Q12](decisions/Q12.md))

Plugin agents ignore the `hooks` and `permissionMode` frontmatter fields, and a skill's `disallowed-tools` holds only for the turn that invokes it. So every guardrail is a PreToolUse hook in the plugin's own hook config.

| Guardrail | Applies when | Refuses |
|---|---|---|
| Nested agents ([Q4](decisions/Q4.md)) | `agent_type` is any plugin agent (`10x:<agent>`) | `git push`, `git worktree remove`, checkout or switch in the user's checkout. Added 2026-12-15: `git stash` (except `list`, `show`) and forced `git branch` anywhere; `reset --hard`, `restore`, `clean -f` in the user's checkout |
| Plan gate ([Q6](decisions/Q6.md)) | a plan marker under `.runs/` for this `session_id`, on a call with no `agent_type` | the `Agent` tool, branch-creating `git branch`, `git checkout -b`, `git switch -c`, `git worktree add`. Listing branches is allowed |
| Leads ([Q9](decisions/Q9.md), [Q13](decisions/Q13.md)) | the program-lead, or your session as story-lead: a lead marker under `.runs/` for this `session_id`, on a call with no `agent_type`. A story-lead or review-lead subagent: its `agent_type` (`10x:story-lead`, `10x:review-lead`) | Edit and Write outside `.runs/` and the context root, and Bash redirects or `tee` into a worktree file outside them (added 2026-12-15). Other Bash writers are not policed: a stated limit |

- The skill writes its marker on entry and clears it on exit.
- A marker from another session is ignored, so a crash cannot block a later session.
- Subagent calls carry the parent's `session_id`, so a marker never applies to a call that has an `agent_type`.
- Skill-frontmatter hooks are not used for the gates: they outlive the skill and are lost on `--resume` (CP-P2).
- `disallowed-tools: Agent` stays on `program plan` as an extra guard for the first turn.

**SessionStart hook:** prints the `context/INDEX.md` front matter, so each session starts already routed.

### Review contract ([Q9](decisions/Q9.md))

- **Correctness** finding fields:
  - `what`
  - `where` (`file:line`)
  - `trigger`
  - `detected_by`
  - `covered_in_this_pr`
  - the evidence, and how it was verified
  
  Gates on every in-scope bug.
- **Spec:** one row per AC: met / partial / missing / needs user-path verification, plus scope creep.
  - Partial, missing, and scope creep gate.
  - "Needs user-path verification" never gates. The AC is listed in the run summary as a follow-up for you to check.
- **Conventions:** written repo rules first (`CLAUDE.md`, `.claude/rules/`, `.agents/standards/`), then maintainability.
  - Gates only on a cited written rule.
  - Reviews each new commit's delta.
- **Every reviewer:**
  - Uses the severities blocking / follow-up / nit, plus pre-existing, which never gates.
  - Keeps a declined-to-judge list. The story-lead rules on each item; in the final program review, the review-lead does.
  - Follows a do-not-flag list.
- **From round 2:**
  - Reviewers get the story-lead's rejections, with reasons.
  - Each earlier finding is marked ADDRESSED or NOT ADDRESSED, and only the fix diff is reviewed.
  - The final program review sees the full range.
- **`/10x:review`** finds the spec in this order: the ticket's INDEX and plan, then the PR body or linked issue. It runs the same three reviewers and only reports.

## Testing / seams

**Seams:**

1. **Generator CLI.** Run init and upgrade against temporary git repos and assert the resulting tree.
   - This is the existing consumer roundtrip test, rewritten first ([Q4](decisions/Q4.md)) and added to CI.
   - It covers the instructions-file and upgrade contracts: work and personal clones, the `AGENTS.md` case, idempotent re-runs, and the config checks. ~~Cursor and hand-ported fixtures, and config migration.~~ Superseded 2026-12-15: those fixtures and their tests were removed.
2. **Hook contract.** Feed each hook the PreToolUse JSON that Claude Code sends (tool input, `agent_type`, `session_id`, and a marker present or absent). Assert allow or deny. These tests are new: no current boundary sees hook behaviour.
3. **Plugin package.**
   - `claude plugin validate` passes.
   - The skill-name check is extended to agent and hook definitions, and to the preload rule.
   - ~~A grep for Cursor terms (the [inventory.md](inventory.md) regex) runs over skills and docs.~~ Removed 2026-12-15 at the user's request: Cursor is fully cut, so no guard tooling searches for Cursor terms.
4. **Dogfood.** Upgrade this repo. Then one headless Claude session confirms that `CLAUDE.10x.md` loads through the import and that the `/10x:` commands are listed.
   - It must run outside any session scratchpad, because Claude Code loads no `CLAUDE.md` there ([Q10](decisions/Q10.md)).
   - It runs by hand before tagging and is not in CI.

**Why these seams:** each one is the public boundary its consumer sees: the files a repo gets, the decision Claude Code gets from a hook, and what `/plugin install` gets.

**What a good test is here:** it asserts files, allow or deny decisions, and listed commands, not internals.

**Prior art:** the consumer roundtrip test and the skill-name check.

## Trade-offs (decided)

| Decision | Chose | Rejected | Why |
|---|---|---|---|
| Target | Claude Code only | Dual-target via `AGENTS.md` | One user, who no longer runs Cursor ([Q1](decisions/Q1.md)) |
| Distribution | One plugin, `10x` | `npx skills`; a plugin per pack | Claude Code doesn't read `~/.agents/skills`. One plugin means one manifest, one version, and stable names ([Q2](decisions/Q2.md), [Q8](decisions/Q8.md)) |
| Release | Port and redesign together | Port-only first | The namespace change rewrites every `/skill` reference anyway ([Q4](decisions/Q4.md)) |
| Router | `CLAUDE.10x.md` plus one import line | Router skill; `.claude/rules/10x.md`; regions in `CLAUDE.md` | Every session needs it, each file has one owner, and the source stays visible ([Q10](decisions/Q10.md)) |
| Work-clone `AGENTS.md` | Import it too | Leave it unread | `CLAUDE.local.md` would otherwise hide the team file ([Q11](decisions/Q11.md)) |
| Plan step | Normal mode: writes the manifest, gated mechanically | Plan mode | Plan mode can't write the manifest ([Q6](decisions/Q6.md)) |
| Guardrail placement | The plugin's own hook config, with `agent_type` and a session marker | Agent or skill frontmatter | Plugin agents ignore `hooks`, and `disallowed-tools` lasts one turn ([Q12](decisions/Q12.md)) |
| Loop owner in a program | A story-lead per story | The program-lead runs every loop; a lead per feature | Review rounds filled the program-lead's context. Most programs are one feature with many stories ([Q13](decisions/Q13.md)) |
| Integration fixes | A fresh integrator per wave that only merges; the program-lead launches the remediator | One integrator, resumed across waves, that is also the program fixer (today) | A resumed integrator collects every wave's context, and two near-identical fixer prompts become one ([Q13](decisions/Q13.md)) |
| Models | Opus for the story-lead, review-lead, correctness-reviewer, and remediator; sonnet for the rest | Opus everywhere; a sonnet remediator that escalates to opus | Opus where judgment decided the outcome in the runs, sonnet for the high-volume work. Escalation rules add a lot to save a little ([Q14](decisions/Q14.md)) |
| Review axes | Correctness / Spec / Conventions | Standards / Spec | Standards was a bug finder in practice, and conventions gated only on written rules ([Q9](decisions/Q9.md)) |
| Upgrade | Delete what the pack wrote and list the rest | Leave dead files; a `--drop-cursor` flag | Stale rules mislead ([Q7](decisions/Q7.md)) |

## Open questions

Settled by experiment on 2026-12-14 ([claude-facts.md](claude-facts.md) §11):

- **CP-P1, search in a work clone:** the excluded `context/` is reachable. The 2.1.346 build has no Grep or Glob tool. Claude searches through Bash, where `grep -r` and `find` see `context/`, and a plain `rg` misses it unless an `.ignore` holds `!/context/`. Init therefore writes that `.ignore` in work clones as insurance. `git worktree add` worktrees have no `context/`, and `.worktreeinclude` does not apply to them, so launch slots carry the absolute context root.
- **CP-P2, hooks and nesting:** `agent_type` is `10x:<agent>`, and the main session sends none. Subagent calls carry the parent's `session_id`. Two nesting levels work with plugin agents. Skill-frontmatter hooks cover only the main session, outlive the skill, and are lost on `--resume`, so the session marker stays ([Q12](decisions/Q12.md)).

Deferred:

- Two different bug reviewers, the resolution rate per axis, and turning repeated rejections into rule lines. Revisit when `events.log` from Claude runs gives evidence ([Q9](decisions/Q9.md)).
- Unattended `claude -p` program runs with a seeded permission allowlist, `PreCompact` logging, and per-run port allocation in a `WorktreeCreate` hook. Revisit after the first Claude program run.
- The Workflow tool for program mode. Revisit with `events.log` evidence ([opportunities.md](opportunities.md) §8).
- User-path acceptance: an ac-tester agent that walks the ACs marked "needs user-path verification" at the end of a run, with evidence under `.runs/<id>/`. Deferred 2026-12-14 as an add-on on top of the program process; until then those ACs are follow-ups in the summary. Open when revisited: ACs with no UI (Playwright, or the real entry point through Bash), whether a verified failure goes to the remediator or only to the summary, and who starts the app on which port ([Q9](decisions/Q9.md)).
- A per-story model override in the manifest or ticket, for example opus for the builder on a stateful story. Revisit when a Claude run shows sonnet builders struggling ([Q14](decisions/Q14.md)).
- Seeding path-scoped `.claude/rules/` for repo standards. Revisit when a consumer has a standards file to convert.

## Success criteria

- **Package:**
  - `claude plugin validate` passes.
  - Installed from this repo's marketplace at a tag, `10x` lists `/10x:implement`, `/10x:program`, and `/10x:review`. It lists no `10x-engineer`, `code-review`, or `multi-agent-implement`.
  - The package check passes:
    - only the story-lead preloads `implement`, and no agent preloads `program` or `review`;
    - the reviewer definitions grant no Edit or Write;
    - every plugin agent declares the `model:` listed in Q14.
  - ~~The Cursor-term grep over skills, README, and REFERENCES returns nothing outside upgrade's migration code.~~ Removed 2026-12-15 at the user's request: Cursor is fully cut, so no guard tooling searches for Cursor terms.
- **Roundtrip tests pass in CI and assert:**
  - **Personal init:** `CLAUDE.10x.md`, `@CLAUDE.10x.md` in `CLAUDE.md`, and the entries in `.gitignore`.
  - **Work init:** the line in `CLAUDE.local.md` and the entries in `.git/info/exclude`. `.gitignore` is byte-identical.
  - **`AGENTS.md` case:** `@AGENTS.md` is added to `CLAUDE.local.md`.
  - **Re-running init:** the import line is not duplicated, and user content is unchanged.
  - ~~**No Cursor or graft output:** no `.cursor/`, `.cursorignore`, `.mcp.json`, or graft text anywhere.~~ Removed 2026-12-15 at the user's request: Cursor is fully cut, so no guard tooling searches for Cursor terms.
  - ~~**Upgrading a Cursor fixture:**~~ Superseded 2026-12-15: the migration and its tests were removed.
    - ~~The notes are under the import, and the pack files listed in Q7 are gone.~~
    - ~~Other `.cursor/` files are untouched and listed.~~
    - ~~The config has no `packs` and no `graft`, and `pack` is bumped.~~
    - ~~`HEAD` and the index are unchanged.~~
  - ~~**Upgrading a Quota-shaped fixture:** the pack rule, `10x-<slug>`, and the copied catalog skills are gone. The repo's own skills are untouched and listed.~~ Superseded 2026-12-15.
- **Hook tests pass for each guardrail row:**
  - Each refused command is refused in its context and allowed outside it.
  - `git status`, `git log`, and `git branch --list` are allowed under the plan gate.
  - A marker from another `session_id` has no effect.
- **In a `/10x:program run` log:**
  - Every builder, story-round reviewer, and story-branch remediator is launched by a story-lead, never by the program-lead.
  - Each wave has its own integrator launch.
  - Every program-branch fix comes from a remediator the program-lead launched (integration, smoke) or the review-lead launched (final review). The final review's reviewers and remediator are launched by the review-lead, never by the program-lead.
- **Dogfood:**
  - This repo has no `.cursor/` and no `.cursorignore`.
  - release-please excludes no `.cursor` path.
  - A headless session here shows the `CLAUDE.10x.md` text and the `/10x:` commands.
  - One `/10x:implement` run on a ticket here ends with three-axis reviews in its `events.log`.

## Out of scope

- Running upgrade in real consumer repos (Quota, Jarvis, braid, and others). The release ships upgrade, tested on fixtures, and each consumer is migrated by hand after the tag.
- Release planning and a release date. Ship when ready.
- Changes to the `context/` contract, statuses, ticket dirs, or decision policy.
- Claude Code auto-memory. `CLAUDE.10x.md` says ticket state does not go there, and nothing more.

## References

- [INDEX.md](INDEX.md): decisions and draft slices.
- Decisions: [Q1](decisions/Q1.md), [Q2](decisions/Q2.md), [Q4](decisions/Q4.md), [Q5](decisions/Q5.md), [Q6](decisions/Q6.md), [Q7](decisions/Q7.md), [Q8](decisions/Q8.md), [Q9](decisions/Q9.md), [Q10](decisions/Q10.md), [Q11](decisions/Q11.md), [Q12](decisions/Q12.md), [Q13](decisions/Q13.md), [Q14](decisions/Q14.md).
- Notes: [inventory.md](inventory.md), [claude-facts.md](claude-facts.md), [opportunities.md](opportunities.md), [review-evaluation.md](review-evaluation.md), [review-comparison.md](review-comparison.md).
- Claude Code docs, checked 2026-12-14:
  - [sub-agents](https://code.claude.com/docs/en/sub-agents.md): plugin agents ignore `hooks`, `mcpServers`, and `permissionMode`.
  - [skills](https://code.claude.com/docs/en/skills.md): `disallowed-tools` holds for the invoking turn.
  - [hooks](https://code.claude.com/docs/en/hooks.md): `agent_type` and `agent_id` are in the hook input.
  - [tools-reference](https://code.claude.com/docs/en/tools-reference.md): Grep respects `.gitignore`; Glob doesn't by default. The 2.1.346 native build has neither tool (tested 2026-12-14).
