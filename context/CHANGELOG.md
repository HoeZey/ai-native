# Changelog

## Unreleased

### Added

- **features layout**: specs live under `features/<feature>/`; sprint schedule lives under `sprint-planning/`. Preliminary decisions stay editable until the feature merges.
- **CP-01**: Install `10x` from this repo's marketplace
- **CP-02**: Init writes `CLAUDE.10x.md` and one import line, and no Cursor files
- **CP-03**: Upgrade moves a Cursor-layout consumer to `CLAUDE.10x.md`
- **CP-04**: Dogfood: this repo runs on the plugin and `CLAUDE.10x.md`
- **CP-05**: Every skill names its next `/10x:` command, and none talks Cursor
- **CP-06**: `/10x:implement KEY [KEY…]` runs the build, review and remediate loop until green
- **CP-07**: `/10x:review <PR|branch>` gives a three-axis report from the reviewer agents
- **CP-08**: Plugin agents can't push, remove worktrees, or switch the user's checkout, and the story-lead can't edit code
- **CP-09**: Upgrade moves a hand-ported Claude layout to `CLAUDE.10x.md`
- **CP-10**: `/10x:program plan` writes the manifest and stops
- **CP-11**: `/10x:program run <manifest>` runs a story-lead per story and a fresh integrator per wave
- **CP-12**: `/10x:program plan` can't branch or launch agents, and a lead session can't edit code
- **CP-13**: Release check: `10x` installs from a tag and runs its own loop on this repo
- **CP-14**: A review-lead runs the final program review, and its later rounds review only the fixes

### Changed

### Fixed
