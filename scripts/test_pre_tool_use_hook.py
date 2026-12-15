#!/usr/bin/env python3
"""Hook contract test for the plugin's PreToolUse hook (guardrails, Q4, Q6, Q12 and Q13).

Reads hooks/hooks.json, takes the PreToolUse command line exactly as declared,
and runs it the way Claude Code does: through a shell, with CLAUDE_PLUGIN_ROOT
pointing at this repo, the session's cwd as the process cwd, and the PreToolUse
JSON on stdin (session_id, cwd, tool_name, tool_input, and for a plugin agent's
call agent_id and agent_type `10x:<agent>`; a main-session call has neither).
The main-session rules (the plan gate and the lead gate) key on a marker file
under `.runs/.markers/` named for the call's session_id; a test writes that file
the way the skills do.

The repos are temporary: a user checkout (the main worktree) with a linked
story worktree and a linked program worktree, so "the user's checkout" is
tested against real `.git` layouts. Nothing here runs the refused command: the
hook only decides. A decision is read as Claude Code reads it: exit 0 and no
output means no objection, exit 0 and a `hookSpecificOutput` JSON with
`permissionDecision: "deny"` means refused.

Run: python3 scripts/test_pre_tool_use_hook.py
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from concurrent.futures import Future, ThreadPoolExecutor

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOOKS_JSON = ROOT / "hooks" / "hooks.json"
AGENTS = sorted(p.stem for p in (ROOT / "agents").glob("*.md"))
PLUGIN_AGENTS = [f"10x:{name}" for name in AGENTS]
# The rules differ by agent only for the story-lead's edits, so the long command tables run for a sample.
SAMPLE_AGENTS = ["10x:builder", "10x:story-lead", "10x:correctness-reviewer"]
SESSION = "00000000-0000-4000-8000-000000000008"
GUARDED_TOOLS = ("Bash", "Agent", "Edit", "Write", "MultiEdit", "NotebookEdit")
OTHER_SESSION = "11111111-1111-4111-8111-111111111111"
PLAN, LEAD = "plan", "lead"

ALLOW = "allow"
DENY = "deny"


def declared_pre_tool_use() -> tuple[str, str]:
    """The one PreToolUse group's matcher and command, as hooks.json declares them."""
    groups = json.loads(HOOKS_JSON.read_text())["hooks"]["PreToolUse"]
    assert len(groups) == 1, f"expected one PreToolUse group, found {groups}"
    commands = [h["command"] for h in groups[0]["hooks"] if h["type"] == "command"]
    assert len(commands) == 1, f"expected one PreToolUse command, found {commands}"
    return groups[0].get("matcher", ""), commands[0]


def git(*args: str, cwd: pathlib.Path) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class Sandbox:
    """A user checkout with a linked story worktree and a linked program worktree."""

    def __init__(self, tmp: str):
        base = pathlib.Path(tmp).resolve()
        self.base = base
        self.user = base / "user-checkout"
        self.user.mkdir()
        git("init", "-q", "-b", "main", cwd=self.user)
        git("config", "user.email", "hook-test@example.invalid", cwd=self.user)
        git("config", "user.name", "Hook Test", cwd=self.user)
        (self.user / "src").mkdir()
        (self.user / "src" / "app.py").write_text("print('app')\n")
        (self.user / "README.md").write_text("# demo\n")
        (self.user / "context").mkdir()
        (self.user / "context" / ".ai-native.yml").write_text(json.dumps({"root": "context"}) + "\n")
        (self.user / "context" / "INDEX.md").write_text("# index\n")
        (self.user / ".runs").mkdir()
        git("add", "-A", cwd=self.user)
        git("commit", "-q", "-m", "init", cwd=self.user)
        self.worktrees = base / "user-checkout.worktrees" / "run-1"
        self.story = self.worktrees / "CP-08"
        self.program = self.worktrees / "program"
        git("worktree", "add", "-q", "-b", "story/demo/CP-08", str(self.story), cwd=self.user)
        git("worktree", "add", "-q", "-b", "program/demo", str(self.program), cwd=self.user)
        (self.user / "src" / "sub").mkdir()
        self.user_subdir = self.user / "src" / "sub"
        self.story_subdir = self.story / "src"

    def call(self, tool_name: str, tool_input: dict, cwd: pathlib.Path, agent: str | None = None, **kw) -> dict:
        return hook_call(tool_name, tool_input, cwd, agent, **kw)

    def bash(self, command: str, cwd: pathlib.Path, agent: str | None = None, **kw) -> dict:
        return hook_call("Bash", {"command": command, "description": "hook test"}, cwd, agent, **kw)

    def mark(self, kind: str, session: str = SESSION, tree: pathlib.Path | None = None) -> pathlib.Path:
        """Write a session's marker the way the skills do: `.runs/.markers/<session_id>.<kind>` in a checkout."""
        folder = (tree or self.user) / ".runs" / ".markers"
        folder.mkdir(parents=True, exist_ok=True)
        marker = folder / f"{session}.{kind}"
        marker.write_text(f"{kind} marker for session {session}\n")
        return marker


POOL = ThreadPoolExecutor(max_workers=8)
_pending: list[tuple[Future, str, str]] = []


class Pending:
    """A hook run in flight. Indexing it waits for the result dict."""

    def __init__(self, future: Future):
        self.future = future

    def __getitem__(self, key: str):
        return self.future.result()[key]

    def __repr__(self) -> str:
        return repr(self.future.result())


def hook_call(
    tool_name: str,
    tool_input: dict,
    cwd: pathlib.Path,
    agent: str | None = None,
    path_prefix: pathlib.Path | None = None,
    session: str | None = SESSION,
    project_dir: pathlib.Path | None = None,
) -> Pending:
    """Run the declared command on one tool call; the result is {decision, reason, code, stdout, stderr}."""
    _, command = declared_pre_tool_use()
    payload = {
        "session_id": session,
        "transcript_path": str(cwd / "transcript.jsonl"),
        "cwd": str(cwd),
        "permission_mode": "default",
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": tool_input,
        "tool_use_id": "toolu_01HOOKTEST",
    }
    if agent is not None:
        payload["agent_id"] = "a0123456789abcdef"
        payload["agent_type"] = agent
    return Pending(POOL.submit(run_declared, command, json.dumps(payload), cwd, path_prefix, project_dir))


