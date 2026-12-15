---
feature: claude-port
---

```yaml
doing: null
in_review: [CP-01, CP-02, CP-03, CP-04, CP-05, CP-06, CP-07, CP-08, CP-09, CP-10, CP-11, CP-12, CP-13 (integrated on program/claude-port 4fdda5a, merged into feat/claude-port 359696d; done after merge to main)]
next: [release check (release-check.md), then merge to main; the next /10x:implement or /10x:program plan closes CP-01..CP-13 (Q15)]
done: [13 tickets published 2026-12-14, CP-P1 and CP-P2 experiments 2026-12-14 (claude-facts.md §11), ac-tester deferred 2026-12-14 (Q9), prd.md signed off 2026-12-14 (Q11–Q14 added), grill 2026-12-14: Q4 and Q6–Q10 recorded, Q2 and Q5 updated]
parked: []
blocked: []
note: Tickets under tickets/. Waves and critical path in INDEX.md.
```

## Success criteria evidence (CP-13)
  
Pointers are CI steps in `.github/workflows/ci.yml` (job `skills` unless named), test files under `scripts/`, commit SHAs on `program/claude-port`, or the smoke path `/private/tmp/10x-smoke/2026-12-14-claude-port/` (may be gone after a reboot). `needs-human` items are the ones only you can run; the exact steps are in [release-check.md](release-check.md).

**Package**

- [x] `claude plugin validate` passes. CI job `plugin`, step "validate plugin and marketplace manifests" (CP-01, 3392106). Run on the CP-13 tree: "Validation passed with warnings", one warning, that the repo's own `CLAUDE.md` at the plugin root is not loaded as plugin context.
- [x] Installed from the marketplace at a pinned ref, `10x` lists `/10x:implement`, `/10x:program`, `/10x:review` and none of the retired names, on a fixture. Marketplace add at tag `v9.9.9-smoke` on a bare clone of `program/claude-port` (f172076), install into an isolated config: `CP-13/details.txt`, `CP-13/list.txt`, `CP-13/cfg/plugins/known_marketplaces.json` (records `ref`). A `claude -p --plugin-dir` session on a clone at that tag: `CP-13/slash_commands.txt`, `CP-13/session.jsonl`. The bare `code-review` entry in that list is Claude Code's own: `CP-13/session-no-plugin.jsonl` has it with no `10x` loaded.
  - [ ] **needs-human:** the same install into your own config from the GitHub ref. [release-check.md](release-check.md) section 1.
- [x] Package check: only the story-lead preloads `implement`, no agent preloads `program` or `review`, reviewers grant no Edit or Write, every agent declares its Q14 `model:`. Steps "SKILL.md name matches directory, agent definitions follow Q14" (`scripts/check-skills.py`, which runs `scripts/check-agents.py`) and "agent definition check self-test" (`scripts/test_check_agents.py`: `test_only_the_story_lead_preloads_implement`, `test_no_agent_preloads_program_or_review`, `test_reviewer_granting_edit_or_write_fails`, `test_agent_with_a_model_other_than_q14s_fails`). CP-07, 63b7abf.
- [x] ~~Cursor-term grep over skills, README and REFERENCES returns nothing outside upgrade's migration code.~~ Removed 2026-12-15 at the user's request: Cursor is fully cut, so no guard tooling searches for Cursor terms. The check (`scripts/check-cursor-terms.py`), its self-test, and the Cursor scan in `scripts/check-skill-refs.py` are gone.

**Roundtrip tests pass in CI and assert** (step "consumer roundtrip", `scripts/test_consumer_roundtrip.py`; CP-02 8d2afd8, CP-03 ac6cb1c, CP-09 04424cc)

- [x] Personal init: `test_personal_init`.
- [x] Work init, `.gitignore` byte-identical: `test_work_init`, `test_work_clone_leaves_tracked_ignore_alone`.
- [x] `AGENTS.md` case: `test_work_clone_with_team_agents_file`.
- [x] Re-running init: `test_rerun_keeps_user_content_and_adds_import_once`.
- [x] ~~No Cursor or graft output.~~ Removed 2026-12-15 at the user's request: Cursor is fully cut, so no guard tooling searches for Cursor terms. `test_no_cursor_or_graft_output` and `test_init_sources_have_no_cursor_terms` are gone.
- [x] ~~Upgrading a Cursor fixture, including `HEAD` and the index unchanged: `test_upgrade_moves_cursor_notes_and_deletes_pack_files`, `test_upgrade_migrates_cursor_config`.~~ Superseded 2026-12-15: the three consumers were migrated once, and the migration code and these tests were removed at the user's request.
- [x] ~~Upgrading a Quota-shaped fixture: `test_upgrade_moves_a_hand_ported_layout`.~~ Superseded 2026-12-15: removed with the migration code, at the user's request.

