#!/usr/bin/env python3
"""Read a dogfood run for the claude-port release check (CP-13, AC3 and AC4).

  python3 release-check-run.py implement <events.log>
  python3 release-check-run.py program <stream.jsonl> <events.log>

implement: reads a standalone `/10x:implement` run's events.log. PASS when every
  review round launches the correctness, spec and conventions reviewers once each,
  and the log ends `green round=N` (N a round that had all three), then `run end`.

program: reads the `claude -p --output-format stream-json --verbose` stream of a
  `/10x:program run` and the run's events.log (the program-lead's log). The stream
  says who launched what: a launch with no parent is the program-lead's, a launch
  with a parent tool_use id is that subagent's. PASS clauses:
  1. Every builder is launched by a story-lead.
  2. Every reviewer is launched by a story-lead (a story round) or by the program-lead
     in a final review, and the program-lead's reviewer launches equal the events.log
     `final round` lines.
  3. Every remediator is launched by a story-lead (story branch) or by the program-lead
     (program branch), and the program-lead's equal the `remediator mode=program` lines.
  4. Story-leads launch only builders, reviewers and remediators. The program-lead
     launches only story-leads, integrators, remediators and final reviewers.
  5. One integrator launch per wave: each `launch 10x:integrator wave=N` is unique, and
     every wave with an accepted story has one.
  6. Every Edit, Write, MultiEdit or NotebookEdit under the program worktree comes from a
     remediator the program-lead launched or from an integrator (conflict resolution).
     A file written through Bash is not seen here: read `git log` on the program branch.
"""

from __future__ import annotations

import collections
import json
import re
import sys

AXES = ("correctness", "spec", "conventions")
REVIEWERS = {f"{a}-reviewer" for a in AXES}
WRITE_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")


def read_lines(path: str) -> list[str]:
    with open(path, encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f if line.strip()]


def implement(log: str) -> int:
    lines = read_lines(log)
    rounds: dict[int, list[str]] = collections.defaultdict(list)
    green = None
    for line in lines:
        m = re.search(r" launch 10x:(correctness|spec|conventions)-reviewer round=(\d+)", line)
        if m:
            rounds[int(m.group(2))].append(m.group(1))
        m = re.search(r" green round=(\d+)", line)
        if m:
            green = int(m.group(1))
    for n in sorted(rounds):
        print(f"round {n}: {', '.join(rounds[n])}")
    problems = []
    if not rounds:
        problems.append("no reviewer launch in the log")
    for n, axes in sorted(rounds.items()):
        if sorted(axes) != sorted(AXES):
            problems.append(f"round {n} launched {sorted(axes)}, not one of each axis")
    if green is None:
        problems.append("no `green round=N` line")
    elif green not in rounds:
        problems.append(f"green round={green} had no reviewer launches")
    if not lines or not lines[-1].endswith(" run end"):
        problems.append("the log does not end with `run end`")
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print(f"PASS three-axis reviews in every one of {len(rounds)} rounds; green round={green}; run end")
    return 1 if problems else 0


