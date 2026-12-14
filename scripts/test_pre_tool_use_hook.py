#!/usr/bin/env python3
"""Hook contract test for the plugin's PreToolUse hook (guardrails, Q4 and Q12).

Reads hooks/hooks.json, takes the PreToolUse command line exactly as declared,
and runs it the way Claude Code does: through a shell, with CLAUDE_PLUGIN_ROOT
pointing at this repo, the session's cwd as the process cwd, and the PreToolUse
JSON on stdin (session_id, cwd, tool_name, tool_input, and for a plugin agent's
call agent_id and agent_type `10x:<agent>`; a main-session call has neither).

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
GUARDED_TOOLS = ("Bash", "Edit", "Write", "MultiEdit", "NotebookEdit")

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

    def call(self, tool_name: str, tool_input: dict, cwd: pathlib.Path, agent: str | None = None) -> dict:
        return hook_call(tool_name, tool_input, cwd, agent)

    def bash(self, command: str, cwd: pathlib.Path, agent: str | None = None) -> dict:
        return hook_call("Bash", {"command": command, "description": "hook test"}, cwd, agent)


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
    tool_name: str, tool_input: dict, cwd: pathlib.Path, agent: str | None = None, path_prefix: pathlib.Path | None = None
) -> Pending:
    """Run the declared command on one tool call; the result is {decision, reason, code, stdout, stderr}."""
    _, command = declared_pre_tool_use()
    payload = {
        "session_id": SESSION,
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
    return Pending(POOL.submit(run_declared, command, json.dumps(payload), cwd, path_prefix))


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


def run_declared(command: str, stdin: str, cwd: pathlib.Path, path_prefix: pathlib.Path | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "GIT_"))}
    if path_prefix is not None:  # a stand-in `git` the hook finds first
        env["PATH"] = f"{path_prefix}{os.pathsep}{env.get('PATH', '')}"
    env["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
    env["CLAUDE_PROJECT_DIR"] = str(cwd)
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
    for tool in ("Read", "Grep", "Glob", "Agent"):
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


def test_story_lead_may_edit_only_under_runs_and_the_context_root() -> None:
    with scratch() as tmp:
        sb = Sandbox(tmp)
        (sb.user / ".runs" / "2026-12-14-demo").mkdir()
        (sb.user / ".runs" / "escape").symlink_to(sb.user / "src")
        lead = "10x:story-lead"
        allowed = [
            sb.user / ".runs" / "2026-12-14-demo" / "stories" / "CP-08.log",
            sb.user / ".runs" / "new-run" / "summary.txt",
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
        for tool, shape in EDIT_SHAPES.items():
            for cwd in (sb.user, sb.story, sb.user_subdir):
                for path in allowed:
                    expect(sb.call(tool, shape(str(path)), cwd, lead), ALLOW, f"story-lead {tool} {path.relative_to(sb.base)} (cwd {cwd.name})")
                for path in refused:
                    expect(sb.call(tool, shape(str(path)), cwd, lead), DENY, f"story-lead {tool} {path} (cwd {cwd.name})")
            expect(sb.call(tool, shape("src/app.py"), sb.user, lead), DENY, f"story-lead {tool} relative src/app.py")
            expect(sb.call(tool, shape(".runs/x.log"), sb.user, lead), ALLOW, f"story-lead {tool} relative .runs/x.log")
            expect(sb.call(tool, shape("../.runs/x.log"), sb.user_subdir, lead), DENY, f"story-lead {tool} ../.runs from src/sub")
            expect(sb.call(tool, shape("../../.runs/x.log"), sb.user_subdir, lead), ALLOW, f"story-lead {tool} ../../.runs from src/sub")
        # A symlinked .runs/ (kept outside the checkout) is still .runs/.
        elsewhere = sb.base / "run-logs"
        elsewhere.mkdir()
        flush()
        (sb.story / ".runs").symlink_to(elsewhere)
        expect(sb.call("Write", {"file_path": str(sb.story / ".runs" / "a.log"), "content": "x"}, sb.story, lead), ALLOW, "symlinked .runs")
        # A call that names no file cannot be shown to be inside the allowed folders.
        for tool_input in ({}, {"content": "x"}, {"file_path": ""}, {"file_path": 7}, {"file_path": None}):
            expect(sb.call("Write", tool_input, sb.user, lead), DENY, f"story-lead Write with {tool_input!r}")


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
        # Bash is not policed for file writes: a stated limit, so a Bash write is allowed here.
        expect(sb.bash("echo line >> .runs/x.log", sb.user, lead), ALLOW, "story-lead Bash append")
        expect(sb.bash("echo line >> src/app.py", sb.user, lead), ALLOW, "story-lead Bash write (stated limit)")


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
        # A tool outside the matcher passes through.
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
        test_unreadable_input_is_not_a_decision,
    ):
        test()
        print(f"ok {test.__name__}")
    print("ok")
