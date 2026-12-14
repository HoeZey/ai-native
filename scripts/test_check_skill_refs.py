#!/usr/bin/env python3
"""Self-check for scripts/check-skill-refs.py.

Run: python3 scripts/test_check_skill_refs.py

Each case feeds the checker a small text and asserts what it flags. The checker
is loaded by path because its file name has a hyphen.
"""

import contextlib
import importlib.util
import io
import pathlib
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_skill_refs", ROOT / "scripts/check-skill-refs.py")
refs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refs)


def quiet_run(root, owned) -> int:
    with contextlib.redirect_stdout(io.StringIO()):
        return refs.run(root, owned)


def flagged(text: str) -> list[str]:
    """Names flagged as an unprefixed or retired skill reference."""
    return [f.name for f in refs.ref_findings(text)]


def test_unprefixed_references_are_flagged():
    assert flagged("Next is `grill-me`.") == ["grill-me"]
    assert flagged("Run /write-a-prd now.") == ["write-a-prd"]
    assert flagged("after grill-me / wayfinder / handoff") == ["grill-me", "wayfinder"]
    assert flagged("Beck `tdd` stays.") == ["tdd"]
    assert flagged("Hand off via `implement KEY`.") == ["implement"]
    assert flagged("Use `prototype` here.") == ["prototype"]
    assert flagged("File it with /qa.") == ["qa"]
    assert flagged("`grill-me-with-docs` is the alt.") == ["grill-me-with-docs"]
    assert flagged("Then `/ai-native-init`.") == ["ai-native-init"]
    assert flagged("Open a PR, then `ship-ticket`.") == ["ship-ticket"]
    assert flagged("Run `review <PR>`.") == ["review"]
    assert flagged("Run `program plan`.") == ["program"]


def test_retired_names_are_flagged_everywhere():
    assert flagged("see multi-agent-implement") == ["multi-agent-implement"]
    assert flagged("`/10x:code-review` after the commit") == ["code-review"]
    assert flagged("the 10x-engineer router") == ["10x-engineer"]
    assert flagged("skills/10x-engineer/SKILL.md") == ["10x-engineer"]
    assert flagged("`code-review`") == ["code-review"]


def test_prefixed_references_pass():
    for text in (
        "Next: `/10x:grill-me`.",
        "`/10x:implement KEY [KEY…]` or `/10x:program plan`.",
        "Run /10x:grill-me-with-docs when CONTEXT.md exists.",
        "`/10x:ai-native-init`, then `/10x:tdd`",
        "`/10x:wayfinder` map",
    ):
        assert flagged(text) == [], text


def test_paths_files_and_plain_words_pass():
    for text in (
        "see skills/tdd/SKILL.md",
        "Init templates live under `skills/ai-native-init/templates/`.",
        "`{root}/sprint-planning/README.md`",
        "Write research.md at a sensible path.",
        "Link `research.md` from the ticket.",
        "do some research on the SDK",
        "a throwaway prototype",
        "the review order is the row order",
        "Jira status ready for qa",
        "implementation notes",
        "move to `prototypes/` when done",
        "INDEX `in_review`",
        "# TDD",
        "# Wayfinder",
        "Wayfinder charts a map.",
        "[`template.md`](template.md)",
        "the program branch",
        "grill-me/SKILL.md",
        "skills/tdd/ and skills/grill-me/wayfinder.md",
        "`skills/grill-me/` then `{root}/sprint-planning/`",
    ):
        assert flagged(text) == [], text


def test_slash_joined_names_are_flagged():
    assert flagged("after grill-me/wayfinder") == ["grill-me", "wayfinder"]
    assert flagged("`/grill-me/write-a-prd`") == ["grill-me", "write-a-prd"]
    assert flagged("use grill-me/handoff/qa") == ["grill-me", "handoff", "qa"]


def test_old_adapter_form_is_flagged():
    assert flagged("Run `/10x-grill-me` first.") == ["grill-me"]
    assert flagged("then 10x-to-issues") == ["to-issues"]
    assert flagged("the 10x-engineer router") == ["10x-engineer"], "retired, reported once"


