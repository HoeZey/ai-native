#!/usr/bin/env python3
"""Check the plugin's agent definitions (agents/*.md). Called by check-skills.py.

Run on its own: python3 scripts/check-agents.py [ROOT]. Needs PyYAML.

The frontmatter block opens on line 1 and closes on the first later line, both
being `---` at column 0 with nothing after it but spaces or tabs. Claude Code
may instead close the block at the first `---` anywhere, so any other `---`
inside the block (`a---b`, an indented `  ---`) fails, naming the line: every
reading then gives the same block. The block is read with PyYAML (safe_load),
so this check sees each value exactly as YAML reads it. A block that is not
valid YAML, is not a mapping, or gives a key twice or an unhashable key fails.

Rules, each reported as `agents/<file>: message`:

1. The frontmatter `name:` equals the file name.
2. Every agent declares `model:`, and it is the one Q14 lists for that agent
   (MODELS below). An agent name not in the table fails, so a new agent is a
   decision made here first.
3. A reviewer (name ends in `-reviewer`) names its `tools:`, and every one is on
   the read-only allowlist: Read, Grep, Glob, Bash (scoped forms such as
   `Bash(git diff *)` included). `tools:` is a YAML list of strings or one
   comma-separated string; each entry must be one tool name and at most one
   `(scope)` holding no `(`, `)` or `,`, and nothing after it. A comma inside a
   scope therefore fails in both forms: in a flow list `[a, b]` YAML splits on
   it, and Claude Code splits the string form on it. Anything else fails: Edit,
   Write, MultiEdit, NotebookEdit, `*`, Agent or Task (a reviewer could launch a
   writable agent), any `mcp__*` tool, and a `tools:` that is missing, empty, a
   mapping, a number or null (left out, a reviewer inherits every tool). Bash
   can still write a file; the role text forbids it and the nested-agent hook
   limits git.
4. No agent preloads `program` or `review`, and only the story-lead preloads
   `implement` (`skills:`, a list or a comma-separated string, with or without
   the `10x:` prefix). The story-lead must preload it: it runs a program story's
   loop, and without the preload it would run nothing.
5. The builder and the remediator preload `tdd`: it is the test loop each one
   drives.
6. A skill an agent preloads exists: `skills/<name>/SKILL.md` is a file. A
   preload of a missing skill loads nothing and says nothing.
7. A skill an agent preloads does not set `disable-model-invocation: true`.
   Claude Code leaves such a skill out of a subagent's context, so the agent
   would run without it and say nothing. This holds `implement` open for the
   story-lead, which preloads it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # reported by run(), so the package check fails with a reason
    yaml = None

# Q14 (context/features/claude-port/decisions/Q14.md): the model alias each plugin agent declares.
MODELS = {
    "story-lead": "opus",
    "builder": "sonnet",
    "correctness-reviewer": "opus",
    "spec-reviewer": "sonnet",
    "conventions-reviewer": "sonnet",
    "remediator": "opus",
    "integrator": "sonnet",
}
READ_ONLY_TOOLS = {"Read", "Grep", "Glob", "Bash"}
# One allowlisted tool name, optionally one (scope) with no parenthesis or comma in it.
_READ_ONLY_ENTRY = re.compile(r"(Read|Grep|Glob|Bash)(\([^(),]*\))?")
# The line that opens or closes the frontmatter block.
_DELIMITER = re.compile(r"---[ \t]*")
NEVER_PRELOADED = {"program", "review"}
IMPLEMENT_OWNER = "story-lead"
TDD_PRELOADERS = {"builder", "remediator"}
NO_PYYAML = "PyYAML is not installed, so agent definitions cannot be read; run `pip install pyyaml`"


class FrontmatterError(ValueError):
    """The frontmatter block is missing or YAML cannot read it as one mapping."""


if yaml is not None:

    class _UniqueKeyLoader(yaml.SafeLoader):
        """SafeLoader that refuses a key given twice in one mapping."""

        def construct_mapping(self, node, deep=False):
            seen = set()
            for key_node, _ in node.value:
                key = self.construct_object(key_node, deep=deep)
                try:
                    hash(key)
                except TypeError:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"a key is a {type(key).__name__}, not a plain value; give a string", key_node.start_mark
                    ) from None
                if key in seen:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"key {key!r} is given twice; give it once", key_node.start_mark
                    )
                seen.add(key)
            return super().construct_mapping(node, deep=deep)


def frontmatter(text: str) -> dict:
    """The leading `---` block, read by YAML. Raises FrontmatterError."""
    lines = text.split("\n")
    if not _DELIMITER.fullmatch(lines[0]):
        raise FrontmatterError("no frontmatter block (line 1 is not ---)")
    end = next((i for i in range(1, len(lines)) if _DELIMITER.fullmatch(lines[i])), None)
    if end is None:
        raise FrontmatterError("no frontmatter block (no closing ---)")
    for i in range(1, end):
        if "---" in lines[i]:
            raise FrontmatterError(
                f"line {i + 1}: {lines[i]!r} holds ---, where Claude Code may close the frontmatter; "
                "remove it so the block ends only at the closing ---"
            )
    try:
        data = yaml.load("\n".join(lines[1:end]), Loader=_UniqueKeyLoader)
    except yaml.YAMLError as e:
        raise FrontmatterError(f"frontmatter is not valid YAML: {' '.join(str(e).split())}") from None
    if not isinstance(data, dict):
        raise FrontmatterError("frontmatter is not a YAML mapping of key: value")
    return data


def _entries(value) -> list | None:
    """A list value as YAML gives it, or a string split on `,`. None for any other type."""
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        return [part.strip() for part in value.split(",")]
    return None


def _scalar(data: dict, key: str, problems: list[str], missing: str) -> str | None:
    """The key's string value, or None after recording why there is none."""
    value = data.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        problems.append(missing)
        return None
    if not isinstance(value, str):
        problems.append(f"{key}: is {value!r}, not a string")
        return None
    return value.strip()


