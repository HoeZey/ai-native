---
feature: claude-port
---

# Release check: the three runs only you can do

CI and the fixtures cover everything else (see [progress.md](progress.md)). These three need your own Claude config and your own sessions, so no agent ran them. Do them in order, before tagging. Check results are the lines marked **Pass**.

`<REF>` is the release tag once release-please has tagged it. Before that it is any pushed branch or tag that holds the port: the marketplace pin takes any ref.

Fixture evidence for each, from this run, is under `/private/tmp/10x-smoke/2026-12-14-claude-port/` (it may be gone after a reboot).

## 1. Pinned install into your config (AC2)

```bash
claude plugin marketplace list                  # ai-native already there? claude plugin marketplace remove ai-native
claude plugin marketplace add HoeZey/ai-native#<REF>
claude plugin install 10x@ai-native
claude plugin marketplace list | grep -A1 ai-native
claude plugin details 10x
claude plugin details 10x | grep -E '10x-engineer|code-review|multi-agent-implement' || echo "no retired name"
```

Then, in the repo, from a new shell:

```bash
claude -p "say ok" --model haiku --output-format stream-json --verbose < /dev/null | python3 -c '
import sys, json
for line in sys.stdin:
    e = json.loads(line)
    if e.get("subtype") == "init":
        print(sorted(c for c in e["slash_commands"] if c.startswith("10x:")))'
```

**Pass:**
- `Source: GitHub (HoeZey/ai-native@<REF>)` in the marketplace list. (The `owner/repo#ref` shorthand is a GitHub source; `Source: Git (...)` is what a full clone URL prints.)
- The `Skills (...)` line of `details` names `implement`, `program`, `review`, and the grep prints `no retired name`. `Hooks (2)  SessionStart, PreToolUse` shows the guardrail hooks come with it.
- The printed list holds `10x:implement`, `10x:program`, `10x:review`, and no `10x:10x-engineer`, `10x:code-review`, `10x:multi-agent-implement`. A bare `/code-review` is Claude Code's own command and is there without `10x`.

**Record:** in [progress.md](progress.md), under **Package**, tick the `needs-human` box below "Installed from the marketplace at a pinned ref", and add the `Source: GitHub (...)` line and the `Skills (...)` and `Hooks (...)` lines of `claude plugin details 10x` as its evidence (or save that output to a file and point to it).

**Undo:** `claude plugin marketplace remove ai-native` (also uninstalls `10x`). To go back to following the default branch: `claude plugin marketplace add HoeZey/ai-native`, then `claude plugin install 10x@ai-native`.

## 2. `/10x:implement` on a ticket here (AC3)

Needs step 1 done and a checkout of this repo on a branch that holds the port (`git ls-files '.cursor*'` prints nothing). Opus is recommended for the session: it is the story-lead. Pick a tiny ticket, or use the throwaway pair below, which also serves step 3. Story branches start from `HEAD`, so commit the tickets first, on a throwaway branch.

```bash
git switch -c dogfood/release-check
mk() { d=context/features/dogfood/tickets/$1; mkdir -p "$d"; cat > "$d/INDEX.md" <<EOF
---
key: $1
type: story
parent: dogfood
status: todo
blocked_by: []
blocks: []
---

# $1: $2

**Title:** $2
**Type:** Story
**Parent:** dogfood
**From PRD:** [dogfood](../../prd.md#implementation-notes)
**Seam(s):** scratch/dogfood/$3.py

**What it delivers:** $2 in scratch/dogfood/$3.py.

**Scope (in):**
- scratch/dogfood/$3.py and scratch/dogfood/test_$3.py

**Scope (out):**
- Any other file

**Acceptance criteria:**
- [ ] AC1: $4
- [ ] AC2: $5

**Focused checks:** python3 -m unittest discover -s scratch/dogfood

**Blocked by:** none
EOF
}
mk DF-01 slugify slug 'slugify("Hello, World!") returns "hello-world"' 'slugify("") returns ""'
mk DF-02 clamp clamp 'clamp(5, 0, 3) returns 3 and clamp(-1, 0, 3) returns 0' 'clamp(1, 3, 0) raises ValueError'
F=context/features/dogfood
printf '# PRD: dogfood\n\n## Implementation notes\n\n- Plain functions, standard library only, under scratch/dogfood/.\n\n## Testing / seams\n\n1. Unit tests call the public functions.\n' > $F/prd.md
printf -- '---\nfeature: dogfood\nphase: implement\nskill: implement\n---\n\n# Feature: dogfood\n\nThrowaway. PRD: [prd.md](prd.md).\n' > $F/INDEX.md
printf '# Progress: dogfood\n\n| Ticket | Status |\n|---|---|\n| DF-01 | todo |\n| DF-02 | todo |\n' > $F/progress.md
git add $F && git commit -qm "chore: throwaway dogfood tickets"
```

