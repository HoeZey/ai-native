#!/usr/bin/env python3
"""Self-check for the agent-definition part of the package check.

Run: python3 scripts/test_check_agents.py

The seam is the package check itself: `python3 scripts/check-skills.py [ROOT]`
reads `<ROOT>/skills/*/SKILL.md` and `<ROOT>/agents/*.md` and exits non-zero on a
problem. Each case builds a small tree, runs that command, and asserts the exit
code and the named problem. The last cases run the real tree.

The check reads frontmatter with PyYAML, so each case is judged on what YAML
reads, and the child runs with -E rather than -I: -I would also drop the user
site-packages, where PyYAML may be installed.
"""

import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check-skills.py"

# Q14: the model each plugin agent declares.
Q14 = {
    "story-lead": "opus",
    "builder": "sonnet",
    "correctness-reviewer": "opus",
    "spec-reviewer": "sonnet",
    "conventions-reviewer": "sonnet",
    "remediator": "opus",
    "integrator": "sonnet",
}
READ_ONLY = "Read, Grep, Glob, Bash"


def agent_text(name, model="sonnet", tools=READ_ONLY, skills=None, extra=""):
    lines = ["---", f"name: {name}", "description: >-", f"  The {name} agent."]
    if tools is not None:
        lines.append(f"tools: {tools}")
    if model is not None:
        lines.append(f"model: {model}")
    if skills is not None:
        lines.append("skills:")
        lines.extend(f"  - {s}" for s in skills)
    lines.append(extra)
    lines += ["---", "", f"# {name}", ""]
    return "\n".join(lines)


def make_root(tmp, agents):
    """agents: {file stem: text}. One valid skill so the skill half has something to read."""
    root = pathlib.Path(tmp)
    (root / "skills/tdd").mkdir(parents=True)
    (root / "skills/tdd/SKILL.md").write_text("---\nname: tdd\n---\n\n# TDD\n", encoding="utf-8")
    (root / "agents").mkdir()
    for stem, text in agents.items():
        (root / "agents" / f"{stem}.md").write_text(text, encoding="utf-8")
    return root


def run_check(agents):
    """Exit code and output of the package check over a tree holding these agents."""
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, agents)
        p = subprocess.run(
            [sys.executable, "-E", str(CHECK), str(root)], capture_output=True, text=True
        )
        return p.returncode, p.stdout + p.stderr


def failing(agents, *needles):
    code, out = run_check(agents)
    assert code == 1, f"expected the package check to fail:\n{out}"
    for needle in needles:
        assert needle in out, f"{needle!r} missing from:\n{out}"
    return out


def passing(agents):
    code, out = run_check(agents)
    assert code == 0, f"expected the package check to pass:\n{out}"


# ---- reviewers grant no Edit or Write ----


def test_reviewer_granting_edit_or_write_fails():
    for write_tool in ("Edit", "Write", "NotebookEdit", "MultiEdit"):
        failing(
            {"correctness-reviewer": agent_text("correctness-reviewer", "opus", f"{READ_ONLY}, {write_tool}")},
            "correctness-reviewer",
            write_tool,
        )


def test_reviewer_tool_list_forms_are_all_read():
    as_list = agent_text("spec-reviewer", tools=None, extra="tools:\n  - Read\n  - Edit\n  - Bash")
    failing({"spec-reviewer": as_list}, "spec-reviewer", "Edit")
    inline = agent_text("conventions-reviewer", tools="[Read, Bash, Write]")
    failing({"conventions-reviewer": inline}, "conventions-reviewer", "Write")
    scoped = agent_text("spec-reviewer", tools="Read, Edit(src/**), Bash(git diff *)")
    failing({"spec-reviewer": scoped}, "Edit")


def test_reviewer_without_a_tool_list_inherits_edit_and_write_so_fails():
    failing({"spec-reviewer": agent_text("spec-reviewer", tools=None)}, "spec-reviewer", "tools")
    failing({"spec-reviewer": agent_text("spec-reviewer", tools="*")}, "spec-reviewer")


