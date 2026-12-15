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
    for agent in ("10x:story-lead", "10x:integrator", "10x:remediator", "10x:correctness-reviewer",
                  "10x:spec-reviewer", "10x:conventions-reviewer"):
        assert agent in body(text), f"program run never launches {agent}"


def test_scoreboard_template_lives_with_program_run_and_is_pre_approved():
    assert (SKILLS / "program" / "scoreboard-template.md").is_file()
    text = (SKILLS / "program" / "SKILL.md").read_text(encoding="utf-8")
    assert "/${CLAUDE_SKILL_DIR}/scoreboard-template.md" in read_rules(frontmatter(text))
    assert "${CLAUDE_SKILL_DIR}/scoreboard-template.md" in body(text)
    first = (SKILLS / "program" / "scoreboard-template.md").read_text(encoding="utf-8").split("\n", 1)[0]
    assert first.startswith("# Scoreboard"), first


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
