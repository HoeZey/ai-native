#!/usr/bin/env python3
"""Self-check for the hook-definition part of the package check.

Run: python3 scripts/test_check_hooks.py

The seam is the package check: `python3 scripts/check-hooks.py [ROOT]` (and
`scripts/check-skills.py [ROOT]`, which calls it) reads `<ROOT>/hooks/hooks.json`,
the scripts it runs, `<ROOT>/agents/` and `<ROOT>/.claude-plugin/plugin.json`,
and exits non-zero on a problem. Each case builds a small tree, runs that
command, and asserts the exit code and the named problem. The last cases run
the real tree.
"""

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK_HOOKS = ROOT / "scripts/check-hooks.py"
CHECK_SKILLS = ROOT / "scripts/check-skills.py"

SCRIPT = 'PLUGIN = "10x"\nRULE_AGENTS = ("story-lead",)\n'


def hooks_json(command='python3 "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py"', matcher="Bash|Write", event="PreToolUse"):
    group = {"hooks": [{"type": "command", "command": command}]}
    if matcher is not None:
        group["matcher"] = matcher
    return {"hooks": {event: [group]}}


def make_tree(tmp, config=None, script=SCRIPT, agents=("story-lead",), plugin="10x", raw=None):
    root = pathlib.Path(tmp)
    (root / "hooks").mkdir()
    (root / "hooks" / "hooks.json").write_text(raw if raw is not None else json.dumps(config or hooks_json()))
    if script is not None:
        (root / "hooks" / "guard.py").write_text(script)
    (root / "agents").mkdir()
    for name in agents:
        (root / "agents" / f"{name}.md").write_text(f"---\nname: {name}\n---\n")
    if plugin is not None:
        (root / ".claude-plugin").mkdir()
        (root / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": plugin}))
    return root


def run(command_path, root):
    p = subprocess.run([sys.executable, "-E", str(command_path), str(root)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def failing(*needles, **tree):
    with tempfile.TemporaryDirectory() as tmp:
        root = make_tree(tmp, **tree)
        code, out = run(CHECK_HOOKS, root)
        assert code == 1, f"expected the hook check to fail:\n{out}"
        for needle in needles:
            assert needle in out, f"{needle!r} missing from:\n{out}"
        # The package check runs the same rules.
        code, out = run(CHECK_SKILLS, root)
        assert code == 1 and "hooks/hooks.json" in out, f"package check did not fail:\n{out}"


def passing(**tree):
    with tempfile.TemporaryDirectory() as tmp:
        root = make_tree(tmp, **tree)
        code, out = run(CHECK_HOOKS, root)
        assert code == 0 and "ok hooks/hooks.json" in out, f"expected the hook check to pass:\n{out}"


def test_a_well_formed_hook_config_passes():
    passing()
    passing(config=hooks_json(matcher=None))
    passing(config=hooks_json(command='python3 "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py" --flag'))
    passing(script="print('no rules declared')\n")  # a script with no RULE_AGENTS or PLUGIN has nothing to match


def test_a_tree_with_no_hooks_is_not_checked():
    with tempfile.TemporaryDirectory() as tmp:
        code, out = run(CHECK_HOOKS, tmp)
        assert code == 0 and out == "", out


def test_a_referenced_script_must_exist_inside_the_plugin():
    failing("hooks/missing.py", config=hooks_json(command='python3 "${CLAUDE_PLUGIN_ROOT}/hooks/missing.py"'))
    failing("not a file in the plugin", script=None)
    with tempfile.TemporaryDirectory() as tmp:  # a script that exists, but outside the plugin
        (pathlib.Path(tmp) / "outside.py").write_text("")
        plugin = pathlib.Path(tmp) / "plugin"
        plugin.mkdir()
        root = make_tree(plugin, config=hooks_json(command='python3 "${CLAUDE_PLUGIN_ROOT}/../outside.py"'))
        code, out = run(CHECK_HOOKS, root)
        assert code == 1 and "../outside.py" in out, out
    failing("hooks", config=hooks_json(command='python3 "${CLAUDE_PLUGIN_ROOT}/hooks"'))  # a directory is not a script


def test_a_command_must_run_a_plugin_script():
    failing("runs no script", config=hooks_json(command="python3 hooks/guard.py"))
    failing("runs no script", config=hooks_json(command="echo hi"))


def test_every_script_of_a_command_is_checked():
    command = 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/guard.py" && python3 "${CLAUDE_PLUGIN_ROOT}/hooks/other.py"'
    failing("hooks/other.py", config=hooks_json(command=command))


def test_agent_names_in_rules_must_have_definitions():
    failing("story-lead", "agents/story-lead.md", agents=())
    failing("ghost", script='PLUGIN = "10x"\nRULE_AGENTS = ("story-lead", "ghost")\n')
    passing(script='PLUGIN = "10x"\nRULE_AGENTS = ["story-lead", "builder"]\n', agents=("story-lead", "builder"))


def test_rule_agents_must_be_a_literal_list_of_names():
    failing("RULE_AGENTS must be a literal", script='RULE_AGENTS = ["a" + "b"]\n')
    failing("RULE_AGENTS must be a literal", script="RULE_AGENTS = 'story-lead'\n")
    failing("RULE_AGENTS must be a literal", script="RULE_AGENTS = (1, 2)\n")


def test_tools_a_script_polices_must_be_selected_by_its_matcher():
    guarded = 'PLUGIN = "10x"\nRULE_AGENTS = ("story-lead",)\nGUARDED_TOOLS = ("Bash", "Agent", "Write")\n'
    passing(script=guarded, config=hooks_json(matcher="Bash|Agent|Write|Edit"))
    passing(script=guarded, config=hooks_json(matcher=None))  # no matcher selects every tool
    passing(script=guarded, config=hooks_json(matcher=".*"))
    failing("Agent", "GUARDED_TOOLS", script=guarded, config=hooks_json(matcher="Bash|Write"))
    failing("Write", "GUARDED_TOOLS", script=guarded, config=hooks_json(matcher="Bash|Agent|WriteFile"))
    failing("Bash", "Agent", script=guarded, config=hooks_json(matcher="Edit"))  # every missing tool is named
    failing("GUARDED_TOOLS must be a literal", script='GUARDED_TOOLS = ("Bash",) + ("Agent",)\n')
    failing("GUARDED_TOOLS must be a literal", script='GUARDED_TOOLS = "Bash"\n')
    failing("GUARDED_TOOLS must be a literal", script="GUARDED_TOOLS = (1,)\n")
    # The matcher is read the way Claude Code reads it: a whole-name match, so `Bash` does not select `BashOutput`.
    failing("BashOutput", script='GUARDED_TOOLS = ("BashOutput",)\n', config=hooks_json(matcher="Bash"))


def test_the_plugin_namespace_in_a_script_must_match_plugin_json():
    failing("PLUGIN is 'other'", "'10x'", script='PLUGIN = "other"\nRULE_AGENTS = ("story-lead",)\n')
    passing(plugin=None)  # no manifest to compare with


def test_an_event_must_be_one_claude_code_knows():
    failing("PreToolUze: is not a Claude Code hook event", config=hooks_json(event="PreToolUze"))
    failing("preToolUse: is not a Claude Code hook event", config=hooks_json(event="preToolUse"))
    failing("SessionBegin: is not a Claude Code hook event", config=hooks_json(event="SessionBegin", matcher=None))
    for event in ("PreToolUse", "PostToolUse", "SessionStart", "SubagentStop", "UserPromptSubmit", "Stop"):
        passing(config=hooks_json(event=event))


def test_malformed_hook_config_fails_with_a_reason():
    failing("cannot be read as JSON", raw="{ not json")
    failing("no `hooks` object", raw="[]")
    failing("no `hooks` object", raw=json.dumps({"hooks": []}))
    failing("PreToolUse: is not a list", raw=json.dumps({"hooks": {"PreToolUse": {}}}))
    failing("no `hooks` list", raw=json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash"}]}}))
    failing("is not a regular expression", config=hooks_json(matcher="Bash(("))
    failing("is not a string", config=hooks_json(matcher=7))
    failing("has no `type`", raw=json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"command": "x"}]}]}}))


