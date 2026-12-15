# Changelog

## [3.0.0](https://github.com/HoeZey/ai-native/compare/v2.0.0...v3.0.0) (2026-12-15)


### ⚠ BREAKING CHANGES

* retire ship-ticket; implement and program plan close merged tickets first
* rename ai-native-init and ai-native-upgrade to init and upgrade
* **program:** the multi-agent-implement skill is retired. /10x:program run replaces its program mode, and /10x:implement replaces its ticket mode.
* **implement:** the old solo implement is retired. implement no longer builds hands-on in one session and no longer has a no-subagents mode; it runs the story loop with the builder and remediator agents.
* **review:** the code-review skill is retired. Use /10x:review.
* **upgrade:** `init.py --upgrade` is gone. Run `/10x:ai-native-upgrade` (skills/ai-native-upgrade/scripts/upgrade.py), which now holds the upgrade logic, and upgrade deletes the Cursor files the pack wrote.
* **skills:** the 10x-engineer skill is retired, and skills are referenced and invoked as /10x:<skill> instead of /<skill> or /10x-<skill>.
* **init:** init no longer accepts --packs or --tools graft, and no longer writes the Cursor adapter, rules, .cursorignore or .cursor/mcp.json; it writes CLAUDE.10x.md and one import line instead.

### Features