def test_denying_edit_does_not_replace_naming_read_only_tools():
    text = agent_text("spec-reviewer", tools=None, extra="disallowedTools: Edit, Write, NotebookEdit, MultiEdit")
    failing({"spec-reviewer": text}, "tools")


def test_multi_line_flow_list_is_read_whole():
    text = agent_text("spec-reviewer", tools=None, extra="tools: [Read,\n  Edit, Bash]")
    failing({"spec-reviewer": text}, "spec-reviewer", "Edit")
    text = agent_text("spec-reviewer", tools=None, extra="tools: [Read,\n  Grep,\n  Bash(git diff *)]")
    passing({"spec-reviewer": text})


def test_reviewer_tools_are_an_allowlist():
    for tool in ("Agent", "Task", "WebFetch", "mcp__github__add_issue_comment", "mcp__claude-artifacts__publish_version"):
        failing(
            {"spec-reviewer": agent_text("spec-reviewer", tools=f"Read, Grep, {tool}")},
            "spec-reviewer",
            tool,
        )
    block = agent_text("spec-reviewer", tools=None, extra="tools:\n  - Read\n  - Agent")
    failing({"spec-reviewer": block}, "spec-reviewer", "Agent")
    passing({"spec-reviewer": agent_text("spec-reviewer", tools="Read, Grep, Glob, Bash(git diff *)")})


def test_a_write_tool_after_a_scoped_bash_entry_fails():
    for tools, write_tool in (
        ("Bash(git diff *) Edit", "Edit"),
        ("Read, Bash(git log *) Write", "Write"),
        ("Bash(x);Edit", "Edit"),
    ):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=tools)}, "spec-reviewer", write_tool)


def test_scoped_bash_with_a_hash_or_brackets_passes():
    for tools in ("Read, Bash(git log --format=#%h *)", "Read, Bash(git diff [a-z]*)"):
        passing({"spec-reviewer": agent_text("spec-reviewer", tools=tools)})
    for item in ("Bash(git log --format=#%h *)", "Bash(git diff [a-z]*)"):
        block = agent_text("spec-reviewer", tools=None, extra=f"tools:\n  - Read\n  - {item}")
        passing({"spec-reviewer": block})


def test_a_comma_inside_a_scope_fails_in_every_form():
    # A scope holds no comma: Claude Code splits the string form on every comma, and YAML splits a flow list.
    for shape in ("tools: Bash(git show {a,b})", "tools:\n  - Bash(git show {a,b})"):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer", "tools")


def test_a_write_tool_hidden_in_a_scope_fails():
    # YAML reads the flow list as ['Read', 'Bash(x', 'Edit', 'y)'], which grants Edit.
    for shape in (
        "tools: [Read, Bash(x, Edit, y)]",
        "tools: Read, Bash(x, Edit, y)",
        "tools:\n  - Read\n  - Bash(x, Edit, y)",
    ):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer", "Edit")


def test_a_scope_holding_colon_space_fails():
    # The string and flow forms are not valid YAML; the block form reads as a mapping, not a string.
    for shape in (
        "tools: Read, Bash(git log a: b)",
        "tools: [Read, Bash(git log a: b)]",
        "tools:\n  - Read\n  - Bash(git log a: b)",
    ):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer")


def test_a_refused_entry_is_named():
    failing({"spec-reviewer": agent_text("spec-reviewer", tools="Read, Glob[x]")}, "'Glob[x]'")
    # YAML reads ` #x)` as a comment, leaving the entry `Bash(git log`.
    failing({"spec-reviewer": agent_text("spec-reviewer", tools="Read, Bash(git log #x)")}, "'Bash(git log'")
    failing({"spec-reviewer": agent_text("spec-reviewer", tools="Read, , Bash")}, "spec-reviewer", "grants ''")
    flow = agent_text("spec-reviewer", tools="[Read, Bash(git diff [a-z]*)]")
    failing({"spec-reviewer": flow}, "spec-reviewer", "not valid YAML")


