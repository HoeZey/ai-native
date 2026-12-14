#!/usr/bin/env python3
"""Self-check for the marker text of the skills that the PreToolUse hook gates (CP-12).

Run: python3 scripts/test_run_markers.py

`/10x:program plan` (the `program-plan` skill), `/10x:program run` (the `program`
skill) and a standalone `/10x:implement` write a marker file for their session on
entry and clear it on every exit: the hook (hooks/pre_tool_use.py) refuses the
Agent tool and branch creation under a plan marker, and Edit and Write outside
`.runs/` and the context root under a lead marker. The hook's behaviour is in
scripts/test_pre_tool_use_hook.py; the headless smoke shows the skills doing it.
This keeps the skill text in the shape the smoke proved:

- the marker is named from the `${CLAUDE_SESSION_ID}` substitution (a shell
  variable would be refused in a headless run, and `printenv` needs approval), at
  the absolute path `${CLAUDE_PROJECT_DIR}/.runs/.markers/` (the session's project
  dir, so never inside a story worktree) and with the kind the hook reads;
- every marker command double-quotes that path: the project dir may hold a
  space, and an unquoted path would split there, so `touch` would make the marker
  in the wrong place, exit 0, and leave the gate silently off. The rules are
  quoted the same way: probed headless on 2.1.346 in a project dir with a space,
  `Bash(touch "/*/.runs/.markers/*.lead")` pre-approved the quoted `touch`, while
  the unquoted rule `Bash(touch /*/.runs/.markers/*.x)` did not;
- on entry each skill first clears the OTHER kind for its own session, so a plan
  marker left behind never blocks `/10x:program run` in the same session;
- the frontmatter pre-approves exactly the marker commands the body runs, and
  nothing wider than the marker folder and the skill's kinds. The rules cannot
  name the session: Claude Code 2.1.346 substitutes `${CLAUDE_SESSION_ID}` and
  `${CLAUDE_PROJECT_DIR}` in the skill text but not in `allowed-tools` (probed
  headless: a rule with either did not pre-approve the matching `touch`);
- every exit point of each skill says to clear the marker, a needs-human stop
  included, and a preloaded story-lead neither writes nor clears one;
- a clear that is refused or not approved (the rules pre-approve only in the turn
  that loaded the skill) is reported with the exact command, never left silent.
"""

import importlib.util
import re
import shlex
import sys
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"

spec = importlib.util.spec_from_file_location("pre_tool_use", ROOT / "hooks" / "pre_tool_use.py")
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

SESSION = "${CLAUDE_SESSION_ID}"
PROJECT = "${CLAUDE_PROJECT_DIR}"
MARKER_FOLDER = "/".join(hook.MARKER_DIR)  # .runs/.markers


def marker(kind: str) -> str:
    return f"{PROJECT}/{MARKER_FOLDER}/{SESSION}.{kind}"


def quoted(path: str) -> str:
    return f'"{path}"'


def other(kind: str) -> str:
    return hook.LEAD if kind == hook.PLAN else hook.PLAN


MARKER_COMMAND = re.compile(r"`((?:mkdir -p|touch|rm -f) [^`\n]*\.runs/\.markers[^`\n]*)`")