* **hooks:** gate /10x:program plan and the leads with a per-session marker (CP-12) ([f172076](https://github.com/HoeZey/ai-native/commit/f172076427cbd9cbf407ad252e92b8f9bc086dc0))
* **hooks:** refuse push, worktree remove and user-checkout switches for plugin agents, and story-lead edits outside .runs and context (CP-08) ([9655908](https://github.com/HoeZey/ai-native/commit/9655908f42d1826c1202bc6bb3680fda90b1e772))
* **implement:** rewrite implement as the story loop, add builder and remediator agents (CP-06) ([08ab68f](https://github.com/HoeZey/ai-native/commit/08ab68f3c6fcd829599f4f7ee4ba2b347329e1f0))
* **init:** write CLAUDE.10x.md and one import line, no Cursor or graft output (CP-02) ([8d2afd8](https://github.com/HoeZey/ai-native/commit/8d2afd82ff79d026ab25ef8e6c289a2ab8428f18))
* **plugin:** ship 10x as a Claude Code plugin from this repo's marketplace (CP-01) ([3392106](https://github.com/HoeZey/ai-native/commit/3392106a9e45c0af4d554c0984a5015568b831ec))
* **program:** add /10x:program plan, which writes the manifest and stops (CP-10) ([b8f06ee](https://github.com/HoeZey/ai-native/commit/b8f06eec3fc3598d577ab510d12d8204e6c3257c))
* **program:** add /10x:program run with a story-lead per story and a fresh integrator per wave, retire multi-agent-implement (CP-11) ([00c0ef7](https://github.com/HoeZey/ai-native/commit/00c0ef750145baee39758c22e92100f341d427ee))
* retire ship-ticket; implement and program plan close merged tickets first ([a77f48c](https://github.com/HoeZey/ai-native/commit/a77f48c20168b21df12e8e64fe694707747fe77f))
* **review:** add /10x:review and three read-only reviewer agents, retire code-review (CP-07) ([63b7abf](https://github.com/HoeZey/ai-native/commit/63b7abf1515e9621a5ca967f144624686204b11c))
* **skills:** name the next /10x: command at each phase end and retire 10x-engineer (CP-05) ([38ef74c](https://github.com/HoeZey/ai-native/commit/38ef74c7a74d31b917779c690f27f5f78c400128))
* **upgrade:** move a Cursor-layout consumer onto CLAUDE.10x.md (CP-03) ([ac6cb1c](https://github.com/HoeZey/ai-native/commit/ac6cb1c0affa2dd3295fb16b28b76093d820bfa8))
* **upgrade:** move a hand-ported .claude layout onto CLAUDE.10x.md (CP-09) ([04424cc](https://github.com/HoeZey/ai-native/commit/04424ccc1c2920d4d36d8edbe4a0bc6f3fc5e748))


### Bug Fixes

* **agents:** run commands from the worktree or with git -C, never cd chained before them (CP-06 follow-through) ([62382ac](https://github.com/HoeZey/ai-native/commit/62382ac285eaae6acef6899184e0c1ca8e4f573c))
* **claude-port:** close post-run follow-ups ([df122eb](https://github.com/HoeZey/ai-native/commit/df122eb81fb24ac11d7ae83f910d1a2f55317112))
* **claude-port:** retire trail tool, fix in_review and PRD contradictions, drop Cursor-term checks ([b40c1fb](https://github.com/HoeZey/ai-native/commit/b40c1fb715241ac682282b3276138711689fe6f4))
* **claude-port:** treat env -C as an unknown directory in the guardrail hook ([b2d17c2](https://github.com/HoeZey/ai-native/commit/b2d17c23e8932a3a41d85e25287b7f8d0cbae7a1))
* **init:** name the slug in the CLAUDE.10x.md heading and only real config keys (CP-02 follow-through) ([d646fa9](https://github.com/HoeZey/ai-native/commit/d646fa919389e4e775ab8d67d5f8e88c7a0dad09))


### Code Refactoring

* rename ai-native-init and ai-native-upgrade to init and upgrade ([e041fef](https://github.com/HoeZey/ai-native/commit/e041fef659229f45add2848d4d6200842e579fee))

## [2.0.0](https://github.com/HoeZey/ai-native/compare/v1.2.0...v2.0.0) (2026-11-11)


### ⚠ BREAKING CHANGES

* /long-running is now /multi-agent-implement plan|run. Remove the old long-running install.

### Features

* rename long-running to multi-agent-implement and make it the default build step ([3884f50](https://github.com/HoeZey/ai-native/commit/3884f504ddd4ad4511bc22dabb3c433f9781a12c))


### Bug Fixes

* let release-please bump the pack version in profile.py and .ai-native.yml ([98cdb73](https://github.com/HoeZey/ai-native/commit/98cdb730b857100dd311c67fc0c30675d7c5ac32))

## [1.2.0](https://github.com/HoeZey/ai-native/compare/v1.1.0...v1.2.0) (2026-10-23)


### Features

* close worktrees when implement, review, and long-running finish ([e8893f8](https://github.com/HoeZey/ai-native/commit/e8893f80d2f1bf9c41e70f52dcdb35a07887d4e0))


### Bug Fixes

* write the released catalog version into .ai-native.yml ([a1e54b0](https://github.com/HoeZey/ai-native/commit/a1e54b0bdc2b48d9744b1bceb46eb725dc8dfa1b))

## [1.1.0](https://github.com/HoeZey/ai-native/compare/v1.0.0...v1.1.0) (2026-10-05)


### Features

* plan sprints from sprint.yaml ([c523a13](https://github.com/HoeZey/ai-native/commit/c523a130df619fb0f20a4ccb58b441e84b4ebf45))

## 1.0.0 (2026-10-04)


### Features

* add selectable packs and feature-scoped decisions ([00110c7](https://github.com/HoeZey/ai-native/commit/00110c77d06c92265bbfd9292eb66d47b52a5b35))
* add selectable packs and feature-scoped decisions ([b4fe1b8](https://github.com/HoeZey/ai-native/commit/b4fe1b8b473dbfc7172f09191635b1ba64b6cf37))
* seed 10x catalog, context/ init, and release-please ([b4bef94](https://github.com/HoeZey/ai-native/commit/b4bef9441b337ece5a08d8e64801895b533ddabf))

## Changelog

Owned by release-please after the first tagged release. Do not hand-edit version headings on feature PRs.

## Unreleased

(release-please will move conventional commits here into a version section)
