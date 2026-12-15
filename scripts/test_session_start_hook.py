#!/usr/bin/env python3
"""Hook contract test for the plugin's SessionStart hook.

Reads hooks/hooks.json, takes the SessionStart command line exactly as declared,
and runs it the way Claude Code does: through a shell, with CLAUDE_PLUGIN_ROOT
pointing at this repo, CLAUDE_PROJECT_DIR and the cwd set to the session's
project, and the SessionStart JSON on stdin. Temporary git repos, with and
without context/INDEX.md.

Run: python3 scripts/test_session_start_hook.py
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOOKS_JSON = ROOT / "hooks" / "hooks.json"

FRONT_MATTER = [
    "layout: features",
    "current_feature: demo",
    "board: planning/board.md",
]
BODY_LINE = "BODY-MARKER read the feature index next"
INDEX_WITH_FRONT_MATTER = "---\n" + "\n".join(FRONT_MATTER) + "\n---\n\n# Docs router\n\n" + BODY_LINE + "\n"


def session_start_command() -> str:
    hooks = json.loads(HOOKS_JSON.read_text())["hooks"]["SessionStart"]
    commands = [h["command"] for group in hooks for h in group["hooks"] if h["type"] == "command"]
    assert len(commands) == 1, f"expected one SessionStart command, found {commands}"
    return commands[0]


def session_start_stdin(cwd: pathlib.Path) -> str:
    return json.dumps(
        {
            "session_id": "00000000-0000-4000-8000-000000000001",
            "transcript_path": str(cwd / "transcript.jsonl"),
            "cwd": str(cwd),
            "permission_mode": "default",
            "hook_event_name": "SessionStart",
            "source": "startup",
            "model": "claude-sonnet-5-5",
        }
    )


def run_hook(project: pathlib.Path) -> subprocess.CompletedProcess:
    """Run the declared command for a session started in `project`: CLAUDE_PROJECT_DIR, the process cwd and the stdin
    `cwd` all name it."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    env["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
    env["CLAUDE_PROJECT_DIR"] = str(project)
    return subprocess.run(
        ["sh", "-c", session_start_command()],
        cwd=project,
        env=env,
        input=session_start_stdin(project),
        capture_output=True,
        text=True,
        timeout=30,
    )


def make_repo(tmp: str, index_text: str | None, context_dir: bool = True) -> pathlib.Path:
    project = pathlib.Path(tmp)
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    if context_dir:
        (project / "context").mkdir()
    if index_text is not None:
        (project / "context" / "INDEX.md").write_text(index_text)
    return project


def check_silent(result: subprocess.CompletedProcess, label: str) -> None:
    assert result.returncode == 0, f"{label}: exit {result.returncode}, stderr {result.stderr!r}"
    assert result.stdout == "", f"{label}: expected empty output, got {result.stdout!r}"


def test_prints_front_matter() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        result = run_hook(make_repo(tmp, INDEX_WITH_FRONT_MATTER))
    assert result.returncode == 0, f"exit {result.returncode}, stderr {result.stderr!r}"
    for line in FRONT_MATTER:
        assert line in result.stdout.splitlines(), f"front matter line {line!r} missing from {result.stdout!r}"
    assert BODY_LINE not in result.stdout, "the INDEX body must not be printed"


def test_silent_without_index() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        check_silent(run_hook(make_repo(tmp, None, context_dir=False)), "no context/")
    with tempfile.TemporaryDirectory() as tmp:
        check_silent(run_hook(make_repo(tmp, None, context_dir=True)), "context/ without INDEX.md")


def test_session_started_in_subdirectory() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        sub = make_repo(tmp, INDEX_WITH_FRONT_MATTER) / "packages" / "app"
        sub.mkdir(parents=True)
        result = run_hook(sub)
    assert result.returncode == 0, f"exit {result.returncode}, stderr {result.stderr!r}"
    for line in FRONT_MATTER:
        assert line in result.stdout.splitlines(), f"front matter line {line!r} missing from {result.stdout!r}"


def test_does_not_climb_past_the_repo() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        outer = pathlib.Path(tmp)
        (outer / "context").mkdir()
        (outer / "context" / "INDEX.md").write_text(INDEX_WITH_FRONT_MATTER)
        inner = outer / "other-repo"
        inner.mkdir()
        subprocess.run(["git", "init", "-q", str(inner)], check=True)
        check_silent(run_hook(inner), "repo inside a directory that has context/INDEX.md")
        plain = outer / "not-a-repo"
        plain.mkdir()
        check_silent(run_hook(plain), "plain directory inside a directory that has context/INDEX.md")


def test_silent_without_front_matter() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        check_silent(run_hook(make_repo(tmp, "# Docs router\n\nNo front matter here.\n")), "INDEX.md without front matter")
    with tempfile.TemporaryDirectory() as tmp:
        check_silent(run_hook(make_repo(tmp, "---\nlayout: features\n\nnever closed\n")), "unclosed front matter")


if __name__ == "__main__":
    for test in (
        test_prints_front_matter,
        test_session_started_in_subdirectory,
        test_does_not_climb_past_the_repo,
        test_silent_without_index,
        test_silent_without_front_matter,
    ):
        test()
        print(f"ok {test.__name__}")
    print("ok")