@contextmanager
def scratch():
    """A temp dir that lives until every queued hook run has finished and been checked."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            yield tmp
        except BaseException:
            for future, _, _ in _pending:
                future.exception()
            _pending.clear()
            raise
        flush()


def run_declared(
    command: str, stdin: str, cwd: pathlib.Path, path_prefix: pathlib.Path | None = None, project_dir: pathlib.Path | None = None
) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "GIT_"))}
    if path_prefix is not None:  # a stand-in `git` the hook finds first
        env["PATH"] = f"{path_prefix}{os.pathsep}{env.get('PATH', '')}"
    env["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
    env["CLAUDE_PROJECT_DIR"] = str(project_dir or cwd)
    result = subprocess.run(
        ["sh", "-c", command], cwd=cwd, env=env, input=stdin, capture_output=True, text=True, timeout=60
    )
    out = {"code": result.returncode, "stdout": result.stdout, "stderr": result.stderr, "decision": None, "reason": ""}
    if result.returncode == 0 and result.stdout.strip() == "":
        out["decision"] = ALLOW
    elif result.returncode == 0:
        specific = json.loads(result.stdout).get("hookSpecificOutput", {})
        assert specific.get("hookEventName") == "PreToolUse", f"unexpected hook output {result.stdout!r}"
        out["decision"] = specific.get("permissionDecision")
        out["reason"] = specific.get("permissionDecisionReason", "")
    return out


def expect(result, want: str, label: str) -> None:
    """Queue the check of one hook run; flush() reports every miss of the test together."""
    if isinstance(result, Pending):
        _pending.append((result.future, want, label))
    else:
        check(result, want, label)


def flush() -> None:
    queued, _pending[:] = list(_pending), []
    misses = []
    for future, want, label in queued:
        try:
            check(future.result(), want, label)
        except AssertionError as miss:
            misses.append(str(miss))
    assert not misses, f"{len(misses)} of {len(queued)} calls missed:\n" + "\n".join(misses[:12])


def check(result: dict, want: str, label: str) -> None:
    assert result["code"] == 0, f"{label}: hook exited {result['code']}; stderr {result['stderr']!r}"
    assert result["decision"] == want, (
        f"{label}: expected {want}, got {result['decision']!r} (stdout {result['stdout']!r}, stderr {result['stderr']!r})"
    )
    if want == DENY:
        assert result["reason"].strip(), f"{label}: a refusal must say why"


# ---------------------------------------------------------------------------
# The declared hook


def test_declared_hook_covers_the_guarded_tools() -> None:
    matcher, command = declared_pre_tool_use()
    assert "${CLAUDE_PLUGIN_ROOT}/hooks/pre_tool_use.py" in command, command
    for tool in GUARDED_TOOLS:
        assert re.fullmatch(matcher, tool), f"matcher {matcher!r} does not select {tool}"
    for tool in ("Read", "Grep", "Glob"):
        assert not re.fullmatch(matcher, tool), f"matcher {matcher!r} should not select {tool}"


def test_the_hook_timeout_outlasts_its_git_budget() -> None:
    """The hook must decide (refuse) on a slow git before Claude Code stops waiting for it."""
    group = json.loads(HOOKS_JSON.read_text())["hooks"]["PreToolUse"][0]
    timeout = group["hooks"][0].get("timeout")
    assert isinstance(timeout, int) and timeout > 0, f"the PreToolUse hook declares no timeout: {group}"
    source = (ROOT / "hooks" / "pre_tool_use.py").read_text()
    budget = int(re.search(r"^GIT_BUDGET = (\d+)$", source, re.M).group(1))
    per_call = int(re.search(r"^GIT_TIMEOUT = (\d+)$", source, re.M).group(1))
    assert per_call <= budget < timeout, f"git {per_call}s per run, {budget}s in all; hook timeout {timeout}s"


# ---------------------------------------------------------------------------
# Nested agents: push, worktree remove, checkout / switch in the user's checkout

REFUSED_ANYWHERE = [
    "git push",
    "git push origin HEAD",
    "git push --force-with-lease origin story/demo/CP-08",
    "git worktree remove ../CP-08",
    "git worktree remove --force /tmp/some/worktree",
    "git worktree remove -f -f /tmp/some/worktree",
]


def test_refused_commands_are_refused_for_every_plugin_agent_and_allowed_for_the_main_session() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        for cwd in (sb.user, sb.story):
            for command in REFUSED_ANYWHERE:
                for agent in PLUGIN_AGENTS:
                    expect(sb.bash(command, cwd, agent), DENY, f"{agent} `{command}` in {cwd.name}")
                expect(sb.bash(command, cwd), ALLOW, f"main session `{command}` in {cwd.name}")


def test_checkout_and_switch_are_refused_in_the_user_checkout() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        commands = [
            "git checkout main",
            "git checkout -b feature/x",
            "git checkout -- README.md",
            "git switch main",
            "git switch -c feature/x",
            "git switch --detach HEAD",
        ]
        for cwd in (sb.user, sb.user_subdir):
            for command in commands:
                for agent in SAMPLE_AGENTS:
                    expect(sb.bash(command, cwd, agent), DENY, f"{agent} `{command}` in {cwd.relative_to(sb.base)}")
                expect(sb.bash(command, cwd), ALLOW, f"main session `{command}` in {cwd.relative_to(sb.base)}")


def test_checkout_and_switch_are_allowed_in_a_story_or_program_worktree() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        commands = ["git checkout main", "git checkout -b fix/x", "git switch main", "git switch -c fix/y", "git checkout -- README.md"]
        for cwd in (sb.story, sb.story_subdir, sb.program):
            for command in commands:
                for agent in SAMPLE_AGENTS:
                    expect(sb.bash(command, cwd, agent), ALLOW, f"{agent} `{command}` in {cwd.relative_to(sb.base)}")


def test_checkout_follows_where_the_command_acts_not_only_the_cwd() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        agent = "10x:builder"
        user_git_dir = sb.user / ".git"
        # From a worktree, pointed at the user checkout: refused.
        for command in (
            f"git -C {sb.user} checkout main",
            f"git -C {sb.user} switch main",
            f"git -C {sb.user}/src checkout main",
            f"git -C ../../../user-checkout checkout main",
            f"git --git-dir={user_git_dir} --work-tree={sb.user} checkout main",
            f"git --git-dir {user_git_dir} checkout main",
            f"GIT_DIR={user_git_dir} git checkout main",
            f"GIT_WORK_TREE={sb.user} git checkout main",
            f"cd {sb.user} && git checkout main",
            f"cd {sb.user}; git switch main",
            f"git -C {sb.base} -C {sb.user} checkout main",
            f"git -c core.pager=cat -C {sb.user} checkout main",
        ):
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command}` from the story worktree")
            expect(sb.bash(command, sb.story), ALLOW, f"main session `{command}` from the story worktree")
        # From the user checkout, pointed at a worktree: allowed.
        for command in (
            f"git -C {sb.story} checkout main",
            f"git -C {sb.program} switch -c fix/z",
            f"git -C {sb.story}/src checkout main",
            f"cd {sb.story} && git checkout main",
            f"(cd {sb.program} && git checkout main) && git status",
            f"git --git-dir={sb.user}/.git/worktrees/CP-08 --work-tree={sb.story} checkout main",
        ):
            expect(sb.bash(command, sb.user, agent), ALLOW, f"`{command}` from the user checkout")
        # A subshell's cd does not carry past its closing parenthesis.
        expect(sb.bash(f"(cd {sb.story} && git status); git checkout main", sb.user, agent), DENY, "cd scoped to a subshell")
        # A directory the hook cannot read from the command is refused, not guessed.
        for command in ('cd "$WORKTREE" && git checkout main', "git -C $WT checkout main", "cd - && git switch main"):
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command}` (unknown directory)")
        # A directory outside any repo has nothing to protect: git itself fails there.
        expect(sb.bash(f"git -C {sb.base} checkout main", sb.story, agent), ALLOW, "a directory outside any repo")


def test_a_target_that_does_not_exist_is_unknown_not_elsewhere() -> None:
    """A failed `cd` leaves the shell where it was, so a missing target never clears a checkout."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        agent = "10x:builder"
        missing = sb.base / "typo"
        # From the user checkout, bash runs git there after `cd /typo` fails: refused.
        # With `&&` git would not run at all; the rule is the same so the hook never models cd's exit status.
        for command in (
            f"cd {missing}; git checkout x",
            f"cd {missing}\ngit switch x",
            f"cd {missing} && git checkout x",
            "cd typo; git checkout x",
            f"cd {missing}; cd typo2; git checkout x",
            f"git -C {missing} checkout x",
            f"git --work-tree={missing} checkout x",
            f"git -C /nonexistent-dir-for-hook-test checkout main",
        ):
            result = sb.bash(command, sb.user, agent)
            expect(result, DENY, f"`{command!r}` from the user checkout")
            expect(sb.bash(command, sb.user), ALLOW, f"main session `{command!r}`")
        # The same from a story worktree is refused too: the hook cannot tell where git acts.
        expect(sb.bash(f"cd {missing}; git checkout x", sb.story, agent), DENY, "missing cd from the story worktree")
        # A missing directory does not block anything else, and real story worktrees still pass.
        for command in (
            f"cd {missing}; git status",
            f"git -C {sb.story} checkout -b fix/b",
            f"cd {sb.story}; git switch -c fix/c",
        ):
            expect(sb.bash(command, sb.user, agent), ALLOW, f"`{command!r}` from the user checkout")
        expect(sb.bash("git checkout -b fix/d", sb.story, agent), ALLOW, "checkout inside the story worktree")
        result = sb.bash(f"git -C {missing} checkout x", sb.user, agent)
        assert "does not exist" in result["reason"], result


