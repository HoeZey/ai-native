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
  headless: a rule with either did not pre-approve the matching `touch`).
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


def main() -> None:
    for name, fn in sorted((n, f) for n, f in globals().items() if n.startswith("test_") and callable(f)):
        fn()
        print(f"ok {name}")
    print("ok")


if __name__ == "__main__":
    main()
