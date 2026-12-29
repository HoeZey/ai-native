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

import importlib.util
import pathlib
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check-skills.py"

# Q14: the model each plugin agent declares.
Q14 = {
    "story-lead": "opus",
    "review-lead": "opus",
    "builder": "sonnet",
    "correctness-reviewer": "opus",
    "spec-reviewer": "sonnet",
    "conventions-reviewer": "sonnet",
    "remediator": "opus",
    "integrator": "sonnet",
}
READ_ONLY = "Read, Grep, Glob, Bash"
TDD_AND_IMPLEMENT = {
    "tdd": "---\nname: tdd\n---\n\n# TDD\n",
    "implement": "---\nname: implement\n---\n\n# Implement\n",
}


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


def make_root(tmp, agents, skills=None):
    """agents: {file stem: text}. skills: {name: SKILL.md text}, default one valid `tdd`."""
    root = pathlib.Path(tmp)
    for name, text in (skills or {"tdd": "---\nname: tdd\n---\n\n# TDD\n"}).items():
        (root / "skills" / name).mkdir(parents=True)
        (root / "skills" / name / "SKILL.md").write_text(text, encoding="utf-8")
    (root / "agents").mkdir()
    for stem, text in agents.items():
        (root / "agents" / f"{stem}.md").write_text(text, encoding="utf-8")
    return root


def run_check(agents, skills=None):
    """Exit code and output of the package check over a tree holding these agents."""
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, agents, skills)
        p = subprocess.run(
            [sys.executable, "-E", str(CHECK), str(root)], capture_output=True, text=True
        )
        return p.returncode, p.stdout + p.stderr


def failing(agents, *needles, skills=None):
    code, out = run_check(agents, skills)
    assert code == 1, f"expected the package check to fail:\n{out}"
    for needle in needles:
        assert needle in out, f"{needle!r} missing from:\n{out}"
    return out


def passing(agents, skills=None):
    code, out = run_check(agents, skills)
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


def test_scoped_bash_with_a_hash_or_brackets_passes():
    for tools in ("Read, Bash(git log --format=#%h *)", "Read, Bash(git diff [a-z]*)"):
        passing({"spec-reviewer": agent_text("spec-reviewer", tools=tools)})
    for item in ("Bash(git log --format=#%h *)", "Bash(git diff [a-z]*)"):
        block = agent_text("spec-reviewer", tools=None, extra=f"tools:\n  - Read\n  - {item}")
        passing({"spec-reviewer": block})


def test_frontmatter_yaml_cannot_parse_fails():
    failing({"builder": agent_text("builder", extra="description: a: b: [")}, "builder", "not valid YAML")
    failing({"builder": "---\n- just\n- a list\n---\n"}, "builder", "mapping")


# ---- the frontmatter block is the one Claude Code reads ----


def test_the_block_opens_and_closes_on_a_bare_dash_line_at_column_zero():
    passing({"builder": agent_text("builder", skills=["tdd"]).replace("---\n", "--- \t\n")})
    for text in (" ---\nname: builder\nmodel: sonnet\n---\n", "--- x\nname: builder\nmodel: sonnet\n---\n"):
        failing({"builder": text}, "builder", "no frontmatter block")
    failing({"builder": "---\nname: builder\nmodel: sonnet\n  ---\n"}, "builder", "no closing ---")


def test_read_only_reviewers_pass():
    reviewers = {n: agent_text(n, Q14[n]) for n in ("correctness-reviewer", "spec-reviewer")}
    reviewers["conventions-reviewer"] = agent_text("conventions-reviewer", skills=["tdd"])
    passing(reviewers)


def test_non_reviewers_may_edit():
    passing({"builder": agent_text("builder", "sonnet", "Read, Edit, Write, Bash", skills=["tdd"])})


# ---- every agent declares Q14's model ----


def test_agent_with_a_model_other_than_q14s_fails():
    failing({"builder": agent_text("builder", model="opus")}, "builder", "opus", "sonnet")
    failing({"correctness-reviewer": agent_text("correctness-reviewer", model="sonnet")}, "correctness-reviewer", "opus")
    failing({"spec-reviewer": agent_text("spec-reviewer", model="inherit")}, "spec-reviewer", "inherit")
    failing({"spec-reviewer": agent_text("spec-reviewer", model="claude-sonnet-5-5")}, "spec-reviewer")