def test_reviewer_tools_yaml_cannot_read_as_a_list_or_string_fail_closed():
    for shape in (
        "tools: [Read,\n  Bash",  # flow list never closed
        "tools:\n  - Read\n  Bash",  # block list with a stray line
    ):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer", "not valid YAML")
    shapes = (
        "tools: # read only",  # a comment and nothing else: null
        "tools: {Read: true}",  # a mapping
        "tools: 3",  # a number
        "tools: []",  # empty
        'tools: ""',  # empty
    )
    for shape in shapes:
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer", "tools")


def test_other_yaml_shapes_are_judged_on_the_value_yaml_reads():
    # Each value is judged as YAML reads it: here each is the string 'Read, Bash' (or 'Read, Edit').
    for shape in ("tools: Read,\n  Bash", "tools: >-\n  Read, Bash", "tools: Read, Bash  # read only"):
        passing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)})
    for shape in ("tools: Read,\n  Edit", "tools: >-\n  Read, Edit"):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer", "Edit")


def test_a_key_given_twice_fails():
    for shape in ("tools: Read\ntools: Read, Edit", "tools: Read, Edit\ntools: Read"):
        failing({"spec-reviewer": agent_text("spec-reviewer", tools=None, extra=shape)}, "spec-reviewer", "given twice")
    failing({"builder": agent_text("builder", extra="model: opus")}, "builder", "given twice")
    failing({"builder": agent_text("builder", extra="name: builder")}, "builder", "given twice")


def test_frontmatter_yaml_cannot_parse_fails():
    failing({"builder": agent_text("builder", extra="description: a: b: [")}, "builder", "not valid YAML")
    failing({"builder": "---\n- just\n- a list\n---\n"}, "builder", "mapping")


def test_an_unhashable_key_is_reported_not_a_traceback():
    for shape in ("? [a]\n: b", "? {a: 1}\n: b"):
        out = failing({"builder": agent_text("builder", extra=shape)}, "FAIL agents/builder.md", "not a plain value")
        assert "Traceback" not in out, out


# ---- the frontmatter block is the one Claude Code reads ----


def test_dashes_inside_the_frontmatter_fail_and_name_the_line():
    # Claude Code may close the block at any `---`, so a later write tool would fall outside it.
    text = agent_text("spec-reviewer", tools=None, extra="tools: Read, Edit").replace(
        "description: >-\n  The spec-reviewer agent.", "description: a---b"
    )
    failing({"spec-reviewer": text}, "spec-reviewer", "line 3: ", "holds ---")
    folded = agent_text("spec-reviewer", tools=None, extra="tools: >-\n  Read,\n  ---\n  Edit")
    failing({"spec-reviewer": folded}, "spec-reviewer", "line 8: ", "holds ---")
    for line in ("----", "---x", "  ---"):
        text = agent_text("spec-reviewer", extra=f"x: 1\n{line}\ntools: Read, Edit")
        failing({"spec-reviewer": text}, "spec-reviewer", "holds ---")


def test_the_block_opens_and_closes_on_a_bare_dash_line_at_column_zero():
    passing({"builder": agent_text("builder").replace("---\n", "--- \t\n")})
    for text in (" ---\nname: builder\nmodel: sonnet\n---\n", "--- x\nname: builder\nmodel: sonnet\n---\n"):
        failing({"builder": text}, "builder", "no frontmatter block")
    failing({"builder": "---\nname: builder\nmodel: sonnet\n  ---\n---\n"}, "builder", "line 4: ", "holds ---")
    failing({"builder": "---\nname: builder\nmodel: sonnet\n  ---\n"}, "builder", "no closing ---")


def test_check_fails_with_a_reason_without_pyyaml():
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, {"builder": agent_text("builder")})
        hide = (
            "import runpy, sys; sys.modules['yaml'] = None; "
            f"sys.argv = [{str(CHECK)!r}, {str(root)!r}]; runpy.run_path({str(CHECK)!r}, run_name='__main__')"
        )
        p = subprocess.run([sys.executable, "-E", "-c", hide], capture_output=True, text=True)
    assert p.returncode == 1, p.stdout + p.stderr
    assert "pip install pyyaml" in p.stdout, p.stdout + p.stderr