**Hook tests pass for each guardrail row** (steps "PreToolUse guardrail hook" and "plan and lead markers"; CP-08 9655908, CP-12 f172076)

- [x] Each refused command is refused in its context and allowed outside it. `scripts/test_pre_tool_use_hook.py`: `test_refused_commands_are_refused_for_every_plugin_agent_and_allowed_for_the_main_session`, `test_checkout_and_switch_are_refused_in_the_user_checkout`, `test_checkout_and_switch_are_allowed_in_a_story_or_program_worktree`, `test_plan_marker_refuses_the_agent_tool_and_branch_or_worktree_creation`, `test_lead_marker_refuses_edits_outside_runs_and_the_context_root`, `test_story_lead_may_edit_only_under_runs_and_the_context_root`.
- [x] `git status`, `git log` and `git branch --list` are allowed under the plan gate: the `PLAN_ALLOWED` cases in `test_plan_marker_refuses_the_agent_tool_and_branch_or_worktree_creation`.
- [x] A marker from another `session_id` has no effect: `test_a_marker_of_another_session_has_no_effect`; the skills write and clear the markers: `scripts/test_run_markers.py`.

**In a `/10x:program run` log**

- [x] On a fixture (CP-11 toy, 3 stories in 2 waves): every builder, story-round reviewer and story remediator launched by a story-lead, each wave with its own integrator, every program-branch edit from a remediator the program-lead launched. `CP-11/run3/launch-tree.txt`, `CP-11/run3/evidence/events.log`; read by `release-check-run.py program` (PASS clauses 1-6, 2026-12-14); the same checker fails a stream where the program-lead launches a builder, edits the program worktree, or skips a wave's integrator (`CP-13/neg/`).
  - [ ] **needs-human:** the same on a real run in this repo, with the installed plugin and its hooks. [release-check.md](release-check.md) section 3.

**Dogfood**

- [x] This repo has no `.cursor/` and no `.cursorignore`: `git ls-files '.cursor*'` is empty at f172076. Removed by the upgrade run, f6fef1b (CP-04).
- [x] release-please excludes no `.cursor` path: `release-please-config.json` has `exclude-paths: ["context"]` only.
- [x] A headless session here shows the `CLAUDE.10x.md` text and the `/10x:` commands: `claude -p --plugin-dir` in a clone at the tag, outside any scratchpad, quoted `# AI-native engineering (ai-native)` and `/10x:implement`, `/10x:program`, `/10x:review` (`CP-13/dogfood-session.jsonl`; earlier run, `CP-04/session1.jsonl`).
- [x] One `/10x:implement` run ends with three-axis reviews in its `events.log`, on a fixture (CP-06 toy): `CP-06/run2/evidence/runs/2026-12-14-T-01/events.log` (two rounds, three axes each, `green round=2`); read by `release-check-run.py implement` (PASS, 2026-12-14).
  - [ ] **needs-human:** the same on a ticket here, with the installed plugin. [release-check.md](release-check.md) section 2.

## Open after the run (2026-12-15)

Fixed on 2026-12-15, after the merge of `program/claude-port`: CP-01 AC2 reworded; Q7, Q10 and Q13 carve-outs recorded; seed ticket S00-01 rewritten and closed; init no longer recommends `/10x:implement S00-01`; manifest grades match the reviewers; plain-shell rule in every agent; the hook refuses `git stash`, forced `git branch`, and `reset --hard`, `restore` or `clean -f` in the user checkout, and holds lead redirects and `tee` inside worktrees to `.runs/` and the context root; final-review resume covers all five stop classes; `/10x:review` no longer points at `/10x:implement`; `disable-model-invocation` only on `ai-native-init`, `ai-native-upgrade` and `program`; the final-review nits.

2026-12-15: `/10x:ship-ticket` retired ([Q15](decisions/Q15.md)). A standalone `/10x:implement` and `/10x:program plan` now close merged `in_review` tickets first (`skills/implement/close-merged.md`).

Still open:

- An overengineering scan of the port (hook and test sizes first).
- Needs-human runs: [release-check.md](release-check.md) sections 1-3. Then delete the 13 `story/claude-port/CP-*` branches and `program/claude-port`.
- The rest of the nits: `.runs/2026-12-14-claude-port/scoreboard.md`, "Recorded, not fixed".