def test_every_q14_agent_passes_with_its_model():
    preloads = {"story-lead": ["implement"], "builder": ["tdd"], "remediator": ["tdd"], "conventions-reviewer": ["tdd"]}
    for name, model in Q14.items():
        extra = {"skills": preloads[name]} if name in preloads else {}
        tools = "Read, Edit, Write, Bash" if "reviewer" not in name else READ_ONLY
        passing({name: agent_text(name, model, tools, **extra)}, skills=TDD_AND_IMPLEMENT)


def test_the_review_lead_declares_opus():
    tools = "Agent, Read, Grep, Glob, Bash, Write"
    passing({"review-lead": agent_text("review-lead", "opus", tools)})
    failing({"review-lead": agent_text("review-lead", "sonnet", tools)}, "review-lead", "sonnet", "opus")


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
    passing({"story-lead": agent_text("story-lead", "opus", "Agent, Read, Bash, Write", skills=["implement"])}, skills=TDD_AND_IMPLEMENT)


def test_the_story_lead_must_preload_implement():
    lead_tools = "Agent, Read, Bash, Write"
    failing({"story-lead": agent_text("story-lead", "opus", lead_tools)}, "story-lead", "does not preload 'implement'", skills=TDD_AND_IMPLEMENT)
    failing({"story-lead": agent_text("story-lead", "opus", lead_tools, skills=["tdd"])}, "story-lead", "does not preload 'implement'", skills=TDD_AND_IMPLEMENT)
    for shape in ("skills:\n  - implement", "skills:\n  - 10x:implement", "skills: implement", "skills: [10x:implement]"):
        passing({"story-lead": agent_text("story-lead", "opus", lead_tools, extra=shape)}, skills=TDD_AND_IMPLEMENT)


def test_preloads_are_read_in_every_yaml_form():
    for shape in ("skills: [tdd, program]", "skills: tdd, review", "skills: [tdd, 10x:review]"):
        failing({"builder": agent_text("builder", extra=shape)}, "builder", "preloads")
    failing({"builder": agent_text("builder", extra="skills: {tdd: true}")}, "builder", "skills")


def test_builder_remediator_and_conventions_reviewer_must_preload_tdd():
    # The builder and the remediator drive its loop; the conventions reviewer cites its Test rules.
    for name, model in (("builder", "sonnet"), ("remediator", "opus"), ("conventions-reviewer", "sonnet")):
        failing({name: agent_text(name, model)}, name, "does not preload 'tdd'")
        failing({name: agent_text(name, model, skills=[])}, name, "does not preload 'tdd'")
        failing({name: agent_text(name, model, extra="skills: [grill-me]")}, name, "does not preload 'tdd'")
        for shape in ("skills:\n  - tdd", "skills:\n  - 10x:tdd", "skills: tdd", "skills: [tdd]", "skills: [10x:tdd]"):
            passing({name: agent_text(name, model, extra=shape)})
    failing({"conventions-reviewer": agent_text("conventions-reviewer")}, "conventions-reviewer", "Test rules")


def test_other_agents_need_not_preload_tdd():
    passing({n: agent_text(n, Q14[n]) for n in ("correctness-reviewer", "spec-reviewer", "integrator")})


def test_a_preloaded_skill_cannot_disable_model_invocation():
    # A subagent does not get such a skill, so the preload would do nothing and say nothing.
    disabled = "---\nname: tdd\ndisable-model-invocation: true\n---\n\n# TDD\n"
    failing({"builder": agent_text("builder", skills=["tdd"])}, "builder", "tdd", "disable-model-invocation", skills={"tdd": disabled})
    failing({"remediator": agent_text("remediator", "opus", skills=["10x:tdd"])}, "remediator", "disable-model-invocation", skills={"tdd": disabled})
    explicit_false = "---\nname: tdd\ndisable-model-invocation: false\n---\n\n# TDD\n"
    passing({"builder": agent_text("builder", skills=["tdd"])}, skills={"tdd": explicit_false})
    # A skill nobody preloads may disable it.
    both = {"tdd": "---\nname: tdd\n---\n\n# TDD\n", "program": "---\nname: program\ndisable-model-invocation: true\n---\n\n# Program\n"}
    passing({"builder": agent_text("builder", skills=["tdd"])}, skills=both)