def test_frontmatter_name_is_allowed_but_description_is_checked():
    ok = "---\nname: grill-me\ndescription: >-\n  Grill.\n---\n\n# Grill Me\n"
    assert flagged(ok) == []
    bad = "---\nname: grill-me\ndescription: >-\n  Use before write-a-prd.\n---\n"
    assert flagged(bad) == ["write-a-prd"]
    body_name = "---\nname: grill-me\n---\n\nname: grill-me\n"
    assert flagged(body_name) == ["grill-me"], "only the frontmatter name: line is exempt"


def test_findings_carry_line_numbers():
    found = refs.ref_findings("fine\n\nthen `to-issues` here\n")
    assert [(f.line, f.name) for f in found] == [(3, "to-issues")]


def test_cursor_regex_is_the_inventory_line():
    inventory = ROOT / "context/features/claude-port/inventory.md"
    if inventory.exists():  # the feature folder may move once the port ships
        assert f"grep -rnE '{refs.CURSOR_PATTERN}'" in inventory.read_text(), "must be the exact inventory regex"
    for text in (
        "cursor", ".mdc", "alwaysApply", "Agent mode", "Plan mode", "IDE", "new chat", "fresh chat", "a Task here",
    ):
        assert refs.cursor_findings(text), text
    for text in ("Tasks", "a task", "agent mode", "Cursor", "idea", "new session"):
        assert not refs.cursor_findings(text), text


def test_install_section_is_skipped_for_readme():
    readme = (
        "# T\n\n## Install\n\nnpx skills add --skill 10x-engineer\nuses .cursorignore\n\n"
        "## Working memory\n\nuse `grill-me` and .cursorignore\n"
    )
    blanked = refs.blank_install_section(readme)
    assert blanked.count("\n") == readme.count("\n"), "line numbers must stay put"
    assert [f.line for f in refs.ref_findings(blanked)] == [10]
    assert [line for line, _ in refs.cursor_findings(blanked)] == [10]
    assert refs.blank_install_section("no heading here\n") == "no heading here\n"


def test_next_section_must_name_the_required_command():
    good = "# X\n\n## Next\n\nNext: `/10x:write-a-prd`.\n\n## Lineage\n\nfoo\n"
    assert refs.next_findings("grill-me", good) == []
    assert refs.next_findings("grill-me", "# X\n\nno section\n"), "missing ## Next"
    wrong = "# X\n\n## Next\n\nNext: `/10x:to-issues`.\n"
    assert refs.next_findings("grill-me", wrong), "wrong command"
    outside = "# X\n\n## Next\n\nsoon\n\n## Lineage\n\n`/10x:write-a-prd`\n"
    assert refs.next_findings("grill-me", outside), "command must sit inside ## Next"
    both = "## Next\n\n`/10x:implement KEY` or `/10x:program plan`.\n"
    assert refs.next_findings("to-issues", both) == []
    assert refs.next_findings("to-issues", "## Next\n\n`/10x:implement KEY`.\n"), "program plan is required"
    assert refs.next_findings("tdd", "no section needed\n") == [], "tdd is not a phase-exit skill"


def test_diagnosing_bugs_names_qa_for_a_missing_seam():
    only_review = "## Next\n\n`/10x:review <branch>`. No seam: `/10x:to-issues`.\n"
    assert refs.next_findings("diagnosing-bugs", only_review), "the no-seam branch files with /10x:qa"
    both = "## Next\n\n`/10x:review <branch>`. No seam: `/10x:qa`.\n"
    assert refs.next_findings("diagnosing-bugs", both) == []


def test_every_phase_exit_skill_has_a_required_command():
    listed = {
        "grill-me", "grill-me-with-docs", "write-a-prd", "to-issues", "wayfinder", "research",
        "prototype", "diagnosing-bugs", "qa", "ship-ticket", "sprint-planning", "handoff",
    }
    assert set(refs.PHASE_EXIT) == listed
    for skill, commands in refs.PHASE_EXIT.items():
        assert commands and set(commands) <= set(refs.PUBLIC), skill


