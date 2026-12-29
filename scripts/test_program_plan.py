#!/usr/bin/env python3
"""Self-check for the `/10x:program plan` step's template and its reads.

Run: python3 scripts/test_program_plan.py

A headless session refuses a Read outside the session's working folder, and the
plugin folder is outside every consumer repo. So a skill may only Read a
supporting file that sits in its own folder and that its frontmatter
pre-approves with an absolute rule, `Read(/${CLAUDE_SKILL_DIR}/<file>)` (the
leading `/` makes `//<abs path>`). The behaviour itself is shown by the
headless smoke; this keeps the files in the shape that smoke proved.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
PLAN = SKILLS / "program-plan"
TEMPLATE = PLAN / "manifest-template.md"
SKILL_DIR_REF = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/([^\s`)\"']+)")


def frontmatter(text: str) -> str:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return m.group(1) if m else ""


def read_rules(front: str) -> list[str]:
    m = re.search(r"^allowed-tools:(.*(?:\n[ \t-].*)*)", front, re.M)
    return re.findall(r"Read\(([^)]*)\)", m.group(1)) if m else []


def body(text: str) -> str:
    m = re.match(r"---\n.*?\n---\n", text, re.S)
    return text[m.end():] if m else text


def test_every_skill_dir_read_is_in_the_folder_and_pre_approved():
    for skill_md in sorted(SKILLS.glob("*/SKILL.md")):
        text = skill_md.read_text(encoding="utf-8")
        refs = set(SKILL_DIR_REF.findall(body(text)))
        rules = read_rules(frontmatter(text))
        for rel in refs:
            where = f"{skill_md.parent.name}: ${{CLAUDE_SKILL_DIR}}/{rel}"
            assert ".." not in Path(rel).parts, f"{where} leaves the skill folder"
            assert (skill_md.parent / rel).is_file(), f"{where} does not exist"
            assert f"/${{CLAUDE_SKILL_DIR}}/{rel}" in rules, (
                f"{where} has no `Read(/${{CLAUDE_SKILL_DIR}}/{rel})` in allowed-tools"
            )


def test_plan_step_reads_the_template_from_its_own_folder():
    text = (PLAN / "SKILL.md").read_text(encoding="utf-8")
    assert "${CLAUDE_SKILL_DIR}/manifest-template.md" in body(text)
    assert "/${CLAUDE_SKILL_DIR}/manifest-template.md" in read_rules(frontmatter(text))
    assert "disallowed-tools: Agent" in frontmatter(text), "the plan guard stays"
    assert TEMPLATE.is_file()


def test_template_is_only_the_manifest():
    text = TEMPLATE.read_text(encoding="utf-8")
    first = text.lstrip().split("\n", 1)[0]
    assert first.startswith("# Manifest") and "template" not in first.lower(), first
    for phrase in ("Replace every", "fill this template", "During `/10x:program plan`", "{slot}"):
        assert phrase not in text, f"plan-step instruction left in the template: {phrase!r}"
    filled = re.sub(r"\{[^{}\n]+\}", "x", text)
    assert not re.search(r"\{[^{}\n]+\}", filled), "a slot survives a full fill"
    for heading in ("## Identity", "## Git", "## Board", "## Checks", "## Protected and allowed",
                    "## Agent", "## Fix forward and completion", "## Notes"):
        assert heading in filled
    assert "| blocked_by | wave |" in filled


def test_no_file_points_at_the_old_template_path():
    assert not (SKILLS / "program" / "manifest-template.md").exists()
    for path in sorted(SKILLS.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        assert "../program/manifest-template.md" not in text, path
        assert "program/manifest-template.md" not in text.replace("program-plan/manifest-template.md", ""), path


def test_program_run_is_written_and_the_program_skill_still_launches_agents():
    text = (SKILLS / "program" / "SKILL.md").read_text(encoding="utf-8")
    front = frontmatter(text)
    assert "disallowed-tools" not in front, "it would block `run`, which launches agents"
    assert "Skill(10x:program-plan)" in front, "plan keeps routing through the plan skill"
    for agent in ("10x:story-lead", "10x:integrator", "10x:remediator", "10x:review-lead"):
        assert agent in body(text), f"program run never launches {agent}"


def test_scoreboard_template_lives_with_program_run_and_is_pre_approved():
    assert (SKILLS / "program" / "scoreboard-template.md").is_file()
    text = (SKILLS / "program" / "SKILL.md").read_text(encoding="utf-8")
    assert "/${CLAUDE_SKILL_DIR}/scoreboard-template.md" in read_rules(frontmatter(text))
    assert "${CLAUDE_SKILL_DIR}/scoreboard-template.md" in body(text)
    first = (SKILLS / "program" / "scoreboard-template.md").read_text(encoding="utf-8").split("\n", 1)[0]
    assert first.startswith("# Scoreboard"), first


def program_section(number: int) -> str:
    text = body((SKILLS / "program" / "SKILL.md").read_text(encoding="utf-8"))
    m = re.search(rf"^### {number}\. .*?(?=^### |^## |\Z)", text, re.S | re.M)
    assert m, f"program SKILL.md has no section {number}"
    return m.group(0)


def bullet(section: str, start: str) -> str:
    m = re.search(rf"^\s*- {re.escape(start)}.*$", section, re.M)
    assert m, f"no bullet starting {start!r}"
    return m.group(0)


def test_a_final_review_is_in_flight_after_any_send_with_no_later_return():
    """A `final-review` event from an earlier return must not hide a review-lead
    the program-lead sent work to again (a smoke or check failure, a failed head
    check, a stop's answers): every send is logged, and recovery keys on the
    last one."""
    in_flight = bullet(program_section(8), "A final review in flight")
    assert "no `final-review` event after the last `launch 10x:review-lead` or `resume 10x:review-lead` event" in in_flight, in_flight
    assert "`final_review_agent` set, no `final-review` event)" not in in_flight, in_flight
    final = program_section(6)
    for step in ("2. **Check its head**", "3. **`COMPLETE` with an accepted head:**"):
        line = next(l for l in final.splitlines() if l.startswith(step))
        assert "`SendMessage`" in line and "log `resume 10x:review-lead" in line, line
    stop = bullet(program_section(8), "**A final-review stop**")
    assert stop.index("Log `resume 10x:review-lead") < stop.index("`SendMessage`"), "log the resume before the send"
    assert "resume 10x:review-lead answers=<F1,F2|smoke|checks|head>" in program_section(8)


def test_the_program_lead_takes_its_next_f_id_from_every_review_lead_return():
    """The review-lead numbers its items from `Next F id` and returns the next
    unused one; an item sent back after a return must not reuse an id it took."""
    launches = program_section(3)
    returns = next(l for l in launches.splitlines() if l.startswith("A review-lead returns"))
    assert "`Next F id`" in returns, returns
    assert "After every review-lead return, set your next unused id to its `Next F id`" in launches
    final = program_section(6)
    step = next(l for l in final.splitlines() if l.startswith("3. **`COMPLETE` with an accepted head:**"))
    assert "under your next unused `F<n>` (its last `Next F id`)" in step, step
    # kept in events.log, so a compaction does not lose it
    assert "final-review result=<COMPLETE|STOPPED> head=<sha> rounds=<n> next=F<n>" in program_section(8)


def test_a_smoke_failure_sent_to_the_review_lead_carries_the_smoke_command():
    """The review-lead has no smoke slot and runs no smoke, yet its remediator
    must rerun the failing smoke path: the item itself carries the command."""
    final = program_section(6)
    step = next(l for l in final.splitlines() if l.startswith("3. **`COMPLETE` with an accepted head:**"))
    assert "a smoke failure also carries the smoke command and the isolated resources it uses" in step, step
    lead = (ROOT / "agents" / "review-lead.md").read_text(encoding="utf-8")
    checks = next(l for l in lead.splitlines() if l.startswith("Checks to rerun:"))
    assert "the smoke command and the isolated resources the program-lead's smoke item carries" in checks, checks
    assert "with the smoke command and the isolated resources it uses" in lead


def test_an_accepted_review_lead_head_becomes_the_scoreboards_program_head():
    """A STOPPED-run resume checks a re-added program worktree against
    `program_head`; a final review that moved the branch must have recorded it."""
    final = program_section(6)
    step = next(l for l in final.splitlines() if l.startswith("2. **Check its head**"))
    assert "set the scoreboard's `program_head` to that `Head`, for `COMPLETE` and `STOPPED` alike" in step, step


def test_the_review_lead_budget_is_the_scoreboards_total_after_a_grant():
    """After a Budget stop the user grants rounds; a review-lead relaunched with
    `Relaunch: crash` must get that budget, not the manifest's number again, and
    as a total: used rounds plus the grant, or it stops on Budget again."""
    total = "the review rounds already used plus the rounds granted"
    template = (SKILLS / "program" / "scoreboard-template.md").read_text(encoding="utf-8")
    line = next(l for l in template.splitlines() if l.startswith("final_review_budget: "))
    assert total in line, line
    launches = program_section(3)
    block = launches[launches.index("**Review-lead**"):]
    slot = next(l for l in block.splitlines() if l.startswith("Review round budget:"))
    assert "the scoreboard's `final_review_budget`, the total" in slot and total in slot, slot
    assert "`final_review_budget`" in program_section(1)
    budget = next(l for l in program_section(4).splitlines() if l.strip().startswith("4. **Budget.**"))
    assert "In the final review it is `final_review_budget`" in budget, budget
    stop = bullet(program_section(8), "**A final-review stop**")
    assert f"set `final_review_budget` in the scoreboard first, to the new total: {total}" in stop, stop
    assert "for Budget the new total review-round budget, never the increment" in stop, stop
    header = next(l for l in program_section(8).splitlines() if l.startswith("`scoreboard.md` is authoritative."))
    for field in ("final_review_agent", "final_review_log", "final_review_round", "final_review_budget"):
        assert f"`{field}`" in header, (field, header)
    lead = (ROOT / "agents" / "review-lead.md").read_text(encoding="utf-8")
    slot = next(l for l in lead.splitlines() if l.startswith("- `Review round budget`"))
    assert "the scoreboard's final-review budget, the total review-round budget" in slot, slot
    answers = next(l for l in lead.splitlines() if l.startswith("- `Answers`"))
    assert "it replaces `Review round budget`, and you do not add it to the old one" in answers, answers
    assert "the one the user granted" in slot and total in slot, slot


def test_a_stop_with_no_review_lead_return_records_the_branch_head():
    """A review-lead whose remediator committed, then died, then failed both
    relaunches leaves the branch past `program_head`; a resume that re-adds the
    worktree must not see a spurious Permission mismatch."""
    final = program_section(6)
    step = next(l for l in final.splitlines() if l.startswith("5. **A review-lead that died**"))
    for phrase in (
        "Before that stop, and before any other stop with no review-lead return",
        "run the step-2 head check on the branch's current head (`rev-parse refs/heads/<program branch>`) against the scoreboard's `program_head`",
        "When it passes, set `program_head` to that head",
        "when it fails, keep `program_head` and name both SHAs in the stop",
    ):
        assert phrase in step, (phrase, step)
    # the recovery paths that relaunch a review-lead take the same stop
    in_flight = bullet(program_section(8), "A final review in flight")
    assert "stop the run as Infrastructure, as section 6, step 5 says" in in_flight, in_flight
    stop = bullet(program_section(8), "**A final-review stop**")
    assert "Take its return, or its failure to return, as section 6 does" in stop, stop


def test_the_three_loops_close_a_flaky_check_by_the_same_rule():
    """One passing rerun must not close a check the remediator could not
    reproduce, and a flake the change may have caused must stay open. Each loop
    states the rule itself, so only the start of the change may differ."""
    for rel, start in (
        ("skills/implement/SKILL.md", "<base_sha>"),
        ("agents/review-lead.md", "<Delivery base>"),
        ("skills/program/SKILL.md", "<wave parent>"),
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        rule = next((l for l in text.splitlines() if l.strip().startswith("**A flaky check.**")), "")
        for phrase in (
            "One passing rerun does not close",
            "Rerun its command yourself 3 times in a row, at the accepted head",
            "only when all 3 runs pass, the output of the failure that opened it names the test or file that failed",
            f"diff --name-only {start} <head>`) touches neither that test or file nor any code it runs",
            "list it under the follow-ups with that output",
            "It is neither fixed nor rejected. Otherwise it stays open",
            "A check closes as flaky once per",
            "only a fix closes it",
        ):
            assert phrase in rule, (rel, phrase)
        stop = next(l for l in text.splitlines() if l.strip().startswith("3. **No progress.**"))
        assert "close it as flaky" in stop, (rel, stop)


def test_no_review_round_starts_at_the_head_the_reviewers_already_saw():
    """A remediator that returns the same head leaves nothing to re-review: a
    round there has Base equal to Head and spends budget on an empty diff."""
    loop = (SKILLS / "implement" / "SKILL.md").read_text(encoding="utf-8")
    assert "After a round-N remediation at the same head there is nothing to re-review: decide again at step 5" in loop
    lead = (ROOT / "agents" / "review-lead.md").read_text(encoding="utf-8")
    assert "A return at the same head is accepted when every item is `needs-human` or `not fixed`" in lead
    step = next(l for l in lead.splitlines() if l.startswith("4. **Round N, 2 or later**"))
    assert "Start a round only when the head differs from the one the reviewers saw last round" in step, step


def test_multi_agent_implement_is_gone():
    assert not (SKILLS / "multi-agent-implement").exists()
    for path in sorted(SKILLS.rglob("*.md")) + sorted((ROOT / "agents").glob("*.md")):
        assert "multi-agent-implement" not in path.read_text(encoding="utf-8"), path


def main() -> int:
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except (AssertionError, OSError) as e:
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
