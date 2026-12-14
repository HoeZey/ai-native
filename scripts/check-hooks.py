#!/usr/bin/env python3
"""Check the plugin's hook definitions (hooks/hooks.json). Called by check-skills.py.

Run on its own: python3 scripts/check-hooks.py [ROOT]. Silent, exit 0, when ROOT
has no hooks/hooks.json (a tree with no hooks has nothing to check).

Rules, each reported as `hooks/hooks.json: message`:

1. The file is a JSON object whose `hooks` maps each event to a list of groups,
   and each group's `hooks` is a list of entries. Each event is one Claude Code
   knows (EVENTS): a misspelled event is ignored at run time, silently. A
   group's `matcher`, when given, is a string that compiles as a regular expression.
2. Every entry has a `type`. A `command` entry runs a script from the plugin:
   its command names at least one `${CLAUDE_PLUGIN_ROOT}/<path>`, and every such
   path is a file inside the plugin. A script that is not there fails the hook
   at run time and says nothing to the user, so this is checked here.
3. A hook script that declares `RULE_AGENTS` (a literal list or tuple of agent
   names, read from the source without running it) names only agents that have an
   `agents/<name>.md`. A rule for a renamed or removed agent would silently stop
   applying. A script that declares `PLUGIN` (a literal string) names the plugin
   in `.claude-plugin/plugin.json`: the hook matches agents as `<plugin>:<agent>`.
4. A hook script that declares `GUARDED_TOOLS` (a literal list or tuple of tool
   names) is run by a group whose `matcher` selects every one of them, as a whole
   tool name. A tool the rules police but the matcher misses never reaches the
   hook, so its rule would silently stop applying (the plan gate needs `Agent`).
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

_NOT_LITERAL = object()  # a PLUGIN, RULE_AGENTS or GUARDED_TOOLS assignment that is not a literal
HOOKS = "hooks/hooks.json"
PLUGIN_JSON = ".claude-plugin/plugin.json"
PLUGIN_ROOT_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s\"']+)")
# The hook events Claude Code documents. `claude plugin validate` (2.1.346) accepts each; it calls others "unknown hook event".
EVENTS = frozenset(
    "PreToolUse PostToolUse PostToolUseFailure PostToolBatch PermissionRequest PermissionDenied Notification "
    "UserPromptSubmit UserPromptExpansion Stop StopFailure SubagentStart SubagentStop PreCompact PostCompact "
    "SessionStart SessionEnd Setup TeammateIdle TaskCreated TaskCompleted Elicitation ElicitationResult ConfigChange "
    "InstructionsLoaded WorktreeCreate WorktreeRemove CwdChanged FileChanged PreModelSwitch PostModelSwitch".split()
)


def _literals(script: Path) -> dict:
    """The top-level `PLUGIN`, `RULE_AGENTS` and `GUARDED_TOOLS` assignments of a Python script, when literal."""
    found = {}
    try:
        tree = ast.parse(script.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return found
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("PLUGIN", "RULE_AGENTS", "GUARDED_TOOLS"):
                try:
                    found[node.targets[0].id] = ast.literal_eval(node.value)
                except ValueError:
                    found[node.targets[0].id] = _NOT_LITERAL
    return found


def _selects(matcher: str, tool: str) -> bool:
    """Whether a hook matcher selects a tool name: a whole-name match, as Claude Code matches (`Bash` is not `BashOutput`)."""
    return re.fullmatch(matcher, tool) is not None


def problems(root: Path) -> list[str]:
    try:
        config = json.loads((root / HOOKS).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"cannot be read as JSON: {e}"]
    events = config.get("hooks") if isinstance(config, dict) else None
    if not isinstance(events, dict):
        return ["no `hooks` object mapping events to hook groups"]

    out: list[str] = []
    scripts: list[tuple[str, Path, str | None]] = []  # the script, and the matcher of the group that runs it
    for event, groups in events.items():
        if event not in EVENTS:
            out.append(f"{event}: is not a Claude Code hook event (known: {', '.join(sorted(EVENTS))})")
        if not isinstance(groups, list):
            out.append(f"{event}: is not a list of hook groups")
            continue
        for n, group in enumerate(groups, 1):
            where = f"{event} group {n}"
            entries = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(entries, list):
                out.append(f"{where}: has no `hooks` list")
                continue
            matcher = group.get("matcher")
            if matcher is not None:
                if not isinstance(matcher, str):
                    out.append(f"{where}: matcher {matcher!r} is not a string")
                    matcher = None
                else:
                    try:
                        re.compile(matcher)
                    except re.error as e:
                        out.append(f"{where}: matcher {matcher!r} is not a regular expression ({e})")
            for entry in entries:
                if not isinstance(entry, dict) or not isinstance(entry.get("type"), str):
                    out.append(f"{where}: an entry has no `type`")
                    continue
                if entry["type"] != "command":
                    continue
                command = entry.get("command")
                paths = PLUGIN_ROOT_PATH.findall(command) if isinstance(command, str) else []
                if not paths:
                    out.append(f"{where}: command {command!r} runs no script under ${{CLAUDE_PLUGIN_ROOT}}/")
                for rel in paths:
                    script = (root / rel).resolve()
                    if root.resolve() not in script.parents or not script.is_file():
                        out.append(f"{where}: command runs {rel!r}, which is not a file in the plugin")
                    else:
                        scripts.append((rel, script, matcher))

    plugin_name = None
    try:
        plugin_name = json.loads((root / PLUGIN_JSON).read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError, AttributeError):
        pass
    for rel, script, matcher in scripts:
        if script.suffix != ".py":
            continue
        literals = _literals(script)
        if "RULE_AGENTS" in literals:
            names = literals["RULE_AGENTS"]
            if not isinstance(names, (list, tuple)) or not all(isinstance(n, str) for n in names):
                out.append(f"{rel}: RULE_AGENTS must be a literal list or tuple of agent names")
            else:
                for name in names:
                    if not (root / "agents" / f"{name}.md").is_file():
                        out.append(f"{rel}: rules name agent {name!r}, but agents/{name}.md does not exist")
        if "GUARDED_TOOLS" in literals:
            tools = literals["GUARDED_TOOLS"]
            if not isinstance(tools, (list, tuple)) or not all(isinstance(t, str) for t in tools):
                out.append(f"{rel}: GUARDED_TOOLS must be a literal list or tuple of tool names")
            else:
                for tool in tools:
                    if matcher is not None and not _selects(matcher, tool):
                        out.append(f"{rel}: GUARDED_TOOLS names {tool!r}, but its hook group's matcher {matcher!r} does not select it")
        if "PLUGIN" in literals and plugin_name is not None and literals["PLUGIN"] != plugin_name:
            out.append(f"{rel}: PLUGIN is {literals['PLUGIN']!r}, but {PLUGIN_JSON} names the plugin {plugin_name!r}")
    return out


def run(root: Path) -> int:
    if not (root / HOOKS).is_file():
        return 0
    found = problems(root)
    for p in found:
        print(f"FAIL {HOOKS}: {p}")
    if not found:
        print(f"ok {HOOKS}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]))