In a new `claude` session in the repo: `/10x:implement DF-01`. When it ends:

```bash
python3 context/features/claude-port/release-check-run.py implement .runs/$(date +%F)-DF-01/events.log
```

(Run ids are `<yyyy-mm-dd>-<KEY>`: use the day it ran.)

**Pass:** one `round N: correctness, spec, conventions` line per round, then `PASS three-axis reviews in every one of N rounds; green round=N; run end`. The same lines are in the log: `grep -E ' launch 10x:(correctness|spec|conventions)-reviewer ' .runs/<run-id>/events.log`.

Fixture: `CP-06/run2/evidence/runs/2026-12-14-T-01/events.log` (two rounds, three axes each) passes the same check.

**Record:** in [progress.md](progress.md), under **Dogfood**, tick the `needs-human` box below the `/10x:implement` fixture line, with the run's `.runs/<run-id>/events.log` path and the checker's `PASS` line as its evidence. Do it before the undo below, which deletes that `.runs/` folder.

## 3. `/10x:program run` here (AC4)

Same branch, same two tickets (they are independent, so one wave and one integrator). Plan interactively, then run headless so the stream records who launched what. The run is yours to budget: `--max-budget-usd` caps it. Opus is the recommended program-lead model.

```bash
claude   # in the repo; type: /10x:program plan dogfood   (it writes .runs/<run-id>/manifest.md, prints the path, and stops)
R=$(git rev-parse --show-toplevel); M=.runs/<run-id>/manifest.md
claude -p "/10x:program run $M" --model opus --permission-mode acceptEdits --output-format stream-json --verbose \
  --max-budget-usd 30 --add-dir "$R.worktrees" \
  --allowedTools "Bash(git:*),Bash(python3:*),Bash(cd:*),Bash(date:*),Bash(echo:*),Bash(shasum:*),Bash(sha256sum:*),Bash(ls:*),Bash(cat:*),Bash(mkdir:*),Bash(grep:*),Bash(find:*),Bash(wc:*),Bash(head:*),Bash(tail:*),Bash(sed:*),Bash(test:*),Bash(pwd:*),Skill,SendMessage" \
  < /dev/null > /tmp/dogfood-program.jsonl
python3 context/features/claude-port/release-check-run.py program /tmp/dogfood-program.jsonl .runs/<run-id>/events.log
```

The hooks come with the installed plugin (step 1), so they are live. A refused call reads `10x guardrail:` in the stream: `grep -c '10x guardrail' /tmp/dogfood-program.jsonl`. A clean run may show none; the hook tests in CI cover each refusal.

**Pass:** `PASS clauses 1-6`, with `integrator waves [1]`. The clauses: builders only from story-leads; reviewers from story-leads, or the program-lead's final review; remediators from story-leads (story branch) or the program-lead (program branch); story-leads launch nothing else; one integrator per wave; every Edit or Write in the program worktree from a program-lead remediator or the integrator. Also read the program branch itself, since a file written through Bash is not seen: `git log --format='%h %s' <delivery-base>..program/dogfood` should hold the integrator's squashes and the remediator's fix commits, nothing else.

If the run ends without clearing its marker, the final status prints the `rm -f` command to run.

Fixture: `CP-11/run3/stream.jsonl` and `evidence/events.log` pass the same check (3 story-leads, 2 integrators for 2 waves, program remediator edits only).

**Record:** in [progress.md](progress.md), under **In a `/10x:program run` log**, tick the `needs-human` box, with the stream file (`/tmp/dogfood-program.jsonl`), the `.runs/<run-id>/events.log` path and the checker's `PASS clauses 1-6` line as its evidence. Do it before the undo below, which deletes both files; keep copies elsewhere if you want the pointers to stay live.

**Undo (after both runs):**

```bash
git worktree list                               # the runs close their own; a leftover: git worktree remove <path> (refuses if it is not clean)
git switch <your branch>
git worktree prune                              # drops entries whose folder is gone, so their branches can be deleted
for b in $(git branch --list --format='%(refname:short)' dogfood/release-check 'story/DF-*' 'story/dogfood/*' 'program/dogfood'); do
  git branch -D "$b"
done
rm -rf .runs/*-DF-01 .runs/<program run-id> /tmp/dogfood-program.jsonl   # .runs/ is local and untracked
```