def test_the_story_leads_implement_preload_needs_a_skill_that_models_may_load():
    disabled = "---\nname: implement\ndisable-model-invocation: true\n---\n\n# Implement\n"
    lead = agent_text("story-lead", "opus", "Agent, Read, Bash, Write", skills=["implement"])
    failing({"story-lead": lead}, "story-lead", "disable-model-invocation", skills={"implement": disabled})
    passing({"story-lead": lead}, skills={"implement": "---\nname: implement\n---\n\n# Implement\n"})


def test_preloading_a_missing_skill_fails():
    # A preload of a skill that does not exist loads nothing, and Claude Code says nothing.
    failing({"builder": agent_text("builder", skills=["tdd", "grill-me"])}, "builder", "grill-me", "does not exist")
    failing({"builder": agent_text("builder", skills=["10x:tdd"])}, "builder", "tdd", "does not exist", skills={"other": "---\nname: other\n---\n"})
    lead = agent_text("story-lead", "opus", "Agent, Read, Bash, Write", skills=["implement"])
    failing({"story-lead": lead}, "story-lead", "implement", "does not exist")
    # The folder alone is not the skill: its SKILL.md must be there.
    with tempfile.TemporaryDirectory() as tmp:
        root = make_root(tmp, {"story-lead": lead})
        (root / "skills" / "implement").mkdir()
        (root / "skills" / "implement" / "README.md").write_text("# not a skill\n", encoding="utf-8")
        p = subprocess.run([sys.executable, "-E", str(CHECK), str(root)], capture_output=True, text=True)
    assert p.returncode == 1 and "does not exist" in p.stdout, p.stdout + p.stderr
    passing({"story-lead": lead}, skills=TDD_AND_IMPLEMENT)


# ---- the real tree ----


def real_frontmatter(name):
    spec = importlib.util.spec_from_file_location("check_agents", ROOT / "scripts/check-agents.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.frontmatter((ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8"))


def test_real_builder_and_remediator_preload_tdd_and_match_q14():
    for name in ("builder", "remediator"):
        data = real_frontmatter(name)
        assert data["model"] == Q14[name], name
        assert data["skills"] == ["tdd"], name
        # full edit plus Bash, and no Agent: a nested agent launches nothing
        tools = {t.strip() for t in data["tools"].split(",")}
        assert {"Edit", "Write", "Bash"} <= tools and "Agent" not in tools, name


def test_real_conventions_reviewer_preloads_tdd_for_its_test_rules():
    data = real_frontmatter("conventions-reviewer")
    assert data["model"] == Q14["conventions-reviewer"] and data["skills"] == ["tdd"]
    tdd = (ROOT / "skills/tdd/SKILL.md").read_text(encoding="utf-8")
    assert re.search(r"^## Test rules$", tdd, re.M), "skills/tdd/SKILL.md has no Test rules section"


def test_real_story_lead_preloads_only_implement_and_integrator_nothing():
    lead = real_frontmatter("story-lead")
    assert lead["model"] == Q14["story-lead"] and lead["skills"] == ["implement"]
    tools = {t.strip() for t in lead["tools"].split(",")}
    # launches the builder, the reviewers and the remediator; writes only its own log (a prose rule until CP-12)
    assert {"Agent", "Read", "Bash", "Write"} <= tools and not tools & {"Edit", "MultiEdit", "NotebookEdit"}, tools
    integrator = real_frontmatter("integrator")
    assert integrator["model"] == Q14["integrator"] and not integrator.get("skills")
    tools = {t.strip() for t in integrator["tools"].split(",")}
    assert {"Edit", "Write", "Bash"} <= tools and not tools & {"Agent", "Task"}, tools
    owners = [p.stem for p in sorted((ROOT / "agents").glob("*.md")) if "implement" in {s.removeprefix("10x:") for s in real_frontmatter(p.stem).get("skills") or []}]
    assert owners == ["story-lead"], owners