def program(stream: str, log: str) -> int:
    calls: dict[str, dict] = {}
    order: list[str] = []
    writes: list[tuple[str | None, str, str]] = []
    for line in read_lines(stream):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") != "assistant":
            continue
        parent = e.get("parent_tool_use_id")
        for c in e["message"].get("content", []):
            if c.get("type") != "tool_use":
                continue
            if c["name"] in ("Agent", "Task"):
                calls[c["id"]] = {"type": c["input"].get("subagent_type"), "launcher": parent, "desc": c["input"].get("description")}
                order.append(c["id"])
            elif c["name"] in WRITE_TOOLS:
                writes.append((parent, c["name"], c["input"].get("file_path") or c["input"].get("notebook_path") or ""))

    def short(t: str | None) -> str:
        return (t or "?").split(":")[-1]

    def actor(parent: str | None) -> str:
        return "program-lead" if parent is None else short((calls.get(parent) or {}).get("type"))

    launches = [(actor(calls[i]["launcher"]), short(calls[i]["type"])) for i in order]
    print("== launches (launcher -> launched)")
    for (who, what), n in sorted(collections.Counter(launches).items()):
        print(f"  {who:13s} -> {what:22s} x{n}")

    log_lines = read_lines(log)
    final = sum(1 for x in log_lines if re.search(r" launch 10x:\w+-reviewer final round=", x))
    prog_rem = sum(1 for x in log_lines if " launch 10x:remediator mode=program " in x)
    int_waves = [int(m.group(1)) for x in log_lines if (m := re.search(r" launch 10x:integrator wave=(\d+) ", x))]
    wave, accepted = None, set()
    for x in log_lines:
        if m := re.search(r" claim wave=(\d+) ", x):
            wave = int(m.group(1))
        elif re.search(r" accept \S+ head=", x) and wave is not None:
            accepted.add(wave)
    worktree = next((m.group(1) for x in log_lines if (m := re.search(r" preflight ok .*program_worktree=(\S+)", x))), "")

    by = collections.Counter(launches)
    lead_reviewers = sum(n for (w, t), n in by.items() if w == "program-lead" and t in REVIEWERS)
    problems = []
    if not any(t == "builder" for _, t in launches):
        problems.append("1. no builder launch in the stream")
    problems += [f"1. a builder was launched by {w}" for w, t in launches if t == "builder" and w != "story-lead"]
    problems += [f"2. a reviewer was launched by {w}" for w, t in launches if t in REVIEWERS and w not in ("story-lead", "program-lead")]
    if lead_reviewers != final:
        problems.append(f"2. program-lead launched {lead_reviewers} reviewers, events.log has {final} `final round` lines")
    problems += [f"3. a remediator was launched by {w}" for w, t in launches if t == "remediator" and w not in ("story-lead", "program-lead")]
    if by.get(("program-lead", "remediator"), 0) != prog_rem:
        problems.append(f"3. program-lead launched {by.get(('program-lead', 'remediator'), 0)} remediators, events.log has {prog_rem} `mode=program` lines")
    story_ok = {"builder", "remediator"} | REVIEWERS
    problems += [f"4. story-lead launched {t}" for w, t in launches if w == "story-lead" and t not in story_ok]
    lead_ok = {"story-lead", "integrator", "remediator"} | REVIEWERS
    problems += [f"4. program-lead launched {t}" for w, t in launches if w == "program-lead" and t not in lead_ok]
    if by.get(("program-lead", "integrator"), 0) != len(int_waves) or len(set(int_waves)) != len(int_waves):
        problems.append(f"5. integrator launches {by.get(('program-lead', 'integrator'), 0)} vs events.log waves {int_waves} (one per wave, each once)")
    problems += [f"5. wave {w} has an accepted story and no integrator" for w in sorted(accepted - set(int_waves))]
    if not worktree:
        problems.append("6. events.log has no `preflight ok ... program_worktree=` line")
    inside = [(p, n, f) for p, n, f in writes if worktree and f.startswith(worktree.rstrip("/") + "/")]
    for parent, name, f in inside:
        who = actor(parent)
        launcher = actor(calls[parent]["launcher"]) if parent in calls else "?"
        if not (who == "integrator" or (who == "remediator" and launcher == "program-lead")):
            problems.append(f"6. {name} in the program worktree by {who} (launched by {launcher}): {f}")
    print(f"\nfinal-review reviewers {final}; program remediations {prog_rem}; integrator waves {int_waves}; accepted waves {sorted(accepted)}")
    print(f"writes under the program worktree: {len(inside)} ({dict(collections.Counter(actor(p) for p, _, _ in inside))})")
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print("PASS clauses 1-6")
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "implement":
        return implement(argv[1])
    if len(argv) == 3 and argv[0] == "program":
        return program(argv[1], argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