def _disables_model_invocation(skill_md: Path) -> bool:
    """True when the skill's frontmatter sets disable-model-invocation: true. A missing or unreadable skill is not."""
    try:
        data = frontmatter(skill_md.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, FrontmatterError):
        return False  # the skill check reports a skill it cannot read
    return data.get("disable-model-invocation") is True


def agent_problems(path: Path) -> list[str]:
    stem = path.stem
    try:
        data = frontmatter(path.read_text(encoding="utf-8"))
    except FrontmatterError as e:
        return [str(e)]
    problems: list[str] = []

    name = _scalar(data, "name", problems, "no name: in frontmatter")
    if name is not None and name != stem:
        problems.append(f"name: {name!r} does not match the file name {stem!r}")

    if stem not in MODELS:
        problems.append(f"{stem!r} is not in the Q14 table ({', '.join(MODELS)}); add it there first")
    model = _scalar(data, "model", problems, "no model: in frontmatter (Q14 lists one for every plugin agent)")
    if model is not None and stem in MODELS and model != MODELS[stem]:
        problems.append(f"model: {model!r} but Q14 lists {MODELS[stem]!r}")

    if stem.endswith("-reviewer"):
        tools = _entries(data.get("tools"))
        if tools is None or tools == [] or tools == [""]:
            problems.append(
                f"reviewer tools: is {data.get('tools')!r}; a reviewer without a tools: list inherits "
                "Edit and Write, so name its read-only tools as `tools: A, B` or a YAML list"
            )
            tools = []
        allowed = ", ".join(sorted(READ_ONLY_TOOLS))
        for tool in tools:
            if not (isinstance(tool, str) and _READ_ONLY_ENTRY.fullmatch(tool)):
                problems.append(
                    f"reviewer tools: grants {tool!r}; reviewers may use only {allowed}, each a separate "
                    "entry with at most one (scope) holding no comma or parenthesis"
                )

    skills = data.get("skills")
    entries = _entries(skills) if skills is not None else []
    if entries is None:
        problems.append(f"skills: is {skills!r}; give a list or a comma-separated string")
        entries = []
    preloaded = []
    for skill in entries:
        if not isinstance(skill, str):
            problems.append(f"skills: entry {skill!r} is not a string")
            continue
        bare = skill.removeprefix("10x:")
        preloaded.append(bare)
        if bare in NEVER_PRELOADED:
            problems.append(f"preloads {bare!r}; no agent may")
        elif bare == "implement" and stem != IMPLEMENT_OWNER:
            problems.append(f"preloads 'implement'; only {IMPLEMENT_OWNER} may")
        elif not (skill_md := path.parent.parent / "skills" / bare / "SKILL.md").is_file():
            problems.append(
                f"preloads {bare!r}, but skills/{bare}/SKILL.md does not exist; Claude Code would load "
                "nothing, so name an existing skill or remove the preload"
            )
        elif _disables_model_invocation(skill_md):
            problems.append(
                f"preloads {bare!r}, which sets disable-model-invocation: true; Claude Code does not "
                "load such a skill into a subagent, so remove that line from the skill"
            )
    if stem in TDD_PRELOADERS and "tdd" not in preloaded:
        problems.append(f"does not preload 'tdd'; {stem} drives that loop, so list it under skills:")
    if stem == IMPLEMENT_OWNER and "implement" not in preloaded:
        problems.append(f"does not preload 'implement'; {stem} runs that loop, so list it under skills:")
    return problems


def run(root: Path) -> int:
    if yaml is None:
        print(f"FAIL agents: {NO_PYYAML}")
        return 1
    folder = root / "agents"
    failed = 0
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        problems = agent_problems(path)
        for p in problems:
            print(f"FAIL agents/{path.name}: {p}")
        if problems:
            failed += 1
        else:
            print(f"ok agents/{path.stem}")
    return failed


if __name__ == "__main__":
    sys.exit(1 if run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]) else 0)