def test_real_review_lead_launches_agents_and_preloads_nothing():
    lead = real_frontmatter("review-lead")
    assert lead["model"] == Q14["review-lead"] and not lead.get("skills")
    tools = {t.strip() for t in lead["tools"].split(",")}
    assert {"Agent", "Read", "Grep", "Glob", "Bash", "Write"} == tools, tools


def review_lead_return():
    text = (ROOT / "agents/review-lead.md").read_text(encoding="utf-8")
    m = re.search(r"^## Return\n.*?```\n(.*?)```", text, re.S | re.M)
    assert m, "review-lead has no Return block"
    return {line.split(":", 1)[0]: line for line in m.group(1).splitlines() if ":" in line}


def test_real_review_lead_returns_its_next_f_id_and_ids_every_line():
    fields = review_lead_return()
    assert "Next F id" in fields, sorted(fields)
    for field in ("Fixed", "Rejected findings", "Follow-ups", "Needs-human"):
        assert "F<n>" in fields[field], fields[field]
    text = (ROOT / "agents/review-lead.md").read_text(encoding="utf-8")
    # a relaunch must not reuse an id the crashed review-lead already gave
    assert "the next id after the highest `F<n>` in `Review log`" in text


def test_real_remediator_names_the_review_lead_wherever_it_names_its_program_launcher():
    """The review-lead launches the program-mode remediator for the final review,
    so no line may name the program-lead as its only program-mode launcher."""
    text = (ROOT / "agents/remediator.md").read_text(encoding="utf-8")
    hits = [f"{n}: {line.strip()[:90]}" for n, line in enumerate(text.splitlines(), 1)
            if "program-lead" in line and "review-lead" not in line]
    assert not hits, "names the program-lead without the review-lead:\n" + "\n".join(hits)
    assert "review-lead" in real_frontmatter("remediator")["description"]


def test_real_reviewers_take_a_scoped_re_review_from_either_lead():
    """The story-lead and the review-lead both send scoped re-reviews, keep the
    ids, and rule on what the reviewer declines: no reviewer names one of them."""
    for name in ("correctness-reviewer", "spec-reviewer", "conventions-reviewer"):
        text = (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")
        assert "story-lead" not in text, name
        assert "From the second round the lead that launched you sends a scoped re-review" in text, name


def test_real_review_lead_numbers_past_every_id_the_program_lead_sent():
    """The program-lead sends a head, check or smoke item under the review-lead's
    last `Next F id`; the review-lead must not give that id to its own next
    finding, and a crash relaunch must see it in the review log."""
    text = (ROOT / "agents/review-lead.md").read_text(encoding="utf-8")
    slot = next(l for l in text.splitlines() if l.startswith("- `Next F id`"))
    for phrase in (
        "keep that id",
        "log `received F<n>",
        "an item that comes without an id gets your next one",
        "past the highest id you have received or used",
    ):
        assert phrase in slot, (phrase, slot)
    assert "received or used" in review_lead_return()["Next F id"]
    # every kind of item the program-lead sends back is one the loop takes up
    assert "that message is `Answers`, or a head, check or smoke failure to fix" in text
    assert "Take it as an item under the `F<n>` it carries" in text


def test_real_remediator_defines_both_modes():
    text = (ROOT / "agents/remediator.md").read_text(encoding="utf-8")
    assert "| `story` |" in text and "| `program` |" in text and "## Program mode" in text
    assert "not defined yet" not in text and "pre-existing" in text and "integrator report" in text.lower()


CD_CHAIN = re.compile(r"\bcd\s+\S[^\n`]*?&&")
CD_PREFIX = re.compile(r"(?i)start every (?:shell )?command with")


def test_no_agent_or_skill_text_chains_cd_before_a_command():
    """Claude Code refuses `cd <dir>` chained with git without an approval, and a
    headless run has no one to approve. Agents run from the worktree, use
    `git -C <path>`, and give other tools a path flag or an absolute path."""
    hits = []
    files = sorted(ROOT.glob("agents/*.md")) + sorted(ROOT.glob("skills/*/*.md"))
    for path in files:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if CD_CHAIN.search(line) or CD_PREFIX.search(line):
                hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:100]}")
    assert not hits, "tells agents to chain cd before a command:\n" + "\n".join(hits)


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
    print("ok")


if __name__ == "__main__":
    main()