def test_comments_do_not_hide_where_a_checkout_acts() -> None:
    """An apostrophe in a `#` comment is not an open quote, so -C and cd are still read."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        agent = "10x:builder"
        for command in (
            f"# it's the user checkout\ngit -C {sb.user} checkout main",
            f"# make sure it's on main\ncd {sb.user} && git switch main",
            f"git status # it's fine\ngit -C {sb.user} checkout main",
            f"cd {sb.user} # don't worry\ngit checkout main",
        ):
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command!r}` from the story worktree")
        for command in (
            f"# it's the story tree\ngit -C {sb.story} checkout -b n",
            f"cd {sb.story} # it's mine\ngit switch -c fix/q",
            "echo a#b && git status",
        ):
            expect(sb.bash(command, sb.user, agent), ALLOW, f"`{command!r}` from the user checkout")
        # A `#` inside quotes, or inside a word, is not a comment: what follows it still runs.
        for command in ('echo "#" && git push', "echo '#'; git push", "echo a#b; git push"):
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command!r}`")


def test_unreadable_text_runs_a_checkout_only_where_it_plainly_acts() -> None:
    """An unbalanced quote leaves the line to a plain-text reading; that reading refuses what it cannot place."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        agent = "10x:builder"
        for command in (
            f"git -C {sb.user} checkout main; echo \"it's",
            f"cd {sb.user} && git switch main; echo 'unclosed",
            f"GIT_DIR={sb.user}/.git git checkout main; echo 'unclosed",
            f"git --work-tree={sb.user} checkout main; echo 'unclosed",
        ):
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command!r}` from the story worktree")
        expect(sb.bash("git checkout main; echo 'unclosed", sb.user, agent), DENY, "unbalanced, in the user checkout")
        expect(sb.bash("git checkout main; echo 'unclosed", sb.story, agent), ALLOW, "unbalanced, in the story worktree")
        expect(sb.bash("git status; echo 'unclosed", sb.user, agent), ALLOW, "unbalanced, no checkout")


def test_a_git_that_fails_or_hangs_refuses_checkout() -> None:
    """When git cannot say whether a directory is the user's checkout, a checkout there is refused."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        agent = "10x:builder"
        for name, body in {
            "broken": "echo 'fatal: unable to read config' >&2\nexit 128\n",
            "hanging": "exec sleep 60\n",
        }.items():
            bin_dir = sb.base / f"{name}-git"
            bin_dir.mkdir()
            fake = bin_dir / "git"
            fake.write_text("#!/bin/sh\n" + body)
            fake.chmod(0o755)
            for command in ("git checkout main", "git switch -c fix/x"):
                call = {"command": command, "description": "hook test"}
                expect(hook_call("Bash", call, sb.story, agent, bin_dir), DENY, f"{name} git, `{command}` in the story worktree")
                expect(hook_call("Bash", call, sb.story, None, bin_dir), ALLOW, f"{name} git, main session `{command}`")
            expect(hook_call("Bash", {"command": "git status"}, sb.story, agent, bin_dir), ALLOW, f"{name} git, `git status`")


def test_git_status_and_log_are_allowed_for_every_agent() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        commands = [
            "git status",
            "git status --short",
            "git log",
            "git log --oneline -5",
            "git log --grep=push",
            "git log --all --format=%H -- worktree",
            f"git -C {sb.user} status --porcelain",
            f"git -C {sb.user} log -1",
            "git branch --list",
            "git diff main...HEAD",
            "git worktree list",
            "git worktree list --porcelain",
            "git worktree add ../other -b story/other",
            "git fetch origin",
            "git commit -m 'revert git push step'",
            'git commit -m "docs: explain git worktree remove and git checkout"',
            "git rev-parse --show-toplevel",
            "echo git push",
            "grep -rn 'git push' skills",
            'printf "%s\\n" "git checkout main"',
            "ls -la",
        ]
        for cwd in (sb.user, sb.story):
            for command in commands:
                agents = [None, *(PLUGIN_AGENTS if command in ("git status", "git log") else SAMPLE_AGENTS)]
                for agent in agents:
                    expect(sb.bash(command, cwd, agent), ALLOW, f"{agent or 'main session'} `{command}` in {cwd.name}")


def test_refused_commands_are_found_inside_larger_shell_lines() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        agent = "10x:remediator"
        hidden_push = [
            "git status && git push",
            "git status; git push origin HEAD",
            "git status\ngit push",
            "git status # note\ngit push",
            "git log | cat; git push",
            "false || git push",
            "git status & git push",
            "(git push)",
            "echo $(git push)",
            "echo `git push`",
            'echo "$(git push)"',
            "FOO=1 git push",
            "env GIT_TERMINAL_PROMPT=0 git push",
            "env -i git push",
            "command git push",
            "exec git push",
            "time git push",
            "timeout 30 git push",
            "nice -n 5 git push",
            "sudo -u deploy git push",
            "xargs git push",
            "/usr/bin/git push",
            "./git push",
            "git -c color.ui=never push",
            "git --no-pager push",
            "git -c alias.p=push p",
            "git -C /tmp push",
            "if true; then git push; fi",
            "for b in a b; do git push origin $b; done",
            "bash -c 'git push'",
            'sh -c "cd /tmp && git push"',
            "bash -lc 'git status; git push'",
            "zsh -c \"echo ok; git push\"",
            'eval "git push"',
            "eval git push",
            "find . -maxdepth 0 -exec git push \\;",
            "bash <<'EOF'\ngit push\nEOF",
            "sh <<EOF\ngit worktree remove x\nEOF",
            "git status >/dev/null 2>&1 && git push",
            ">/dev/null git push",
            "echo don't stop && git push",
            "git commit -m 'it''s' && git push",
            "git\\\n push",
            "echo `git status` && git push",
            'echo "`git push`"',
            "echo '$(x)' $(git push)",
            "echo 'a' `git push` 'b'",
            "bash -c 'echo $(git push)'",
            "bash -c 'echo `git push`'",
            'bash -c "echo \\`git push\\`"',
            'bash -c "echo \\$(git push)"',
            "eval 'echo $(git push)'",
            "git --exec-path push",
            "git --exec-path=/usr/lib/git-core push",
        ]
        for command in hidden_push:
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command!r}`")
            expect(sb.bash(command, sb.story), ALLOW, f"main session `{command!r}`")
        hidden_remove = [
            "git status && git worktree remove x",
            "git -C /tmp worktree remove x",
            "git worktree --help remove x",
            "bash -c 'git worktree remove --force x'",
        ]
        for command in hidden_remove:
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command!r}`")
        # Text that merely mentions a refused command, or a different git command, is not refused.
        harmless = [
            "cat <<'EOF' > notes.md\nwe never run git push here\nEOF",
            "git commit -F - <<'EOF'\nfix: stop running git push\nEOF",
            'echo "a; git push"',
            "git status && git log -1 && git branch --list",
            "git worktree prune --dry-run",
            "git remote -v",
            "git pushd",
            "gitk push",
            "echo bash -c 'git push' is refused",
            # Backticks and `$(` inside single quotes, or escaped, are text, not command substitution.
            "git commit -m 'refuse `git push` for agents'",
            'git commit -m "docs: \\`git push\\`"',
            "echo '$(git push)'",
            'echo "\\$(git push)"',
            "printf '%s\\n' '`git worktree remove x`'",
        ]
        for command in harmless:
            expect(sb.bash(command, sb.story, agent), ALLOW, f"`{command!r}`")


def test_git_aliases_are_followed() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        for name, value in {
            "p": "push",
            "co": "checkout",
            "sw": "switch --detach",
            "ship": "!git push origin HEAD",
            "wr": "worktree remove",
            "pp": "p",
            "st": "status -sb",
            "lg": "log --oneline",
        }.items():
            git("config", f"alias.{name}", value, cwd=sb.user)
        agent = "10x:builder"
        for command in ("git p", "git p origin HEAD", "git ship", "git pp", "git wr x", "git -c alias.q=push q", "git -c 'alias.q=!git push' q"):
            expect(sb.bash(command, sb.story, agent), DENY, f"`{command}`")
            expect(sb.bash(command, sb.story), ALLOW, f"main session `{command}`")
        for command in ("git co main", "git sw", f"git -C {sb.user} co main"):
            expect(sb.bash(command, sb.user, agent), DENY, f"`{command}` in the user checkout")
        for command in ("git co main", "git sw", f"git -C {sb.story} co main"):
            expect(sb.bash(command, sb.user if "-C" in command else sb.story, agent), ALLOW, f"`{command}` in a worktree")
        for command in ("git st", "git lg", "git -c alias.q=status q", "git nonesuch"):
            expect(sb.bash(command, sb.user, agent), ALLOW, f"`{command}`")
        # git never lets an alias shadow one of its own commands, so these run the command, not the alias.
        flush()
        for name in ("cherry", "ls-remote", "sparse-checkout", "range-diff"):
            git("config", f"alias.{name}", "push", cwd=sb.user)
        for command in ("git cherry", "git ls-remote origin", "git sparse-checkout list", "git range-diff a...b"):
            expect(sb.bash(command, sb.story, agent), ALLOW, f"`{command}` (a git command, not an alias)")


def test_a_deny_is_the_pre_tool_use_json_claude_code_reads() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        denied = sb.bash("git push", sb.story, "10x:builder")
        assert denied["code"] == 0 and denied["stderr"] == "", denied
        payload = json.loads(denied["stdout"])
        assert list(payload) == ["hookSpecificOutput"], payload
        specific = payload["hookSpecificOutput"]
        assert specific["hookEventName"] == "PreToolUse"
        assert specific["permissionDecision"] == "deny"
        assert "git push" in specific["permissionDecisionReason"]
        # Allowing is silence: the hook must not auto-approve a call and skip the user's permission rules.
        allowed = sb.bash("git status", sb.story, "10x:builder")
        assert allowed["code"] == 0 and allowed["stdout"] == "" and allowed["stderr"] == "", allowed


def test_only_plugin_agents_are_policed() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        for agent in ("general-purpose", "Explore", "reviewer", "other-plugin:builder", "x10:builder", "10x", "10xbuilder", ""):
            expect(sb.bash("git push", sb.story, agent), ALLOW, f"agent_type {agent!r}")
            expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user, agent), ALLOW, f"agent_type {agent!r} Write")
        # agent_type null, as JSON, is the main session.
        _, command = declared_pre_tool_use()
        stdin = json.dumps({"session_id": SESSION, "cwd": str(sb.story), "tool_name": "Bash", "tool_input": {"command": "git push"}, "agent_type": None})
        expect(run_declared(command, stdin, sb.story), ALLOW, "agent_type null")


# ---------------------------------------------------------------------------
# The story-lead subagent: edits only under .runs/ and the context root

EDIT_SHAPES = {
    "Write": lambda path: {"file_path": path, "content": "x\n"},
    "Edit": lambda path: {"file_path": path, "old_string": "a", "new_string": "b"},
    "MultiEdit": lambda path: {"file_path": path, "edits": [{"old_string": "a", "new_string": "b"}]},
    "NotebookEdit": lambda path: {"notebook_path": path, "new_source": "print(1)", "cell_id": "c1"},
}


def edit_cases(sb: Sandbox) -> tuple[list[pathlib.Path], list[pathlib.Path]]:
    """Paths a lead may and may not edit: under `.runs/` and the context root of any worktree, and nowhere else."""
    (sb.user / ".runs" / "2026-12-14-demo").mkdir()
    (sb.user / ".runs" / "escape").symlink_to(sb.user / "src")
    allowed = [
        sb.user / ".runs" / "2026-12-14-demo" / "stories" / "CP-08.log",
        sb.user / ".runs" / "new-run" / "summary.txt",
        sb.user / ".runs" / ".markers" / f"{SESSION}.lead",
        sb.user / "context" / "features" / "demo" / "tickets" / "CP-08" / "INDEX.md",
        sb.user / "context" / "features" / "demo" / "progress.md",
        sb.story / "context" / "features" / "demo" / "progress.md",
        sb.story / ".runs" / "x.log",
        sb.program / "context" / "INDEX.md",
    ]
    refused = [
        sb.user / "src" / "app.py",
        sb.story / "src" / "app.py",
        sb.user / "README.md",
        sb.user / ".runsX" / "x",
        sb.user / ".runs-old" / "x",
        sb.user / "contextual" / "x.md",
        sb.user / "docs" / "x.md",
        sb.user / ".runs" / ".." / "src" / "app.py",
        sb.user / "context" / ".." / "README.md",
        sb.user / ".runs" / "escape" / "app.py",
        sb.user / ".git" / "hooks" / "pre-commit",
        sb.user / ".git" / "info" / "exclude",
        sb.base / "outside.txt",
        pathlib.Path("/etc/hosts"),
    ]
    return allowed, refused


def check_lead_edits(sb: Sandbox, who: str, **call) -> None:
    """Every edit tool, from three working directories, against edit_cases(); `call` says who makes the call."""
    allowed, refused = edit_cases(sb)
    for tool, shape in EDIT_SHAPES.items():
        for cwd in (sb.user, sb.story, sb.user_subdir):
            for path in allowed:
                expect(sb.call(tool, shape(str(path)), cwd, **call), ALLOW, f"{who} {tool} {path.relative_to(sb.base)} (cwd {cwd.name})")
            for path in refused:
                expect(sb.call(tool, shape(str(path)), cwd, **call), DENY, f"{who} {tool} {path} (cwd {cwd.name})")
        expect(sb.call(tool, shape("src/app.py"), sb.user, **call), DENY, f"{who} {tool} relative src/app.py")
        expect(sb.call(tool, shape(".runs/x.log"), sb.user, **call), ALLOW, f"{who} {tool} relative .runs/x.log")
        expect(sb.call(tool, shape("../.runs/x.log"), sb.user_subdir, **call), DENY, f"{who} {tool} ../.runs from src/sub")
        expect(sb.call(tool, shape("../../.runs/x.log"), sb.user_subdir, **call), ALLOW, f"{who} {tool} ../../.runs from src/sub")
    # A symlinked .runs/ (kept outside the checkout) is still .runs/.
    elsewhere = sb.base / "run-logs"
    elsewhere.mkdir()
    flush()
    (sb.story / ".runs").symlink_to(elsewhere)
    expect(sb.call("Write", {"file_path": str(sb.story / ".runs" / "a.log"), "content": "x"}, sb.story, **call), ALLOW, f"{who} symlinked .runs")
    # A call that names no file cannot be shown to be inside the allowed folders.
    for tool_input in ({}, {"content": "x"}, {"file_path": ""}, {"file_path": 7}, {"file_path": None}, {"file_path": "a\x00b"}):
        expect(sb.call("Write", tool_input, sb.user, **call), DENY, f"{who} Write with {tool_input!r}")


def test_story_lead_may_edit_only_under_runs_and_the_context_root() -> None:
    with scratch() as tmp:
        check_lead_edits(Sandbox(tmp), "story-lead", agent="10x:story-lead")


def test_story_lead_context_root_follows_the_configured_root() -> None:
    with scratch() as tmp:
        base = pathlib.Path(tmp).resolve()
        repo = base / "docs-repo"
        repo.mkdir()
        git("init", "-q", "-b", "main", cwd=repo)
        (repo / "docs").mkdir()
        (repo / "docs" / ".ai-native.yml").write_text(json.dumps({"root": "docs"}) + "\n")
        (repo / "docs" / "INDEX.md").write_text("# index\n")
        (repo / "lib").mkdir()
        lead = "10x:story-lead"
        expect(hook_call("Write", {"file_path": str(repo / "docs" / "planning" / "x.md"), "content": "x"}, repo, lead), ALLOW, "docs root: docs/")
        expect(hook_call("Write", {"file_path": str(repo / "context" / "x.md"), "content": "x"}, repo, lead), DENY, "docs root: context/ is not the root")
        expect(hook_call("Write", {"file_path": str(repo / "lib" / "x.py"), "content": "x"}, repo, lead), DENY, "docs root: lib/")
        # No marker file anywhere: the default root, context/, applies.
        bare = base / "no-config"
        bare.mkdir()
        git("init", "-q", "-b", "main", cwd=bare)
        expect(hook_call("Write", {"file_path": str(bare / "context" / "x.md"), "content": "x"}, bare, lead), ALLOW, "no config: context/")
        expect(hook_call("Write", {"file_path": str(bare / "docs" / "x.md"), "content": "x"}, bare, lead), DENY, "no config: docs/")
        # Not a repo at all: the session's own .runs/ and context/ only.
        plain = base / "plain"
        plain.mkdir()
        expect(hook_call("Write", {"file_path": str(plain / ".runs" / "x"), "content": "x"}, plain, lead), ALLOW, "plain dir: .runs/")
        expect(hook_call("Write", {"file_path": str(plain / "x.py"), "content": "x"}, plain, lead), DENY, "plain dir: x.py")


def test_other_agents_and_the_main_session_may_edit_anywhere() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        others = [a for a in PLUGIN_AGENTS if a != "10x:story-lead"]
        assert "10x:builder" in others and "10x:remediator" in others, others
        paths = [sb.story / "src" / "app.py", sb.user / "README.md", sb.base / "outside.txt", sb.user / ".runs" / "x.log"]
        for tool, shape in EDIT_SHAPES.items():
            for path in paths:
                for agent in [None, *others]:
                    expect(sb.call(tool, shape(str(path)), sb.story, agent), ALLOW, f"{agent or 'main session'} {tool} {path.name}")


def test_story_lead_is_still_held_to_the_git_rules() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        lead = "10x:story-lead"
        expect(sb.bash("git push", sb.user, lead), DENY, "story-lead git push")
        expect(sb.bash("git checkout main", sb.user, lead), DENY, "story-lead git checkout in the user checkout")
        expect(sb.bash("git status", sb.user, lead), ALLOW, "story-lead git status")
        expect(sb.bash(f"git -C {sb.story} log -1", sb.user, lead), ALLOW, "story-lead git log")
        expect(sb.bash("echo line >> .runs/x.log", sb.user, lead), ALLOW, "story-lead Bash append")
        # A redirect or tee to a product file is the write rule's (test_story_lead_writes_through_bash_...); other
        # writers are a stated limit, so they pass.
        expect(sb.bash("sed -i '' s/a/b/ src/app.py", sb.user, lead), ALLOW, "story-lead sed -i (stated limit)")
        expect(sb.bash("cp README.md src/app.py", sb.user, lead), ALLOW, "story-lead cp (stated limit)")


# ---------------------------------------------------------------------------
# Plugin agents: the stash, forced branch changes, and discarding changes in the user's checkout


def test_stash_is_refused_anywhere_except_list_and_show() -> None:
    """The stash is shared by every worktree, so only reading it passes."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        refused = [
            "git stash",
            "git stash push -m wip",
            "git stash -u",
            "git stash pop",
            "git stash apply stash@{0}",
            "git stash drop",
            "git stash clear",
            "git stash save wip",
            "git -c alias.s=stash s",
            "bash -c 'git stash pop'",
            "git status && git stash",
            f"git -C {sb.story} stash",
            "git stash 'unbalanced",
        ]
        allowed = ["git stash list", "git stash show -p stash@{0}", "git stash list 2>/dev/null", "git log --grep=stash"]
        for cwd in (sb.user, sb.story):
            for command in refused:
                for agent in SAMPLE_AGENTS:
                    expect(sb.bash(command, cwd, agent), DENY, f"{agent} `{command}` in {cwd.name}")
                expect(sb.bash(command, cwd), ALLOW, f"main session `{command}` in {cwd.name}")
            for command in allowed:
                for agent in SAMPLE_AGENTS:
                    expect(sb.bash(command, cwd, agent), ALLOW, f"{agent} `{command}` in {cwd.name}")
        denied = sb.bash("git stash", sb.story, "10x:builder")
        assert "stash" in denied["reason"] and "Commit" in denied["reason"], denied


def test_forced_branch_changes_are_refused_anywhere() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        refused = [
            "git branch -f feat/x HEAD",
            "git branch --force feat/x HEAD",
            "git branch --forc feat/x HEAD",
            "git branch -D feat/x",
            "git branch -M old new",
            "git branch -C old new",
            "git branch --delete --force feat/x",
            "git branch -d -f feat/x",
            "git branch -df feat/x",
            "git branch -rD origin/feat/x",
            "git -c alias.nuke='branch -D' nuke feat/x",
        ]
        allowed = [
            "git branch -d feat/x",
            "git branch --delete feat/x",
            "git branch -m old new",
            "git branch -c old new",
            "git branch feat/new",
            "git branch --list",
            "git branch -uorigin/feat",
            "git branch --format='%(refname:short)'",
        ]
        for cwd in (sb.user, sb.story):
            for command in refused:
                for agent in SAMPLE_AGENTS:
                    expect(sb.bash(command, cwd, agent), DENY, f"{agent} `{command}` in {cwd.name}")
                expect(sb.bash(command, cwd), ALLOW, f"main session `{command}` in {cwd.name}")
            for command in allowed:
                expect(sb.bash(command, cwd, "10x:builder"), ALLOW, f"builder `{command}` in {cwd.name}")
        denied = sb.bash("git branch -D feat/x", sb.story, "10x:integrator")
        assert "-d" in denied["reason"], denied


DISCARDS = [
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git reset --har HEAD",
    "git restore README.md",
    "git restore --worktree README.md",
    "git restore -SW README.md",
    "git restore --source=HEAD --staged --worktree .",
    "git clean -f",
    "git clean -fd",
    "git clean -xdf",
    "git clean --force -d",
]


def test_discarding_changes_is_refused_in_the_user_checkout() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        for cwd in (sb.user, sb.user_subdir):
            for command in DISCARDS:
                for agent in SAMPLE_AGENTS:
                    expect(sb.bash(command, cwd, agent), DENY, f"{agent} `{command}` in {cwd.relative_to(sb.base)}")
                expect(sb.bash(command, cwd), ALLOW, f"main session `{command}` in {cwd.relative_to(sb.base)}")
        agent = "10x:remediator"
        # From a worktree, pointed at the user checkout, or at a directory the hook cannot read: refused.
        for command in (
            f"git -C {sb.user} reset --hard",
            f"cd {sb.user} && git clean -fd",
            f"GIT_WORK_TREE={sb.user} git restore README.md",
            "git -C $WT reset --hard",
            "cd /no/such/dir; git clean -f",
            "git reset --hard 'unbalanced",
        ):
            expect(sb.bash(command, sb.story if "unbalanced" not in command else sb.user, agent), DENY, f"`{command}`")
        # What keeps the tree's changes passes in the user checkout.
        for command in (
            "git reset --soft HEAD~1",
            "git reset HEAD README.md",
            "git reset -- README.md",
            "git restore --staged README.md",
            "git restore -S README.md",
            "git clean -n",
            "git clean -nd",
            "git clean -n -efile",
        ):
            expect(sb.bash(command, sb.user, agent), ALLOW, f"`{command}` in the user checkout")
        denied = sb.bash("git reset --hard", sb.user, agent)
        assert "git reset --hard" in denied["reason"] and "linked worktree" in denied["reason"], denied


def test_discarding_changes_is_allowed_in_a_story_or_program_worktree() -> None:
    """agents/integrator.md resets the program worktree when a merge cannot be reconciled."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        for cwd in (sb.story, sb.story_subdir, sb.program):
            for command in DISCARDS:
                for agent in ("10x:integrator", *SAMPLE_AGENTS):
                    expect(sb.bash(command, cwd, agent), ALLOW, f"{agent} `{command}` in {cwd.relative_to(sb.base)}")
        for command in (f"git -C {sb.program} reset --hard HEAD", f"cd {sb.story} && git clean -fd"):
            expect(sb.bash(command, sb.user, "10x:integrator"), ALLOW, f"`{command}` from the user checkout")


# ---------------------------------------------------------------------------
# The story-lead's writes through Bash: redirects and tee


def test_story_lead_writes_through_bash_only_under_runs_and_the_context_root() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        (sb.story / ".runs").mkdir()  # `cd .runs` must succeed in both checkouts: a failed cd is an unknown directory
        lead = "10x:story-lead"
        refused = [
            "echo x > src/app.py",
            "echo x >> src/app.py",
            "echo x >| src/app.py",
            "make &> build.log",
            "make &>> build.log",
            "make 2> err.txt",
            "make 2>err.txt",
            "echo x >&build.log",
            "echo x | tee src/app.py",
            "echo x | tee -a src/app.py",
            "echo x | tee .runs/x.log src/app.py",
            f"echo x > {sb.user}/README.md",
            "echo x > .runs/../src/app.py",
            "echo x > $OUT",
            "cd .runs && echo x > ../src/app.py",
            "cd \"$D\" && echo x > notes.md",
            "bash -c 'echo x > src/app.py'",
            "echo $(echo x > src/app.py)",
            "sudo tee src/app.py",
            "echo 'unbalanced > src/app.py",
        ]
        allowed = [
            f'echo "2026-12-15T00:00:00Z checks green" >> {sb.user}/.runs/run-1/events.log',
            "echo x > ../../outside.txt",  # outside every worktree: not product code
            "echo x >> .runs/run-1/events.log",
            "echo x > context/notes.md",
            "make > /dev/null",
            "make >/dev/null 2>&1",
            "make 2>&1 | cat",
            "make 2>/dev/stderr",
            "echo x >&2",
            "echo x > /dev/stdout",
            "echo x | tee -a .runs/x.log",
            "echo x | tee",
            "cat <<'EOF' > .runs/notes.md\nbody > src/app.py\nEOF",
            "cd .runs && echo x > x.log",
            f"echo x >> {sb.story}/context/progress.md",
            "git status 2>&1 | cat",
            "sed -i '' s/a/b/ src/app.py",
        ]
        for cwd in (sb.story, sb.user):
            for command in refused:
                expect(sb.bash(command, cwd, lead), DENY, f"story-lead `{command!r}` in {cwd.name}")
                expect(sb.bash(command, cwd, "10x:builder"), ALLOW, f"builder `{command!r}` in {cwd.name}")
                expect(sb.bash(command, cwd), ALLOW, f"main session `{command!r}` in {cwd.name}")
            for command in allowed:
                expect(sb.bash(command, cwd, lead), ALLOW, f"story-lead `{command!r}` in {cwd.name}")
        denied = sb.bash("echo x >> src/app.py", sb.story, lead)
        assert "redirect" in denied["reason"] and "builder" in denied["reason"], denied


# ---------------------------------------------------------------------------
# The main session under a marker: the plan gate (`/10x:program plan`) and the lead gate
# (`/10x:program run`, or `/10x:implement` as story-lead). The skills write the marker on entry and clear it on exit.

PLAN_REFUSED = [
    # branch-creating `git branch`
    "git branch feat/x",
    "git branch feat/x main",
    "git branch -c old new",
    "git branch --copy old new",
    "git branch -m old new",
    "git branch -M old new",
    "git branch --move old new",
    "git branch -d feat/x",
    "git branch -D feat/x",
    "git branch --delete feat/x",
    "git branch -f feat/x HEAD",
    "git branch --force feat/x HEAD",
    "git branch -u origin/main",
    "git branch --set-upstream-to=origin/main",
    "git branch --track feat/x origin/main",
    "git branch -vf feat/x",
    "git branch -a feat/x",
    "git branch --sort=-committerdate feat/x",
    "git branch --sort committerdate feat/x",
    "git branch --delet feat/x",
    "git branch -- feat/x",
    # git checkout -b and its kin
    "git checkout -b feat/x",
    "git checkout -b feat/x main",
    "git checkout -B feat/x",
    "git checkout -bfeat/x",
    "git checkout -fb feat/x",
    "git checkout --orphan feat/x",
    "git checkout --track origin/feat/x",
    "git checkout -t origin/feat/x",
    "git checkout --orp feat/x",
    # git switch -c and its kin
    "git switch -c feat/x",
    "git switch -c feat/x main",
    "git switch -C feat/x",
    "git switch -cfeat/x",
    "git switch --create feat/x",
    "git switch --create=feat/x",
    "git switch --force-create feat/x",
    "git switch --orphan feat/x",
    "git switch --track origin/feat/x",
    # git worktree add
    "git worktree add ../x",
    "git worktree add ../x main",
    "git worktree add -b feat/x ../x main",
    "git worktree add --detach ../x",
    "git worktree --help add ../x",
    "git worktree -h add ../x",
    # the same, wherever git is run from or inside a larger line
    "git -C /tmp branch feat/x",
    "git -c core.pager=cat checkout -b feat/x",
    "git --no-pager worktree add ../x",
    "cd /tmp && git switch -c feat/x",
    "git status && git checkout -b feat/x",
    "git status; git branch feat/x",
    "git status\ngit worktree add ../x",
    "git log | cat; git worktree add ../x",
    "(git branch feat/x)",
    "echo $(git branch feat/x)",
    "echo `git checkout -b feat/x`",
    "FOO=1 git switch -c feat/x",
    "env GIT_TERMINAL_PROMPT=0 git branch feat/x",
    "command git worktree add ../x",
    "/usr/bin/git branch feat/x",
    "if true; then git branch feat/x; fi",
    "bash -c 'git worktree add ../x'",
    'sh -c "git status && git checkout -b feat/x"',
    "eval 'git switch -c feat/x'",
    "bash <<'EOF'\ngit branch feat/x\nEOF",
    "find . -maxdepth 0 -exec git branch feat/x \\;",
    # a line the tokenizer cannot read is judged as plain text
    "git status; git branch feat/x; echo 'unclosed",
    "git checkout -b feat/x; echo 'unclosed",
    "git worktree add ../x; echo \"unclosed",
]

PLAN_ALLOWED = [
    "git status",
    "git status --short",
    "git log",
    "git log --oneline -5",
    "git log --grep='git branch'",
    "git branch",
    "git branch --list",
    "git branch -l",
    "git branch --list 'feat/*'",
    "git branch -a",
    "git branch -r",
    "git branch -vv",
    "git branch --show-current",
    "git branch --contains HEAD",
    "git branch --merged main",
    "git branch --no-merged main",
    "git branch --points-at HEAD",
    "git branch --sort=-committerdate",
    "git branch --sort committerdate",
    "git branch --format='%(refname:short)'",
    "git branch -a --list 'origin/*'",
    "git -C /tmp branch --list",
    "git status && git branch --list && git log -1",
    "git rev-parse --show-toplevel",
    "git rev-parse HEAD",
    "git diff main...HEAD",
    "git worktree list",
    "git worktree list --porcelain",
    "git checkout main",
    "git checkout -- README.md",
    "git switch main",
    "git switch --detach HEAD",
    "git commit -m 'docs: explain git checkout -b and git worktree add'",
    "echo git branch feat/x",
    "grep -rn 'git switch -c' skills",
    "cat <<'EOF' > notes.md\nnever run git worktree add here\nEOF",
    "mkdir -p .runs/2026-12-14-demo",
    "ls -la",
    "git status; echo 'unclosed",
]


def test_plan_marker_refuses_the_agent_tool_and_branch_or_worktree_creation() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN)
        for subagent in ("10x:builder", "10x:story-lead", "general-purpose", "Explore"):
            expect(sb.call("Agent", {"subagent_type": subagent, "prompt": "go"}, sb.user), DENY, f"plan marker, Agent {subagent}")
        expect(sb.call("Agent", {}, sb.user), DENY, "plan marker, Agent with no input")
        for cwd in (sb.user, sb.user_subdir, sb.story):
            for command in PLAN_REFUSED:
                expect(sb.bash(command, cwd), DENY, f"plan marker `{command}` in {cwd.name}")
            for command in PLAN_ALLOWED:
                expect(sb.bash(command, cwd), ALLOW, f"plan marker `{command}` in {cwd.name}")
        denied = sb.bash("git branch feat/x", sb.user)
        assert "plan" in denied["reason"].lower(), denied
        denied = sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user)
        assert "agent" in denied["reason"].lower() and "plan" in denied["reason"].lower(), denied


def test_plan_marker_follows_git_aliases() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        for name, value in {"mk": "branch", "nb": "checkout -b", "sc": "switch -c", "wa": "worktree add", "go": "!git branch", "st": "status -sb"}.items():
            git("config", f"alias.{name}", value, cwd=sb.user)
        sb.mark(PLAN)
        for command in ("git mk feat/x", "git nb feat/x", "git sc feat/x", "git wa ../x", "git go feat/x", "git -c alias.q=branch q feat/x"):
            expect(sb.bash(command, sb.user), DENY, f"plan marker `{command}`")
        for command in ("git mk", "git mk --list", "git st", "git go --list", "git -c alias.q=status q"):
            expect(sb.bash(command, sb.user), ALLOW, f"plan marker `{command}`")


def test_plan_marker_polices_neither_edits_nor_other_tools() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN)
        manifest = sb.user / ".runs" / "2026-12-14-demo" / "manifest.md"
        for tool, shape in EDIT_SHAPES.items():
            for path in (manifest, sb.user / "src" / "app.py", sb.base / "outside.txt"):
                expect(sb.call(tool, shape(str(path)), sb.user), ALLOW, f"plan marker {tool} {path.name}")
        expect(sb.call("Read", {"file_path": str(sb.user / "README.md")}, sb.user), ALLOW, "plan marker Read")
        expect(sb.bash("mkdir -p .runs/2026-12-14-demo && ls", sb.user), ALLOW, "plan marker mkdir")


def test_lead_marker_refuses_edits_outside_runs_and_the_context_root() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(LEAD)
        check_lead_edits(sb, "lead marker")
        # The standalone /10x:implement story-lead edits the ticket and progress.md in the story worktree.
        denied = sb.call("Write", {"file_path": str(sb.story / "src" / "app.py"), "content": "x"}, sb.user)
        assert "lead" in denied["reason"].lower() and "builder" in denied["reason"].lower(), denied


def test_lead_marker_polices_neither_agents_nor_git() -> None:
    """The program-lead launches agents and creates worktrees; the lead gate is only about its own edits."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(LEAD)
        for subagent in ("10x:story-lead", "10x:integrator", "10x:builder"):
            expect(sb.call("Agent", {"subagent_type": subagent, "prompt": "go"}, sb.user), ALLOW, f"lead marker, Agent {subagent}")
        for command in (*PLAN_REFUSED, "git status", "git stash", "git reset --hard HEAD", "echo 'x' >> .runs/x.log"):
            expect(sb.bash(command, sb.user), ALLOW, f"lead marker `{command}`")
        expect(sb.call("Read", {"file_path": str(sb.user / "README.md")}, sb.user), ALLOW, "lead marker Read")


def test_lead_marker_refuses_bash_writes_outside_runs_and_the_context_root() -> None:
    """The lead marker holds the session's redirects and tee to the paths it holds its Edit and Write to."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        refused = ["echo x >> src/app.py", "echo x | tee src/app.py", f"echo x > {sb.story}/src/app.py", "echo x > $LOG"]
        allowed = [
            f'echo "2026-12-15T00:00:00Z run start" >> {sb.user}/.runs/run-1/events.log',
            "make > /dev/null 2>&1",
            "echo x | tee -a context/notes.md",
            f"echo .runs/ >> {sb.user}/.git/info/exclude",
            f"echo fixture > {tmp}/smoke/fixture.txt",
            "ls",
        ]
        for command in refused:
            expect(sb.bash(command, sb.user), ALLOW, f"no marker `{command}`")
        flush()
        sb.mark(PLAN)
        for command in refused:
            expect(sb.bash(command, sb.user), ALLOW, f"plan marker only `{command}`")
        flush()
        marker = sb.mark(LEAD)
        for command in refused:
            expect(sb.bash(command, sb.user), DENY, f"lead marker `{command}`")
            expect(sb.bash(command, sb.user, "10x:builder"), ALLOW, f"lead marker, builder `{command}`")
        for command in allowed:
            expect(sb.bash(command, sb.user), ALLOW, f"lead marker `{command}`")
        denied = sb.bash("echo x >> src/app.py", sb.user)
        assert str(marker) in denied["reason"] and "rm -f" in denied["reason"], denied
        expect(sb.bash("echo x >> src/app.py", sb.user, session=OTHER_SESSION), ALLOW, "another session's lead marker")


def test_both_markers_of_one_session_apply_together() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN)
        sb.mark(LEAD)
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), DENY, "both markers: Agent")
        expect(sb.bash("git worktree add ../x", sb.user), DENY, "both markers: worktree add")
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user), DENY, "both markers: Write src")
        expect(sb.call("Write", {"file_path": str(sb.user / ".runs" / "x"), "content": "x"}, sb.user), ALLOW, "both markers: Write .runs")


def test_a_marker_of_another_session_has_no_effect() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN, OTHER_SESSION)
        sb.mark(LEAD, OTHER_SESSION)
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), ALLOW, "other session's markers: Agent")
        for command in PLAN_REFUSED:
            expect(sb.bash(command, sb.user), ALLOW, f"other session's markers `{command}`")
        for tool, shape in EDIT_SHAPES.items():
            for path in (sb.user / "src" / "app.py", sb.story / "src" / "app.py", sb.base / "outside.txt"):
                expect(sb.call(tool, shape(str(path)), sb.user), ALLOW, f"other session's markers {tool} {path.name}")
        # The same calls from the session that owns the markers are refused.
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user, session=OTHER_SESSION), DENY, "owner: Agent")
        expect(sb.bash("git branch feat/x", sb.user, session=OTHER_SESSION), DENY, "owner: git branch")
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user, session=OTHER_SESSION), DENY, "owner: Write")


def test_with_no_marker_everything_is_allowed() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        (sb.user / ".runs" / ".markers").mkdir()
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), ALLOW, "no marker: Agent")
        for command in PLAN_REFUSED:
            expect(sb.bash(command, sb.user), ALLOW, f"no marker `{command}`")
        for tool, shape in EDIT_SHAPES.items():
            expect(sb.call(tool, shape(str(sb.user / "src" / "app.py")), sb.user), ALLOW, f"no marker {tool}")


def test_a_marker_name_must_be_the_sessions_whole_id_and_a_known_kind() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        folder = sb.user / ".runs" / ".markers"
        folder.mkdir(parents=True)
        for name in (f"{SESSION}", f"{SESSION}.planx", f"x{SESSION}.plan", f"{SESSION}.plan.bak", f"{SESSION}.lead.old", f"{SESSION[:-1]}.plan", ".plan", "plan"):
            (folder / name).write_text("x\n")
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), ALLOW, "near-miss marker names: Agent")
        expect(sb.bash("git branch feat/x", sb.user), ALLOW, "near-miss marker names: git branch")
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user), ALLOW, "near-miss marker names: Write")
        # A session id that is not a plain id never names a marker, and never reaches outside `.runs/.markers/`.
        (sb.user / ".runs" / "evil.plan").write_text("x\n")
        for session in ("../evil", "a/b", "", ".", "..", None, "x" * 300, "has space"):
            expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user, session=session), ALLOW, f"session_id {session!r}")
        no_session = {"cwd": str(sb.user), "tool_name": "Agent", "tool_input": {"subagent_type": "10x:builder"}}
        _, command = declared_pre_tool_use()
        expect(run_declared(command, json.dumps(no_session), sb.user), ALLOW, "no session_id")
        expect(run_declared(command, json.dumps({**no_session, "session_id": 7}), sb.user), ALLOW, "numeric session_id")


def test_a_marker_in_any_worktree_of_the_repo_or_the_project_dir_applies() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        # A session started in a linked worktree keeps its marker there.
        sb.mark(PLAN, tree=sb.story)
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), DENY, "marker in the story worktree, call from the user checkout")
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.story), DENY, "marker in the story worktree, call from there")
        flush()
        # A session whose shell moved out of the repo is still the project's session.
        sb.mark(LEAD, OTHER_SESSION)
        outside = sb.base / "elsewhere"
        outside.mkdir()
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, outside, session=OTHER_SESSION, project_dir=sb.user), DENY, "cwd outside the repo, project dir in it")
        expect(sb.call("Write", {"file_path": str(sb.user / ".runs" / "x.log"), "content": "x"}, outside, session=OTHER_SESSION, project_dir=sb.user), ALLOW, "cwd outside the repo, .runs of the project")
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, outside, session=OTHER_SESSION), ALLOW, "cwd outside the repo, no project dir: no marker found")
        # A session started in a subfolder of the repo wrote its marker there.
        sb.mark(LEAD, "22222222-2222-4222-8222-222222222222", tree=sb.user_subdir)
        for cwd in (sb.user, sb.user_subdir, outside):
            expect(sb.call("Write", {"file_path": str(sb.user / "README.md"), "content": "x"}, cwd, session="22222222-2222-4222-8222-222222222222", project_dir=sb.user_subdir), DENY, f"subfolder project dir, cwd {cwd.name}")
        expect(sb.call("Write", {"file_path": str(sb.user_subdir / ".runs" / "x.log"), "content": "x"}, sb.user, session="22222222-2222-4222-8222-222222222222", project_dir=sb.user_subdir), ALLOW, "subfolder project dir: its .runs")
        # A plain directory that is no repo: its own .runs/.markers/.
        plain = sb.base / "plain"
        (plain / ".runs" / ".markers").mkdir(parents=True)
        (plain / ".runs" / ".markers" / f"{SESSION}.lead").write_text("x\n")
        expect(sb.call("Write", {"file_path": str(plain / "x.py"), "content": "x"}, plain), DENY, "plain dir marker: x.py")
        expect(sb.call("Write", {"file_path": str(plain / ".runs" / "x.log"), "content": "x"}, plain), ALLOW, "plain dir marker: .runs")


def test_subagent_calls_are_not_gated_by_a_sessions_markers() -> None:
    """A subagent's call carries the parent's session_id, so a marker never applies to a call with an agent_type."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN)
        sb.mark(LEAD)
        src = str(sb.story / "src" / "app.py")
        for agent in ("10x:builder", "10x:remediator", "10x:integrator", "10x:correctness-reviewer", "general-purpose", "Explore", "other-plugin:agent", "x"):
            for tool, shape in EDIT_SHAPES.items():
                expect(sb.call(tool, shape(src), sb.story, agent), ALLOW, f"{agent} {tool} under both markers")
            expect(sb.call("Agent", {"subagent_type": "10x:builder", "prompt": "go"}, sb.story, agent), ALLOW, f"{agent} Agent under both markers")
            for command in ("git worktree add ../x", "git branch feat/x", "git checkout -b feat/x", "git switch -c feat/x"):
                expect(sb.bash(command, sb.story, agent), ALLOW, f"{agent} `{command}` under both markers")
        # The story-lead is judged by its own rule (CP-08), not by the marker: .runs and context pass, code does not.
        lead = "10x:story-lead"
        expect(sb.call("Agent", {"subagent_type": "10x:builder", "prompt": "go"}, sb.story, lead), ALLOW, "story-lead Agent under both markers")
        expect(sb.call("Write", {"file_path": str(sb.story / ".runs" / "x.log"), "content": "x"}, sb.story, lead), ALLOW, "story-lead Write .runs")
        expect(sb.call("Write", {"file_path": src, "content": "x"}, sb.story, lead), DENY, "story-lead Write code")
        expect(sb.bash("git worktree add ../x", sb.story, lead), ALLOW, "story-lead git worktree add")
        # A call that has an agent_id but no agent_type is still a subagent's.
        _, command = declared_pre_tool_use()
        payload = {"session_id": SESSION, "cwd": str(sb.story), "agent_id": "a0123456789abcdef", "tool_name": "Write", "tool_input": {"file_path": src, "content": "x"}}
        expect(run_declared(command, json.dumps(payload), sb.story), ALLOW, "agent_id without agent_type")
        flush()
        # The main session, same session_id, same call: gated.
        expect(sb.call("Write", {"file_path": src, "content": "x"}, sb.story), DENY, "main session, same session_id")


def test_a_resumed_session_is_gated_while_its_marker_is_present_and_free_once_it_is_cleared() -> None:
    """`--resume` keeps the session_id (checked against Claude Code 2.1.346), and each hook call is a fresh process."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        plan, lead = sb.mark(PLAN), sb.mark(LEAD)
        for _ in range(2):  # the original process, then the resumed one: the same session_id, the same marker
            expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), DENY, "resumed: Agent")
            expect(sb.bash("git switch -c feat/x", sb.user), DENY, "resumed: git switch -c")
            expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user), DENY, "resumed: Write")
        flush()
        plan.unlink()
        expect(sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user), ALLOW, "plan marker cleared: Agent")
        expect(sb.bash("git switch -c feat/x", sb.user), ALLOW, "plan marker cleared: git switch -c")
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user), DENY, "plan cleared, lead still present")
        flush()
        lead.unlink()
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user), ALLOW, "lead marker cleared: Write")


def test_a_gated_call_is_a_pre_tool_use_deny_and_an_allowed_one_is_silence() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN)
        sb.mark(LEAD)
        for denied in (
            sb.call("Agent", {"subagent_type": "10x:builder"}, sb.user),
            sb.bash("git checkout -b feat/x", sb.user),
            sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user),
        ):
            assert denied["code"] == 0 and denied["stderr"] == "", denied
            specific = json.loads(denied["stdout"])["hookSpecificOutput"]
            assert specific["hookEventName"] == "PreToolUse" and specific["permissionDecision"] == "deny", specific
            assert specific["permissionDecisionReason"].startswith("10x guardrail:"), specific
        allowed = sb.bash("git status", sb.user)
        assert allowed["code"] == 0 and allowed["stdout"] == "" and allowed["stderr"] == "", allowed


def test_a_marker_refusal_names_the_marker_and_how_to_clear_it() -> None:
    """A leftover marker must not strand a session: every refusal it causes names the file and the `rm -f` that clears it."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        plan = sb.mark(PLAN, tree=sb.story)  # found in a linked worktree too: the refusal names where it is
        lead = sb.mark(LEAD)
        for marker, kind, result in (
            (plan, PLAN, sb.call("Agent", {"subagent_type": "10x:builder", "prompt": "go"}, sb.user)),
            (plan, PLAN, sb.bash("git switch -c feat/x", sb.user)),
            (plan, PLAN, sb.bash("git worktree add ../x; echo 'unclosed", sb.user)),
            (lead, LEAD, sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, sb.user)),
            (lead, LEAD, sb.call("Edit", {"old_string": "a", "new_string": "b"}, sb.user)),  # no file named
        ):
            check(result, DENY, f"{kind} marker")
            reason = result["reason"]
            assert str(marker) in reason, f"{kind}: the refusal does not name the marker {marker}: {reason!r}"
            assert f'`rm -f "{marker}"`' in reason, f"{kind}: the refusal does not say how to clear it: {reason!r}"
            assert "no longer running" in reason, f"{kind}: the refusal does not say when clearing is right: {reason!r}"


def test_a_project_dir_with_a_space_finds_its_marker_and_the_clear_hint_is_quoted() -> None:
    """Regression: the skills write the marker at `"${CLAUDE_PROJECT_DIR}/.runs/.markers/..."`, and the project dir may
    hold a space. The hook finds that marker, and the `rm -f` in its refusal clears it when run as given."""
    with scratch() as tmp:
        spaced = pathlib.Path(tmp) / "my projects"
        spaced.mkdir()
        sb = Sandbox(str(spaced))
        lead = sb.mark(LEAD)
        assert " " in str(lead), lead
        outside = sb.base / "else where"
        outside.mkdir()
        for cwd, project in ((sb.user, sb.user), (sb.user_subdir, sb.user), (outside, sb.user), (sb.story, sb.user)):
            expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, cwd, project_dir=project), DENY, f"spaced project dir, cwd {cwd.name}")
        expect(sb.call("Write", {"file_path": str(sb.user / ".runs" / "x.log"), "content": "x"}, outside, project_dir=sb.user), ALLOW, "spaced project dir: .runs")
        flush()
        result = sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, outside, project_dir=sb.user)
        check(result, DENY, "spaced project dir: the hint")
        hint = re.search(r"clear it with `([^`]*)`", result["reason"])
        assert hint and hint.group(1) == f'rm -f "{lead}"', f"the clear hint does not quote the path: {result['reason']!r}"
        subprocess.run(["sh", "-c", hint.group(1)], cwd=outside, check=True)
        assert not lead.exists(), "the quoted hint did not clear the marker"
        expect(sb.call("Write", {"file_path": str(sb.user / "src" / "app.py"), "content": "x"}, outside, project_dir=sb.user), ALLOW, "spaced project dir: cleared")


def test_the_marker_gates_do_not_slow_a_session_with_no_git_in_its_command() -> None:
    """A Bash call that never says `git` needs no marker lookup, so git need not run at all for it."""
    with scratch() as tmp:
        sb = Sandbox(tmp)
        sb.mark(PLAN)
        bin_dir = sb.base / "recording-git"
        bin_dir.mkdir()
        ran = sb.base / "git-ran"
        fake = bin_dir / "git"
        fake.write_text(f"#!/bin/sh\necho ran >> {ran}\nexit 99\n")
        fake.chmod(0o755)
        for command in ("ls -la", "npm test", "python3 -m pytest"):
            expect(hook_call("Bash", {"command": command}, sb.user, None, bin_dir), ALLOW, f"`{command}`")
        flush()
        assert not ran.exists(), "the hook ran git for a command that never names git"


# ---------------------------------------------------------------------------
# The hook never breaks a session on input it cannot read


def test_unreadable_input_is_not_a_decision() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        _, command = declared_pre_tool_use()
        for label, stdin in {
            "empty": "",
            "not JSON": "{ not json",
            "JSON array": "[]",
            "JSON null": "null",
            "no tool_name": json.dumps({"agent_type": "10x:builder", "cwd": str(sb.story)}),
            "tool_input not an object": json.dumps({"agent_type": "10x:builder", "tool_name": "Bash", "tool_input": "git push", "cwd": str(sb.story)}),
        }.items():
            result = run_declared(command, stdin, sb.story)
            assert result["code"] == 0, f"{label}: exit {result['code']}, stderr {result['stderr']!r}"
            assert result["decision"] in (ALLOW, DENY), f"{label}: unexpected output {result['stdout']!r}"
        # A plugin agent's Bash call with no command cannot be shown safe, but it runs nothing either.
        expect(sb.call("Bash", {}, sb.story, "10x:builder"), ALLOW, "Bash without a command")
        # A call the hook cannot judge (a cwd with a NUL byte makes git unrunnable) is refused for a
        # plugin agent, so a bug in the hook shows up; the main session is never refused.
        broken = {"session_id": SESSION, "cwd": str(sb.user) + "\x00", "tool_name": "Write",
                  "tool_input": {"file_path": str(sb.user / ".runs" / "a.log"), "content": "x"}}
        expect(run_declared(command, json.dumps({**broken, "agent_type": "10x:story-lead"}), sb.user), DENY, "story-lead, unjudgeable call")
        expect(run_declared(command, json.dumps(broken), sb.user), ALLOW, "main session, same call")
        # A tool the hook has no rule for passes through, and so does a story-lead's own launch of an agent.
        expect(sb.call("Read", {"file_path": str(sb.user / "README.md")}, sb.story, "10x:story-lead"), ALLOW, "Read")
        expect(sb.call("Agent", {"subagent_type": "10x:builder", "prompt": "x"}, sb.story, "10x:story-lead"), ALLOW, "Agent")


if __name__ == "__main__":
    for test in (
        test_declared_hook_covers_the_guarded_tools,
        test_the_hook_timeout_outlasts_its_git_budget,
        test_refused_commands_are_refused_for_every_plugin_agent_and_allowed_for_the_main_session,
        test_checkout_and_switch_are_refused_in_the_user_checkout,
        test_checkout_and_switch_are_allowed_in_a_story_or_program_worktree,
        test_checkout_follows_where_the_command_acts_not_only_the_cwd,
        test_a_target_that_does_not_exist_is_unknown_not_elsewhere,
        test_comments_do_not_hide_where_a_checkout_acts,
        test_unreadable_text_runs_a_checkout_only_where_it_plainly_acts,
        test_a_git_that_fails_or_hangs_refuses_checkout,
        test_git_status_and_log_are_allowed_for_every_agent,
        test_refused_commands_are_found_inside_larger_shell_lines,
        test_git_aliases_are_followed,
        test_a_deny_is_the_pre_tool_use_json_claude_code_reads,
        test_only_plugin_agents_are_policed,
        test_story_lead_may_edit_only_under_runs_and_the_context_root,
        test_story_lead_context_root_follows_the_configured_root,
        test_other_agents_and_the_main_session_may_edit_anywhere,
        test_story_lead_is_still_held_to_the_git_rules,
        test_stash_is_refused_anywhere_except_list_and_show,
        test_forced_branch_changes_are_refused_anywhere,
        test_discarding_changes_is_refused_in_the_user_checkout,
        test_discarding_changes_is_allowed_in_a_story_or_program_worktree,
        test_story_lead_writes_through_bash_only_under_runs_and_the_context_root,
        test_plan_marker_refuses_the_agent_tool_and_branch_or_worktree_creation,
        test_plan_marker_follows_git_aliases,
        test_plan_marker_polices_neither_edits_nor_other_tools,
        test_lead_marker_refuses_edits_outside_runs_and_the_context_root,
        test_lead_marker_polices_neither_agents_nor_git,
        test_lead_marker_refuses_bash_writes_outside_runs_and_the_context_root,
        test_both_markers_of_one_session_apply_together,
        test_a_marker_of_another_session_has_no_effect,
        test_with_no_marker_everything_is_allowed,
        test_a_marker_name_must_be_the_sessions_whole_id_and_a_known_kind,
        test_a_marker_in_any_worktree_of_the_repo_or_the_project_dir_applies,
        test_subagent_calls_are_not_gated_by_a_sessions_markers,
        test_a_resumed_session_is_gated_while_its_marker_is_present_and_free_once_it_is_cleared,
        test_a_gated_call_is_a_pre_tool_use_deny_and_an_allowed_one_is_silence,
        test_a_marker_refusal_names_the_marker_and_how_to_clear_it,
        test_a_project_dir_with_a_space_finds_its_marker_and_the_clear_hint_is_quoted,
        test_the_marker_gates_do_not_slow_a_session_with_no_git_in_its_command,
        test_unreadable_input_is_not_a_decision,
    ):
        test()
        print(f"ok {test.__name__}")
    print("ok")
