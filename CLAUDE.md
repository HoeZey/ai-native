@CLAUDE.10x.md

# Project notes

This repo dogfoods the catalog. Its tickets are local (`board: markdown`, no tracker), its merge branch is `main`, and its decision policy is `preliminary_until_feature_merge`. S00 stays unshipped until its tickets merge.

## Glossary

Terms of this repo that no skill, `CLAUDE.10x.md` or `context/README.md` defines. Process detail lives under [`context/`](context/).

**Seam** — Public surface the behavior is observed through. Not every file in the diff.

**current vs ac** — Already true in the tree vs this ticket. Stops agents rebuilding what exists.

**sprint.yaml** — Source for one sprint: commitment, ranked pull-in, capacity, and dates. The agent edits this file. `sprint.md` next to it is generated and read-only. Not `plan.md`.

**Catalog Python** — Dev/CI tooling in this repo (uv, Ruff, pytest). Not a runtime for consumer `init.py`.