# ---- the real tree ----


def test_the_real_hook_config_passes_the_package_check():
    code, out = run(CHECK_HOOKS, ROOT)
    assert code == 0 and "ok hooks/hooks.json" in out, out
    code, out = run(CHECK_SKILLS, ROOT)
    assert code == 0 and "ok hooks/hooks.json" in out, out


def test_the_real_pre_tool_use_hook_is_declared_and_its_agents_exist():
    config = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]
    commands = [h["command"] for g in config["PreToolUse"] for h in g["hooks"]]
    assert any("hooks/pre_tool_use.py" in c for c in commands), commands
    source = (ROOT / "hooks/pre_tool_use.py").read_text()
    rule_agents = re.search(r"^RULE_AGENTS = \((.*)\)$", source, re.M).group(1)
    names = re.findall(r'"([^"]+)"', rule_agents)
    assert names and all((ROOT / "agents" / f"{n}.md").is_file() for n in names), names


def test_the_real_hook_declares_the_tools_it_polices_and_the_matcher_selects_them():
    source = (ROOT / "hooks/pre_tool_use.py").read_text()
    tools = re.findall(r'"([A-Za-z]+)"', re.search(r"^GUARDED_TOOLS = \((.*)\)$", source, re.M).group(1))
    assert "Agent" in tools and "Bash" in tools and "Write" in tools, tools  # the plan gate needs Agent
    matcher = json.loads((ROOT / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"][0]["matcher"]
    assert all(re.fullmatch(matcher, tool) for tool in tools), (matcher, tools)


def test_dropping_agent_from_the_real_matcher_fails_the_check():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for rel in ("hooks", ".claude-plugin", "agents"):
            shutil.copytree(ROOT / rel, root / rel)
        config = json.loads((root / "hooks/hooks.json").read_text())
        config["hooks"]["PreToolUse"][0]["matcher"] = "Bash|Edit|Write|MultiEdit|NotebookEdit"
        (root / "hooks/hooks.json").write_text(json.dumps(config))
        code, out = run(CHECK_HOOKS, root)
        assert code == 1 and "Agent" in out and "GUARDED_TOOLS" in out, out


def test_renaming_an_agent_the_real_hook_names_fails_the_check():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for rel in ("hooks", ".claude-plugin"):
            shutil.copytree(ROOT / rel, root / rel)
        (root / "agents").mkdir()
        shutil.copy(ROOT / "agents/story-lead.md", root / "agents/story-lead.md")
        code, out = run(CHECK_HOOKS, root)
        assert code == 0, out
        (root / "agents/story-lead.md").rename(root / "agents/lead.md")
        code, out = run(CHECK_HOOKS, root)
        assert code == 1 and "story-lead" in out, out


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print("ok")


if __name__ == "__main__":
    main()