def text(skill: str) -> str:
    return (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")


def frontmatter(source: str) -> str:
    m = re.match(r"---\n(.*?)\n---\n", source, re.S)
    return m.group(1) if m else ""


def body(source: str) -> str:
    m = re.match(r"---\n.*?\n---\n", source, re.S)
    return source[m.end():] if m else source


def section(source: str, heading: str) -> str:
    """The text from a heading line to the next heading of the same or a higher level."""
    m = re.search(rf"^(#+) {re.escape(heading)}[^\n]*\n", source, re.M)
    assert m, f"no heading {heading!r}"
    level = len(m.group(1))
    rest = source[m.end():]
    end = re.search(rf"^#{{1,{level}}} ", rest, re.M)
    return rest[: end.start()] if end else rest


def allowed_bash(skill: str) -> list[str]:
    m = re.search(r"^allowed-tools:(.*(?:\n[ \t-].*)*)", frontmatter(text(skill)), re.M)
    return re.findall(r"Bash\(([^)]*)\)", m.group(1)) if m else []


SKILL_KIND = {"program-plan": hook.PLAN, "program": hook.LEAD, "implement": hook.LEAD}


def test_the_hook_reads_the_marker_the_skills_name() -> None:
    assert (hook.PLAN, hook.LEAD) == ("plan", "lead")
    assert MARKER_FOLDER == ".runs/.markers"
    for skill, kind in SKILL_KIND.items():
        source = body(text(skill))
        assert f"touch {quoted(marker(kind))}" in source, f"{skill}: no entry command for the {kind} marker"
        assert f"rm -f {quoted(marker(kind))}" in source, f"{skill}: no exit command for the {kind} marker"
        assert f"mkdir -p {quoted(f'{PROJECT}/{MARKER_FOLDER}')}" in source, f"{skill}: the marker folder is not made first"
        # The other kind is named only to clear it.
        for found in re.finditer(re.escape(f"{SESSION}.{other(kind)}"), source):
            line = source[source.rfind("`", 0, found.start()) : found.end()]
            assert line == f'`rm -f "{marker(other(kind))}', f"{skill}: names the {other(kind)} marker outside its clear: {line!r}"


def test_every_marker_path_is_absolute_in_the_project_dir() -> None:
    """A relative path would make the marker wherever the shell is, a story worktree included."""
    for skill in SKILL_KIND:
        commands = MARKER_COMMAND.findall(body(text(skill)))
        assert commands, f"{skill}: no marker command"
        for command in commands:
            path = command.split()[-1]
            assert path.startswith('"') and path.endswith('"'), f"{skill}: `{command}` does not quote the path"
            path = path.strip('"')
            assert path.startswith(f"{PROJECT}/{MARKER_FOLDER}"), f"{skill}: `{command}` is not under {PROJECT}/"


def test_entry_clears_the_other_kind_of_this_sessions_marker_first() -> None:
    """A plan marker left in place (a plan step cut short) would refuse every launch of `/10x:program run`."""
    entries = {
        "program-plan": re.search(r"^- \*\*Before step 1\*\*.*?(?=^- )", section(body(text("program-plan")), "The plan marker"), re.M | re.S),
        "program": re.search(r"^- \*\*Entry\.\*\*.*", section(body(text("program")), "The lead marker"), re.M),
        "implement": re.search(r"^- \*\*Entry\.\*\*.*", section(body(text("implement")), "The lead marker"), re.M),
    }
    for skill, kind in SKILL_KIND.items():
        entry = entries[skill]
        assert entry, f"{skill}: no entry rule"
        entry = " ".join(entry.group(0).split())
        clear, write = f"rm -f {quoted(marker(other(kind)))}", f"touch {quoted(marker(kind))}"
        assert clear in entry and write in entry, f"{skill}: the entry rule does not clear the {other(kind)} marker and write its own"
        assert entry.index(clear) < entry.index(write), f"{skill}: the {other(kind)} marker is cleared after its own is written"


def test_the_session_id_is_the_skill_substitution_not_a_shell_variable() -> None:
    """Headless Claude Code refuses `$VAR` and `$(...)` in a Bash call, and `printenv` needs an approval."""
    for skill in SKILL_KIND:
        source = text(skill)
        for command in re.findall(r"`([^`\n]*\.runs/\.markers[^`\n]*)`", source):
            stripped = command.replace(SESSION, "").replace(PROJECT, "")
            assert "$" not in stripped and "`" not in stripped and "(" not in stripped, f"{skill}: `{command}`"
        for needle in ("CLAUDE_CODE_SESSION_ID", "printenv", "$CLAUDE_SESSION_ID", "env | grep"):
            assert needle not in source, f"{skill}: finds the session id with {needle!r}"
        assert "run nothing to find it" in " ".join(source.split()), f"{skill}: does not say the id is already in the text"


def rule_matches(rule: str, command: str) -> bool:
    """Claude Code's Bash rule match: the whole command, with `*` standing in for any text."""
    return re.fullmatch(".*".join(re.escape(part) for part in rule.split("*")), command) is not None


def test_the_frontmatter_pre_approves_exactly_the_marker_commands_the_body_runs() -> None:
    folder = f"/*/{MARKER_FOLDER}"
    sample = {PROJECT: "/Users/some one/my repo", SESSION: "0ef04c32-8ca8-45fd-af2a-5d2d2c78fcae"}
    for skill, kind in SKILL_KIND.items():
        rules = allowed_bash(skill)
        assert sorted(rules) == sorted(
            [f"mkdir -p {quoted(folder)}", f"touch {quoted(f'{folder}/*.{kind}')}", f"rm -f {quoted(f'{folder}/*.{kind}')}",
             f"rm -f {quoted(f'{folder}/*.{other(kind)}')}"]
        ), f"{skill}: {rules}"
        assert not any("${" in rule for rule in rules), f"{skill}: allowed-tools does not substitute ${{...}}: {rules}"
        for command in MARKER_COMMAND.findall(body(text(skill))):
            filled = command
            for name, value in sample.items():
                filled = filled.replace(name, value)
            assert any(rule_matches(rule, filled) for rule in rules), f"{skill}: no rule pre-approves `{command}`"
        # Nothing outside the marker folder, and no other kind's touch.
        for stray in ('touch "/Users/some one/my repo/src/app.py"', f'touch "/Users/some one/my repo/{MARKER_FOLDER}/x.{other(kind)}"',
                      'rm -f "/Users/some one/my repo/src/app.py"', 'mkdir -p "/Users/some one/my repo/src"',
                      f'touch "/Users/some one/my repo/{MARKER_FOLDER}/x.{kind}" /Users/x/src/app.py'):
            assert not any(rule_matches(rule, stray) for rule in rules), f"{skill}: a rule pre-approves `{stray}`"


def test_a_project_dir_with_a_space_stays_one_path_in_every_marker_command() -> None:
    """Regression: an unquoted `${CLAUDE_PROJECT_DIR}` with a space split into two words, so `touch` made the marker
    in the wrong place, exited 0, and the gate was silently off."""
    project = "/Users/some one/my repo"
    sample = {PROJECT: project, SESSION: "0ef04c32-8ca8-45fd-af2a-5d2d2c78fcae"}
    for skill in SKILL_KIND:
        source = text(skill)
        everywhere = re.findall(r"`((?:mkdir -p|touch|rm -f|test -f) [^`\n]*\.runs/\.markers[^`\n]*)`", source)
        assert everywhere and everywhere == MARKER_COMMAND.findall(source), f"{skill}: a marker command the checks miss"
        for command in everywhere:
            filled = command
            for name, value in sample.items():
                filled = filled.replace(name, value)
            words = shlex.split(filled)
            assert len(words) == len(command.split()) and words[-1].startswith(f"{project}/{MARKER_FOLDER}"), (
                f"{skill}: `{command}` splits a project dir with a space: {words}"
            )
        assert "Keep the double quotes" in " ".join(section(body(source), "The plan marker" if skill == "program-plan" else "The lead marker").split()), (
            f"{skill}: the marker section does not say to keep the quotes"
        )


def test_a_clear_that_is_refused_is_reported_with_its_exact_command() -> None:
    """allowed-tools pre-approves only in the invoking turn: a later-turn clear prompts, or is refused headless."""
    for skill, heading in (("program-plan", "The plan marker"), ("program", "The lead marker"), ("implement", "The lead marker")):
        rules = " ".join(section(body(text(skill)), heading).split())
        kind = SKILL_KIND[skill]
        assert "only in the turn that loaded it" in rules, f"{skill}: the turn limit of allowed-tools is not stated"
        assert "refused or not approved" in rules and "for the user to run" in rules, f"{skill}: a refused clear is not reported"
        assert f"for the user to run: `rm -f {quoted(marker(kind))}`" in rules, f"{skill}: the report does not carry the exact command"
        assert "in the same turn" in rules, f"{skill}: the clear is not tied to the exit's turn"
        assert "with the exact command for the user to run" in rules or skill == "program-plan", f"{skill}: a refused rewrite is silent"


def test_program_plan_clears_the_marker_at_every_exit() -> None:
    procedure = section(body(text("program-plan")), "Procedure")
    steps = re.split(r"\n(?=\d+\. \*\*)", procedure)
    steps = [s for s in steps if re.match(r"\d+\. ", s)]
    numbers = [int(re.match(r"(\d+)\.", s).group(1)) for s in steps]
    assert numbers == list(range(1, 12)), numbers
    stops = [n for n, s in zip(numbers, steps) if re.search(r"\bstop\b", s, re.I)]
    assert stops == [1, 2, 3, 9, 11], f"the exit points moved: {stops}"
    for number, step in zip(numbers, steps):
        if number in stops:
            assert "marker" in step, f"step {number} stops without clearing the marker"
    assert f"rm -f {quoted(marker(hook.PLAN))}" in " ".join(steps[10].split()), "the normal end (step 11) runs the clear command"
    marker_section = section(body(text("program-plan")), "The plan marker")
    for exit_name in ("normal end", "needs a human"):
        assert exit_name in marker_section, f"the marker section does not name {exit_name!r}"
    assert "No exit with the marker still in place" in section(body(text("program-plan")), "Hard nos")


def test_program_run_clears_the_marker_at_every_end_of_the_run() -> None:
    source = body(text("program"))
    run = section(source, "The lead marker")
    for state in ("COMPLETE", "STOPPED", "WAITING_PERMISSION", "needs-human", "preflight"):
        assert state in run, f"the lead marker section does not name {state!r}"
    assert "section 1, step 1" in run and "compaction" in run
    preflight = section(source, "1. Preflight, once")
    assert re.search(r"^1\. .*write the lead marker", preflight, re.M), "entry is not at section 1, step 1"
    for needle in (
        "clear the marker, then name it",  # a manifest mismatch in preflight
        "clear the marker, then stop as a Permission item",  # a program branch that exists
        "with the marker cleared",
    ):
        assert needle in preflight, f"preflight: {needle!r}"
    assert "(clear the marker first)" in section(source, "2. The wave loop"), "a changed manifest stops the run"
    completion = section(source, "7. Completion, stops and worktrees")
    assert "Clear the lead marker" in completion and "COMPLETE" in completion.split("Clear the lead marker")[1][:200]
    assert "with the marker cleared" in completion, "WAITING_PERMISSION"
    recovery = section(source, "8. State and recovery")
    assert "touch the lead marker again" in recovery


def test_implement_standalone_writes_and_clears_the_lead_marker_and_preloaded_never_does() -> None:
    source = body(text("implement"))
    entry = section(source, "0. Entry point")
    standalone = re.search(r"^- \*\*Standalone\.\*\*.*", entry, re.M).group(0)
    assert "first action is to write the lead marker" in standalone, "entry is the first thing a standalone session does"
    assert "before any branch, worktree or agent work" in standalone
    preloaded = re.search(r"^- \*\*Preloaded\.\*\*.*", entry, re.M).group(0)
    assert "write and clear no marker" in preloaded.lower() and "program-lead" in preloaded
    lead = section(source, "The lead marker")
    for state in ("COMPLETE", "STOPPED", "WAITING_PERMISSION", "needs-human"):
        assert state in lead, f"the lead marker section does not name {state!r}"
    assert "Standalone only" in lead
    # Each exit point of the run names the clear.
    for heading, needle in (
        ("1. Read the Stories", "clear the marker first (section 0)"),
        ("2. Preflight, once per run", "clear the marker first (section 0)"),
        ("4. Triage", "clear the marker first (section 0)"),
        ("7. Status", "clear the marker first (section 0)"),
        ("8. Run record", "clear the marker (section 0) before the final status"),
    ):
        assert needle in section(source, heading), f"{heading}: no clear at its exit"
    hard_nos = section(source, "Hard nos")
    assert "lead marker still in place" in hard_nos and "Preloaded, no marker written or cleared" in hard_nos


def test_the_story_lead_agent_writes_no_marker() -> None:
    agent = (ROOT / "agents" / "story-lead.md").read_text(encoding="utf-8")
    assert "**No marker.**" in agent and "never write or clear one" in agent


def test_program_plan_still_keeps_its_first_turn_guard() -> None:
    assert "disallowed-tools: Agent" in frontmatter(text("program-plan")), "the plan guard stays"
    assert "disallowed-tools" not in frontmatter(text("program")), "program run must launch agents"


def main() -> None:
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)):
        fn()
        print(f"ok {name}")
    print("ok")


if __name__ == "__main__":
    main()