def test_read_only_reviewers_pass():
    passing({n: agent_text(n, Q14[n]) for n in ("correctness-reviewer", "spec-reviewer", "conventions-reviewer")})


def test_non_reviewers_may_edit():
    passing({"builder": agent_text("builder", "sonnet", "Read, Edit, Write, Bash", skills=["tdd"])})


# ---- every agent declares Q14's model ----


def test_agent_with_no_model_fails():
    failing({"builder": agent_text("builder", model=None)}, "builder", "model")


def test_agent_with_a_model_other_than_q14s_fails():
    failing({"builder": agent_text("builder", model="opus")}, "builder", "opus", "sonnet")
    failing({"correctness-reviewer": agent_text("correctness-reviewer", model="sonnet")}, "correctness-reviewer", "opus")
    failing({"spec-reviewer": agent_text("spec-reviewer", model="inherit")}, "spec-reviewer", "inherit")
    failing({"spec-reviewer": agent_text("spec-reviewer", model="claude-sonnet-5-5")}, "spec-reviewer")


def test_every_q14_agent_passes_with_its_model():
    for name, model in Q14.items():
        extra = {"skills": ["implement"]} if name == "story-lead" else {}
        passing({name: agent_text(name, model, "Read, Edit, Write, Bash" if "reviewer" not in name else READ_ONLY, **extra)})


def test_unknown_agent_name_fails():
    failing({"mystery": agent_text("mystery", "sonnet")}, "mystery", "not in the Q14 table")


# ---- names match files ----


def test_name_must_match_the_file():
    failing({"builder": agent_text("remediator", "opus")}, "builder", "remediator")
    failing({"builder": "# no frontmatter\n"}, "builder", "frontmatter")
    failing({"builder": agent_text("builder").replace("name: builder\n", "")}, "builder", "name")


# ---- preloads ----


def test_no_agent_preloads_program_or_review():
    for skill in ("program", "review", "10x:program", "10x:review"):
        failing({"builder": agent_text("builder", skills=["tdd", skill])}, "builder", skill.split(":")[-1])


def test_only_the_story_lead_preloads_implement():
    failing({"builder": agent_text("builder", skills=["implement"])}, "builder", "implement")
    failing({"remediator": agent_text("remediator", "opus", skills=["10x:implement"])}, "remediator", "implement")
    passing({"story-lead": agent_text("story-lead", "opus", "Agent, Read, Bash, Write", skills=["implement"])})


def test_preloads_are_read_in_every_yaml_form():
    for shape in ("skills: [tdd, program]", "skills: tdd, review", "skills: [tdd, 10x:review]"):
        failing({"builder": agent_text("builder", extra=shape)}, "builder", "preloads")
    failing({"builder": agent_text("builder", extra="skills: {tdd: true}")}, "builder", "skills")


def test_tdd_preload_is_allowed():
    passing({"builder": agent_text("builder", skills=["tdd"])})


# ---- the real tree ----


def test_real_tree_passes():
    p = subprocess.run([sys.executable, "-E", str(CHECK)], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stdout + p.stderr
    for name in ("correctness-reviewer", "spec-reviewer", "conventions-reviewer"):
        assert f"ok agents/{name}" in p.stdout, p.stdout


def test_real_reviewers_match_q14_and_are_read_only():
    for name in ("correctness-reviewer", "spec-reviewer", "conventions-reviewer"):
        text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
        assert f"model: {Q14[name]}\n" in text, name
        assert "Edit" not in text.split("---")[1] and "Write" not in text.split("---")[1], name


def test_code_review_is_retired():
    assert not (ROOT / "skills/code-review").exists()
    assert (ROOT / "skills/review/SKILL.md").is_file()


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
    print("ok")


if __name__ == "__main__":
    main()