def test_main_reports_and_exits_nonzero_on_findings():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "skills/grill-me").mkdir(parents=True)
        (root / "skills/grill-me/SKILL.md").write_text(
            "---\nname: grill-me\n---\n\n## Next\n\n`/10x:write-a-prd`\n"
        )
        (root / "README.md").write_text("# R\n")
        (root / "REFERENCES.md").write_text("# R\n")
        owned = {"skills": ["grill-me"], "files": ["README.md", "REFERENCES.md"]}
        assert quiet_run(root, owned) == 0
        (root / "skills/grill-me/SKILL.md").write_text(
            "---\nname: grill-me\n---\n\nUse `wayfinder` in Cursor mode .mdc\n\n## Next\n\n`/10x:write-a-prd`\n"
        )
        assert quiet_run(root, owned) == 1
        (root / "skills/10x-engineer").mkdir()
        (root / "skills/grill-me/SKILL.md").write_text(
            "---\nname: grill-me\n---\n\n## Next\n\n`/10x:write-a-prd`\n"
        )
        assert quiet_run(root, owned) == 1, "a retired skill folder must fail the check"
        (root / "skills/10x-engineer").rmdir()
        assert quiet_run(root, owned) == 0
        (root / "skills/code-review").mkdir()
        assert quiet_run(root, owned) == 1, "the retired code-review folder must fail the check"
        (root / "skills/code-review").rmdir()
        (root / "skills/multi-agent-implement").mkdir()
        assert quiet_run(root, owned) == 1, "the retired multi-agent-implement folder must fail the check"


def _one_skill_root(tmp: str) -> tuple[pathlib.Path, dict]:
    root = pathlib.Path(tmp)
    (root / "skills/grill-me").mkdir(parents=True)
    (root / "skills/grill-me/SKILL.md").write_text(
        "---\nname: grill-me\n---\n\n## Next\n\n`/10x:write-a-prd`\n", encoding="utf-8"
    )
    (root / "README.md").write_text("# R\n", encoding="utf-8")
    (root / "REFERENCES.md").write_text("# R\n", encoding="utf-8")
    return root, {"skills": ["grill-me"], "files": ["README.md", "REFERENCES.md"]}


def _run_output(root, owned) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = refs.run(root, owned)
    return code, out.getvalue()


def test_undecodable_file_fails_by_name():
    with tempfile.TemporaryDirectory() as tmp:
        root, owned = _one_skill_root(tmp)
        (root / "skills/grill-me/notes.md").write_bytes(b"caf\xe9 grill-me\n")
        code, out = _run_output(root, owned)
        assert code == 1, out
        assert "skills/grill-me/notes.md" in out and "ok:" not in out, out


def test_files_outside_the_old_suffix_list_are_scanned():
    with tempfile.TemporaryDirectory() as tmp:
        root, owned = _one_skill_root(tmp)
        (root / "skills/grill-me/run.sh").write_text("echo use grill-me/wayfinder\n", encoding="utf-8")
        (root / "skills/grill-me/notes.rst").write_text("open a new chat\n", encoding="utf-8")
        code, out = _run_output(root, owned)
        assert code == 1, out
        assert "skills/grill-me/run.sh:1" in out and "skills/grill-me/notes.rst:1" in out, out


def test_utf8_text_is_read_as_utf8():
    with tempfile.TemporaryDirectory() as tmp:
        root, owned = _one_skill_root(tmp)
        (root / "skills/grill-me/notes.md").write_bytes("caf\u00e9 \u2014 `/10x:tdd`\n".encode("utf-8"))
        (root / "skills/grill-me/__pycache__").mkdir()
        (root / "skills/grill-me/__pycache__/x.pyc").write_bytes(b"\xff\xfe\x00")
        assert _run_output(root, owned)[0] == 0


def test_implement_is_owned_and_its_text_is_clean():
    # The story loop is this catalog's build path; its text names skills as /10x:<skill> and holds no Cursor term.
    assert "implement" in refs.OWNED_SKILLS
    text = (ROOT / "skills/implement/SKILL.md").read_text(encoding="utf-8")
    assert refs.cursor_findings(text) == []
    assert refs.ref_findings(text) == []


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
    print("ok")


if __name__ == "__main__":
    main()
