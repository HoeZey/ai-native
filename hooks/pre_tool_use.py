#!/usr/bin/env python3
"""PreToolUse hook: guardrails for the plugin's agents and for a session that plans or leads a run (Q4, Q6, Q12, Q13).

Plugin agents ignore `hooks` and `permissionMode` in their frontmatter, so the
guardrails live here, in the plugin's own hook config. A call is a subagent's
when the hook input has an `agent_type` (`10x:<agent>` for a plugin agent) or an
`agent_id`; the main session's calls have neither. The agent rules below apply to
a plugin agent's calls and never refuse the main session. The marker rules in
"The main session under a marker" apply to the main session's calls only.

For every plugin agent (`10x:*`), a Bash call is refused when it runs
  - `git push`;
  - `git worktree remove`;
  - `git stash` with any subcommand but `list` or `show` (plain `git stash` is a
    push), in any directory: the stash is shared by every worktree of the repo;
  - `git branch` that forces: `-f`/`--force`, `-D`, `-M` or `-C`, alone or in a
    letter group (`-df`), and `--delete --force`; in any directory;
  - `git checkout` or `git switch` that acts in the user's checkout;
  - `git reset --hard`, `git restore` (every form but `--staged`/`-S` without
    `--worktree`/`-W`) and `git clean` with `-f`/`--force`, when they act in the
    user's checkout. In a linked worktree they pass (the integrator resets the
    program worktree).
`git status`, `git log`, `git stash list`, `git branch -d`/`-m`/`-c`, `git reset
--soft` and every other git command pass. A long option counts by any prefix of
it (`--forc`, `--har`), as git reads an abbreviation. Option letters are read
across a whole letter group, a value's letters too, so `git branch -uorigin/feat`
(it holds an `f`) is refused: give such a value as its own word.

For the story-lead and review-lead subagents (`10x:story-lead`,
`10x:review-lead`), Edit, Write, MultiEdit and
NotebookEdit are refused unless the file is under `.runs/` or the context root.
So is a Bash shell redirect that writes a file (`>`, `>>`, `>|`, `&>`, `&>>`,
`N>`, `>&file`) or a `tee [-a] <file>`, with the same path test, the path read
from the directory the shell is in at that point (`cd` followed as below). A
target the hook cannot read (`> "$LOG"`, a relative path after a `cd` it cannot
follow) is refused. `/dev/null`, `/dev/stdout`, `/dev/stderr` and fd duplications
(`2>&1`, `>&2`, `>&-`) always pass, and so does the skill's
`echo "<time> <line>" >> <run folder>/events.log`. The builder, the
remediator and the reviewers are unaffected.

The user's checkout is the main worktree of the repo: the directory whose git
dir equals its common git dir (`git rev-parse --git-dir --git-common-dir`). A
linked worktree (a story or program worktree, made by `git worktree add`) has a
git dir under `<common>/worktrees/`, so it is not. Where a command acts is the
hook input's `cwd`, moved by any `cd <dir>` earlier in the same command line
and by `git -C <dir>`. The hook does not work out where `--git-dir`,
`--work-tree`, `GIT_DIR`, `GIT_WORK_TREE` or `env -C` point: a command that names one acts
in an unknown directory. So does one whose directory the hook cannot read from
the command text (`cd "$X"`), and one where git fails or does not answer within
the hook's git budget (GIT_TIMEOUT, GIT_BUDGET). A checkout, switch or discard
in an unknown directory is refused rather than guessed. A `cd` or `-C` target
that does not exist when the hook runs is unknown too: a failed `cd` leaves the
shell where it was, so after `cd /typo; git checkout x` git acts in the previous
directory. The hook refuses it whatever joins the two (`;`, a newline or `&&`),
so a checkout in a directory made earlier in the same line
(`mkdir d && git -C d checkout x`) is refused as well: run it as its own call.

Reading a command line. Shell comments are dropped first. A command substitution
(`$( ... )`, or a backtick pair outside single quotes) is read as a command; a
`$(` is read so even inside single quotes or escaped, where the shell keeps it as
text, so such text that names a refused command is refused (`echo '$(git push)'`).
`bash -c`/`sh -c`, `eval`, a heredoc fed to a shell, `find -exec`, git aliases,
and the wrappers `env`, `command`, `timeout`, `nohup` and `xargs` are read
through. git, `tee` or a shell run under another wrapper (`sudo`, `exec`, `nice`,
`watch`, ...) is refused wherever the hook would judge it: the hook does not read
that wrapper's options. A line the tokenizer cannot read (a quote left open, as by an
unquoted `don't`) is refused wherever the hook reads the line: fix the quoting.

The main session under a marker (Q6, Q13). A skill writes a marker file on entry
and clears it on exit: `.runs/.markers/<session_id>.plan` while `/10x:program
plan` runs, `.runs/.markers/<session_id>.lead` while `/10x:program run` or a
standalone `/10x:implement` leads a run. The skill gets its session_id from the
`${CLAUDE_SESSION_ID}` substitution in its own text, which is the `session_id` of
every hook call of that session, and of the same session after `--resume`. The hook
looks for `<session_id>.<kind>` only in the `.runs/.markers/` of the project dir
`CLAUDE_PROJECT_DIR` (where the skills write it, by the absolute path that the
`${CLAUDE_PROJECT_DIR}` substitution gives them; the hook input's `cwd` when it is
unset). A marker of another session_id is never read, so a
crash cannot gate a later session; a resumed session keeps its session_id and stays
gated until its marker is cleared. A subagent's call carries the parent's session_id,
so no marker applies to a call that has an `agent_type` or an `agent_id`.
  - plan marker: the `Agent` tool, and `git branch` that is not plainly a listing
    (an option other than the read options, or a branch name with no list option),
    `git checkout -b/-B/--orphan/-t`, `git switch -c/-C/--orphan/-t` and
    `git worktree add`, are refused. `git status`, `git log`, `git branch` (plain,
    `--list`, `-a`, `-r`, `-v`, `--contains`, `--merged`, `--sort=...`, ...) pass, and
    so does every other call: the plan step writes the manifest with Write.
  - lead marker: Edit, Write, MultiEdit and NotebookEdit are refused unless the file
    is under `.runs/` or the context root, in any worktree of the repo (so the
    standalone story-lead's ticket and feature INDEX edits in the story worktree pass).
    A Bash redirect or `tee` is held to the same paths, as for the story-lead and
    review-lead subagents (so `echo ... >> <run folder>/events.log` passes). That write rule
    covers only files inside a worktree of the repo: a file outside every worktree
    (an isolated smoke resource under a temp folder) and one in the checkout's
    `.git/` (`info/exclude`) pass. The lead still
    launches agents, creates branches and worktrees, and runs any git command: the
    agent git rules never apply to the main session.
  - no marker, or a marker of another session: nothing is refused.
Every refusal a marker causes names the marker file and says how to clear it
(`rm -f "<path>"`, quoted: the path may hold a space) when the gated step is no longer running, so a marker left behind
(a plan step cut short, then `/10x:program run` in the same session) never strands it.

The context root is the `context/` folder, else `docs/`, that holds
`.ai-native.yml` or `INDEX.md` (the layout `implement` reads); `context/` when
neither has one. `.runs/` and the context root count in every worktree of the
repo that `git worktree list` shows: the user checkout, where run logs live,
and the story worktree, where the ticket and feature INDEX files are tracked. A cwd
outside a repo has only its own `.runs/` and `context/`. Paths are resolved
first (`..`, symlinks), so a link out of `.runs/` does not pass.

Decision format: a refusal is exit 0 with
`{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision":
"deny", "permissionDecisionReason": "..."}}` on stdout. An allow is silence:
the hook never answers `allow`, because that would skip the user's own
permission rules.

Stated limits. This is a guardrail against a well-meaning agent, not a sandbox.
  - Only redirects and `tee` are policed among file writes through Bash, and only
    for the story-lead, the review-lead and a session under its lead marker. `sed -i`, `cp`, `mv`,
    `python -c`, `dd of=`, `install` and every other writer pass: the role text
    is the rule there. Other agents' redirects are not policed at all. A number
    word just before a redirect (`echo 2 > f`) is read as its file descriptor.
  - Commands are read from their text. A command built at run time (variables,
    a script that calls git, `printf 'git push' | sh`,
    `python -c "subprocess.run(['git', 'push'])"`) is not seen. A git alias is
    followed when it is in git's config when the call is made, so one defined
    and used in the same command line (`git config alias.p push && git p`) is not.
  - Only the git rules above. Other ways to drop work in the user's checkout pass:
    `git reset --merge`/`--keep`, `git checkout-index -f`, `git read-tree -u`,
    `git clean` without `-f` where `clean.requireForce` is false, and
    `git worktree prune`. A branch moved or deleted without `git branch`
    (`git update-ref`) passes too.
  - The marker rules police Edit, Write, MultiEdit and NotebookEdit, a lead's
    redirects and `tee`, and the git commands named above, nothing else. A lead's
    `sed -i` or `cp` passes (the first limit), and so does `git push` in a plan
    session: the skill text is the rule there. A marker that cannot be read is no
    marker.

Input the hook cannot read is not a decision (exit 0, no output). A bug in the
hook while judging a plugin agent's call, or a main-session call that a marker
gates, is a refusal, so the failure shows instead of silently opening the
guardrail. A failure to look for a marker is no decision: it never blocks a
session that has no marker.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections.abc import Callable

PLUGIN = "10x"
# Agent names these rules mention. scripts/check-hooks.py reads this literal and requires an
# agents/<name>.md for each, so a renamed agent cannot silently lose its rule.
RULE_AGENTS = ("story-lead", "review-lead")
# The agents whose edits and shell writes are held to `.runs/` and the context root.
EDIT_GUARDED_AGENTS = frozenset(f"{PLUGIN}:{name}" for name in RULE_AGENTS)
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
LAUNCH_TOOL = "Agent"  # the hook's name for the subagent launch tool (claude-facts.md section 11)
# Every tool the rules police. scripts/check-hooks.py reads this literal and requires hooks.json's matcher to select
# each, so a tool added here without its matcher cannot silently stop being policed.
GUARDED_TOOLS = ("Bash", "Agent", "Edit", "Write", "MultiEdit", "NotebookEdit")
# Marker kinds: the extension of `.runs/.markers/<session_id>.<kind>`, and the git rule set the plan marker selects.
PLAN, LEAD = "plan", "lead"
AGENT = "agent"  # the git rule set for a plugin agent's calls
# scan() under LEAD applies no git rule: the lead marker polices only where the session writes files (its `writes`).
# A check of one file a Bash line writes (a redirect or a `tee`): (the path as written, the directory it is read from).
Writes = Callable[[str, "str | None"], None]
# Write targets that are never files of the repo.
_DEVICES = ("/dev/null", "/dev/stdout", "/dev/stderr")
MARKER_DIR = (".runs", ".markers")
_SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
PATH_KEYS = ("file_path", "notebook_path", "path")
CONTEXT_FOLDERS = ("context", "docs")
MAX_DEPTH = 4
# Seconds. One git run may take GIT_TIMEOUT, and all of a call's git runs together GIT_BUDGET; after that git
# counts as not answering, which refuses a checkout or switch. hooks/hooks.json gives the hook a longer
# `timeout`, so the hook decides before Claude Code stops waiting for it.
GIT_TIMEOUT = 5
GIT_BUDGET = 20
_STARTED = time.monotonic()

_PUNCTUATION = ";()<>|&\n"
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_DURATION = re.compile(r"\d+(\.\d+)?[smhd]?")
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
_KEYWORDS = {"!", "if", "then", "else", "elif", "do", "while", "until", "{", "}", "time", "coproc"}
# Commands that run the command that follows them, with the options of theirs that take a value. The hook reads
# through these.
_WRAPPERS = {
    "env": {"-u", "-C", "-S", "--unset", "--chdir"},
    "command": set(),
    "nohup": set(),
    "timeout": {"-s", "-k"},
    "xargs": {"-I", "-n", "-P", "-L", "-s", "-d", "-E", "-a"},
}
# Other commands that run the command that follows them. The hook does not read their options, so git, `tee` or a
# shell under one is refused, and a `cd` under one (`builtin cd`) leaves the directory unknown.
_OTHER_WRAPPERS = frozenset("sudo doas exec builtin nice ionice stdbuf setsid caffeinate unbuffer watch".split())
_EXEC_FLAGS = {"-exec", "-execdir", "-ok", "-okdir"}
# git options that take their value as the next word (`--name=value` is one word).
_GIT_VALUE_OPTIONS = {"--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env", "--attr-source"}

# git commands that are never aliases: any other subcommand is looked up as `alias.<name>` in git's config.
_BUILTINS = frozenset(
    "add am apply archive bisect blame branch bundle cat-file check-ignore checkout cherry cherry-pick clean clone "
    "commit config count-objects describe diff diff-tree fetch for-each-ref format-patch fsck gc grep hash-object "
    "help init log ls-files ls-remote ls-tree merge merge-base mv name-rev notes pull push range-diff rebase reflog "
    "remote reset restore rev-list rev-parse revert rm shortlog show show-ref sparse-checkout stash status submodule "
    "switch symbolic-ref tag update-ref version whatchanged worktree".split()
)

_HEREDOC = re.compile(r"(?<!<)<<(?!<)(-?)[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([^\s;&|()<>'\"]+))")
_SHELL_HEREDOC = re.compile(r"(?:^|[\s;&|(])(?:ba|z|da|k)?sh(?:\s+[-+]\S*)*\s*$")
_WORD_START = " \t\r\n;&|()<>`"

_PUSH = (
    "plugin agents do not run `git push`. Pushing is the user's call. Leave the work committed on its branch "
    "and name the push in your return."
)
_REMOVE = (
    "plugin agents do not run `git worktree remove`. The program-lead or the user closes a worktree. "
    "Leave it where it is and name it in your return."
)
_STASH = (
    "plugin agents do not run `git stash` (only `git stash list` and `git stash show` pass). The stash is shared by "
    "every worktree of the repo, so an entry pushed in one worktree can be popped or dropped in another. Commit work "
    "in progress on your branch instead."
)
_BRANCH_FORCE = (
    "plugin agents do not force a branch change (`git branch -f`/`--force`, `-D`, `-M`, `-C`): it can move or delete a "
    "branch another worktree or the user is on, and drop its commits. Use `git branch -d`, `-m` or `-c`, which refuse "
    "when work would be lost, or name the branch in your return for the program-lead or the user."
)
_CHECKOUT = (
    "{what} would act in the user's checkout, or in a directory the hook cannot place (a `cd` or `-C` target that is "
    "a variable or does not exist, `--git-dir`, `--work-tree`, `GIT_DIR` or `GIT_WORK_TREE`, or a git that did not "
    "answer). Plugin agents never switch the user's checkout or discard changes in it: they may be the user's "
    "uncommitted work. Work in a linked worktree: run the command from that worktree, or as "
    "`git -C <absolute worktree path> ...`, and do not chain `cd` before it."
)
_QUOTING = (
    "the hook cannot read this command line: a quote is left open, or the line ends in a backslash (an apostrophe in "
    "an unquoted word, like `don't`, opens a quote). Fix the quoting and run it again."
)
_WRAPPED = (
    "the hook does not read through `{wrapper}`, so it refuses git, `tee` or a shell run under it rather than guess "
    "what they would do. Run the command without `{wrapper}`."
)
_PLAN_AGENT = (
    "`/10x:program plan` launches no agent: the plan step reads the tickets and writes the manifest, nothing else. "
    "Finish the manifest and stop; `/10x:program run <manifest>` is the step that launches agents."
)
_PLAN_GIT = (
    "`/10x:program plan` creates no branch and no worktree ({what}). The plan step records the names the run will use "
    "in the manifest; `/10x:program run` creates them. Reading is fine: `git status`, `git log`, `git branch --list`."
)


class Refusal(Exception):
    """A tool call the guardrails refuse; the message is the reason Claude is shown."""


# ---------------------------------------------------------------------------
# Where git acts


def _run_git(args: list[str], cwd: str) -> subprocess.CompletedProcess | None:
    """git's answer, or None when it could not run or did not answer within the hook's git budget."""
    remaining = GIT_BUDGET - (time.monotonic() - _STARTED)
    if remaining <= 0:
        return None
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")}
    env["LC_ALL"] = "C"  # is_user_checkout reads git's English error text
    try:
        return subprocess.run(
            ["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=min(GIT_TIMEOUT, remaining)
        )
    except (OSError, subprocess.SubprocessError):
        return None


def is_user_checkout(directory: str) -> bool | None:
    """Whether git run in `directory` acts on a main worktree; None when unknown.

    A main worktree is one whose git dir equals the repo's common dir. A linked
    worktree's git dir is `<common>/worktrees/<name>`. A directory that is not
    in a repo is not one: git itself fails there. A directory that does not
    exist is None: a failed `cd` before git leaves it in the previous directory.
    Any other git failure, or no answer in time, is None: the caller cannot tell, so it refuses.
    """
    if not os.path.isdir(directory):
        return None
    result = _run_git(["rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"], directory)
    if result is None:
        return None
    if result.returncode != 0:
        return False if "not a git repository" in result.stderr else None
    lines = [line for line in result.stdout.splitlines() if not line.startswith("--path-format")]  # git < 2.31 echoes it
    if len(lines) != 2:
        return None
    git_path, common_path = (os.path.realpath(os.path.join(directory, line)) for line in lines)
    return git_path == common_path


def worktrees(cwd: str) -> list[str]:
    """Every worktree of the repo `cwd` is in, the main one first; `[cwd]` outside a repo."""
    result = _run_git(["worktree", "list", "--porcelain"], cwd)
    paths: list[str] = []
    if result is not None and result.returncode == 0:
        paths = [line[len("worktree ") :] for line in result.stdout.splitlines() if line.startswith("worktree ")]
    return paths or [cwd]


# ---------------------------------------------------------------------------
# Reading a shell command line


def _tokens(text: str) -> list[str]:
    lex = shlex.shlex(text, posix=True, punctuation_chars=_PUNCTUATION)
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""  # shlex would swallow the newline that ends a comment, merging two commands
    return list(lex)


def _split_heredocs(script: str) -> tuple[str, list[str]]:
    """The script without heredoc bodies, and the bodies fed to a shell (those are commands).

    A `<<WORD` with no closing `WORD` line is left alone: it is not a heredoc
    (`$((1 << 2))`), and dropping the rest of the script would hide commands.
    """
    lines = script.split("\n")
    out: list[str] = []
    shell_bodies: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        for match in _HEREDOC.finditer(line):
            delimiter = match.group(2) or match.group(3) or match.group(4)
            strip_tabs = match.group(1) == "-"
            end = next(
                (k for k in range(i, len(lines)) if (lines[k].lstrip("\t") if strip_tabs else lines[k]) == delimiter),
                None,
            )
            if end is None:
                continue
            if _SHELL_HEREDOC.search(line[: match.start()]):
                shell_bodies.append("\n".join(lines[i:end]))
            i = end + 1
    return "\n".join(out), shell_bodies


def _prepare(script: str) -> str:
    """The script without its comments, each backtick pair outside single quotes written as `$( ... )`.

    Quotes and escapes are read as the tokenizer reads them. Outside quotes, a `#`
    that starts a word starts a comment that runs to the end of the line, so an
    apostrophe in a comment opens no quote. An escaped backtick is text.
    """
    out: list[str] = []
    quote = ""
    tick = False  # inside a backtick substitution
    word_start = True  # the next character starts a word
    i = 0
    while i < len(script):
        ch = script[i]
        if ch == "#" and word_start:
            end = script.find("\n", i)
            i = len(script) if end == -1 else end
            continue
        if ch == "`" and quote != "'":
            out.append(")" if tick else "$(")
            tick, word_start = not tick, not quote
            i += 1
            continue
        step = 2 if ch == "\\" and quote != "'" else 1
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        out.append(script[i : i + step])
        word_start = not quote and step == 1 and ch in _WORD_START
        i += step
    return "".join(out)


def _as_command(word: str) -> str:
    """A word run as a command line (`bash -c`, `eval`). In double quotes the shell drops the backslash of `\\``, and
    the tokenizer keeps it, so it is dropped here (in single quotes it is text: reading it as a backtick refuses more)."""
    return word.replace("\\`", "`")


def _inner_substitutions(word: str) -> list[str]:
    """The bodies of `$( ... )` inside one word (a quoted string that holds a substitution)."""
    bodies = []
    start = 0
    while (open_at := word.find("$(", start)) != -1:
        depth, j = 1, open_at + 2
        while j < len(word) and depth:
            depth += {"(": 1, ")": -1}.get(word[j], 0)
            j += 1
        bodies.append(word[open_at + 2 : j - 1 if depth == 0 else j])
        start = open_at + 2
    return bodies


def _resolve(base: str | None, path: str) -> str | None:
    """`path` as seen from `base`, or None when the text does not name one directory."""
    if base is None:
        return None
    path = path.replace("${HOME}", "~").replace("$HOME", "~")
    if "$" in path or "`" in path or "*" in path:
        return None
    if path.startswith("~"):
        path = os.path.expanduser(path)
        if path.startswith("~"):
            return None
    return os.path.normpath(os.path.join(base, path))


def scan(script: str, cwd: str | None, depth: int = 0, rules: str = AGENT, writes: Writes | None = None) -> None:
    """Raise Refusal when the shell text runs a refused command. `cwd` None means unknown.

    `rules` picks the git rule set: AGENT (a plugin agent's calls), PLAN (the main session under a plan marker) or
    LEAD (no git rule). `writes`, when given, judges every file a redirect or a `tee` writes.
    """
    if depth > MAX_DEPTH:
        return
    script = script.replace("\\\n", "")
    script, shell_bodies = _split_heredocs(script)
    for body in shell_bodies:
        scan(body, cwd, depth + 1, rules, writes)
    try:
        tokens = _tokens(_prepare(script))
    except ValueError:  # an open quote, or a trailing backslash
        raise Refusal(_QUOTING) from None

    scopes = [cwd]  # the directory each parenthesis level runs in
    segment: list[str] = []
    skip_next = False
    target = ""  # the redirect operator whose target is the next word: `>` writes a file, `<` reads one

    def flush() -> None:
        nonlocal segment
        if segment:
            scopes[-1] = _segment(segment, scopes[-1], depth, rules, writes)
        segment = []

    for token in tokens:
        if all(ch in _PUNCTUATION for ch in token):
            redirect = False
            if ("<" in token or ">" in token) and segment and segment[-1].isdigit():
                segment.pop()  # the file descriptor of `2>` or `3<`, not an argument
            for ch in token:
                if ch == "(":
                    flush()
                    scopes.append(scopes[-1])
                elif ch == ")":
                    flush()
                    if len(scopes) > 1:
                        scopes.pop()
                elif ch in "<>":
                    redirect = True
                else:
                    flush()
            skip_next = redirect and "(" not in token
            target = token if skip_next else ""
            continue
        if skip_next:
            skip_next = False
            duplicate = target.endswith("&") and (token.isdigit() or token == "-")  # `2>&1`, `>&2`, `>&-`
            if writes is not None and ">" in target and not duplicate:
                writes(token, scopes[-1])
            continue
        for body in _inner_substitutions(token):
            scan(body, scopes[-1], depth + 1, rules, writes)
        segment.append(token)
    flush()


def _segment(words: list[str], cwd: str | None, depth: int, rules: str = AGENT, writes: Writes | None = None) -> str | None:
    """Judge one simple command. Returns the directory the next command runs in."""
    elsewhere = False  # GIT_DIR or GIT_WORK_TREE is set: git acts where the hook does not work out
    here = cwd  # where this command runs; `env -C` moves it somewhere the hook does not follow
    wrapper: str | None = None
    takes_value: set[str] | None = None  # the value options of the wrapper being read through
    i = 0
    while i < len(words):
        word = words[i]
        if _ASSIGNMENT.match(word):
            elsewhere = elsewhere or word.startswith(("GIT_DIR=", "GIT_WORK_TREE="))
        elif word in _KEYWORDS:
            pass
        elif os.path.basename(word) in _WRAPPERS:
            wrapper = os.path.basename(word)
            takes_value = _WRAPPERS[wrapper]
        elif wrapper == "env" and word.startswith(("-C", "--chdir")):
            here = None
            i += word in ("-C", "--chdir")  # the directory is the next word
        elif takes_value is not None and word in takes_value:
            i += 1
        elif takes_value is None or not (word.startswith("-") or _DURATION.fullmatch(word)):
            break
        i += 1
    if i >= len(words):
        return cwd
    program, args = os.path.basename(words[i]), words[i + 1 :]

    for at, arg in enumerate(args):  # find ... -exec <command> ... ;
        if arg in _EXEC_FLAGS:
            end = next((k for k in range(at + 1, len(args)) if args[k] in (";", "+")), len(args))
            _segment(args[at + 1 : end], here, depth, rules, writes)

    if program == "git":
        _git(args, here, elsewhere, depth, rules, writes)
    elif program in _OTHER_WRAPPERS:
        # The hook does not read this wrapper's options, so it refuses what it would judge under it: git (or a shell
        # that may run git) where the git rules apply, `tee` (or a shell) where writes are judged.
        wrapped = {os.path.basename(w) for arg in args for w in arg.split()}
        judged = (_SHELLS | {"git"} if rules != LEAD else set()) | (_SHELLS | {"tee"} if writes is not None else set())
        if wrapped & judged:
            raise Refusal(_WRAPPED.format(wrapper=program))
        return None if wrapped & {"cd", "pushd", "popd"} else cwd
    elif program == "tee":
        if writes is not None:
            files = False  # after `--`, every word is a file
            for arg in args:
                if files or arg == "-" or not arg.startswith("-"):
                    writes(arg, here)
                files = files or arg == "--"
    elif program in _SHELLS:
        for at, arg in enumerate(args):
            if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:] and at + 1 < len(args):
                scan(_as_command(args[at + 1]), here, depth + 1, rules, writes)
                break
    elif program == "eval":
        scan(_as_command(" ".join(args)), here, depth + 1, rules, writes)
    elif program in ("cd", "pushd"):
        target = next((a for a in args if a == "-" or not a.startswith("-")), None)
        moved = None if target in (None, "-") else _resolve(cwd, target)
        return moved if moved is not None and os.path.isdir(moved) else None  # a failed cd: unknown
    elif program == "popd":
        return None
    return cwd


def _config_alias(name: str, directory: str | None) -> str | None:
    """`alias.<name>` from git's config as seen from `directory`, for a name that is not a git command."""
    if directory is None or name in _BUILTINS or name.startswith("-"):
        return None
    result = _run_git(["config", "--get", f"alias.{name}"], directory)
    value = result.stdout.strip() if result is not None and result.returncode == 0 else ""
    return value or None


def _git(
    args: list[str], cwd: str | None, elsewhere: bool, depth: int, rules: str = AGENT, writes: Writes | None = None
) -> None:
    """Judge `git <args>` run in `cwd`. `elsewhere`: GIT_DIR or GIT_WORK_TREE is set, so where git acts is unknown."""
    directory = cwd
    aliases: dict[str, str] = {}
    i = 0
    while i < len(args):
        arg = args[i]
        value = args[i + 1] if i + 1 < len(args) else ""
        if arg == "-C":
            directory = _resolve(directory, value)
            i += 2
        elif arg == "-c":
            name, _, alias = value.partition("=")
            if name.lower().startswith("alias."):
                aliases[name[len("alias.") :].lower()] = alias
            i += 2
        elif arg.startswith("-"):
            elsewhere = elsewhere or arg.startswith(("--git-dir", "--work-tree"))
            i += 2 if arg in _GIT_VALUE_OPTIONS else 1
        else:
            break
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1 :]
    for _ in range(3):  # an alias of an alias
        alias = aliases.get(sub.lower()) or _config_alias(sub, directory)
        if not alias:
            break
        if alias.startswith("!"):  # a shell alias runs as its own command line
            scan(alias[1:] + " " + " ".join(shlex.quote(a) for a in rest), directory, depth + 1, rules, writes)
            return
        words = alias.split()
        if not words:
            break
        sub, rest = words[0], words[1:] + rest

    if rules == PLAN:
        _plan_git(sub, rest)
    elif rules == AGENT:
        _agent_git(sub, rest, lambda: None if elsewhere or directory is None else is_user_checkout(directory))


# ---------------------------------------------------------------------------
# Reading git options

def _options(words: list[str]) -> tuple[list[str], list[str], list[str]]:
    """The long option names, the short option groups (`-df` is `df`) and the other words of a git command, read up
    to `--`; every word after it is another word. A value attached to a short option is read as letters too."""
    longs: list[str] = []
    shorts: list[str] = []
    others: list[str] = []
    for at, word in enumerate(words):
        if word == "--":
            others += words[at + 1 :]
            break
        if word.startswith("--"):
            longs.append(word.partition("=")[0])
        elif word.startswith("-") and len(word) > 1:
            shorts.append(word[1:])
        else:
            others.append(word)
    return longs, shorts, others


def _names(longs: list[str], *options: str) -> bool:
    """Whether a long option is one of `options`, or a prefix of one: git reads an abbreviation (`--forc`)."""
    return any(option.startswith(name) for name in longs for option in options)


# ---------------------------------------------------------------------------
# The agent rules for one git subcommand

_SWITCHES = "`git checkout` and `git switch`"
_DISCARDS = {"reset": "`git reset --hard`", "restore": "`git restore`", "clean": "`git clean -f`"}


def _forces_branch(words: list[str]) -> bool:
    """Whether `git branch <words>` forces: `-f`/`--force`, `-D`, `-M`, `-C` (alone or in a letter group)."""
    longs, shorts, _ = _options(words)
    return _names(longs, "--force") or any(letter in "fDMC" for letter in "".join(shorts))


def _discards(sub: str, words: list[str]) -> bool:
    """Whether `git reset --hard`, `git restore` (other than `--staged` alone) or `git clean -f` drops tree changes."""
    longs, shorts, _ = _options(words)
    letters = "".join(shorts)
    if sub == "reset":
        return _names(longs, "--hard")
    if sub == "restore":
        staged = "S" in shorts or "--staged" in longs
        return not staged or "W" in letters or _names(longs, "--worktree")
    if sub == "clean":
        return "f" in letters or _names(longs, "--force")
    return False


def _agent_git(sub: str, rest: list[str], mine: Callable[[], "bool | None"]) -> None:
    """The agent rule set for one resolved subcommand. `mine()` says whether git acts in the user's checkout (None when
    the hook cannot tell); it runs git, so it is called only for a command that needs it."""
    if sub == "push":
        raise Refusal(_PUSH)
    if sub == "worktree":
        if next((a for a in rest if not a.startswith("-")), None) == "remove":
            raise Refusal(_REMOVE)
    elif sub == "stash":
        if not rest or rest[0] not in ("list", "show"):
            raise Refusal(_STASH)
    elif sub == "branch":
        if _forces_branch(rest):
            raise Refusal(_BRANCH_FORCE)
    elif sub in ("checkout", "switch") or _discards(sub, rest):
        if mine() is not False:
            raise Refusal(_CHECKOUT.format(what=_DISCARDS.get(sub, _SWITCHES)))


# ---------------------------------------------------------------------------
# The plan gate: no branch, no worktree

# `git branch` options that only read; any other option may change a branch. With a list option, the other words are
# patterns, not names of branches to create.
_BRANCH_READS = frozenset(
    "--list --show-current --all --remotes --verbose --sort --format --color --no-color --column --no-column --abbrev "
    "--no-abbrev --ignore-case --omit-empty --contains --no-contains --merged --no-merged --points-at".split()
)
_BRANCH_LISTS = frozenset("--list --contains --no-contains --merged --no-merged --points-at".split())
_BRANCH_READ_LETTERS = "lavri"  # -l list, -a all, -v verbose, -r remotes, -i ignore case
_CREATE = {  # option letters and long options that make `git checkout` / `git switch` create a branch
    "checkout": ("bBt", ("--orphan", "--track")),
    "switch": ("cCt", ("--create", "--force-create", "--orphan", "--track")),
}


def _branch_changes(words: list[str]) -> bool:
    """Whether `git branch <words>` may create, copy, rename, delete or retarget a branch: it has an option that is not
    a read option, or a name that no list option makes a pattern."""
    longs, shorts, others = _options(words)
    letters = "".join(shorts)
    if any(name not in _BRANCH_READS for name in longs) or any(letter not in _BRANCH_READ_LETTERS for letter in letters):
        return True
    return bool(others) and "l" not in letters and not _BRANCH_LISTS.intersection(longs)


def _creates_branch(sub: str, words: list[str]) -> bool:
    """Whether `git checkout` or `git switch <words>` creates a branch (-b, -c, --orphan, --track, ...)."""
    letters, options = _CREATE[sub]
    longs, shorts, _ = _options(words)
    return _names(longs, *options) or any(letter in letters for letter in "".join(shorts))


def _plan_git(sub: str, rest: list[str]) -> None:
    """The plan gate's git rule for one resolved subcommand: refuse what creates a branch or a worktree."""
    if sub == "worktree":
        if next((a for a in rest if not a.startswith("-")), None) == "add":
            raise Refusal(_PLAN_GIT.format(what="`git worktree add`"))
    elif sub == "branch":
        if _branch_changes(rest):
            raise Refusal(_PLAN_GIT.format(what="`git branch` with a name or a change flag; listing is allowed"))
    elif sub in _CREATE and _creates_branch(sub, rest):
        raise Refusal(_PLAN_GIT.format(what=f"`git {sub}` that creates a branch"))


# ---------------------------------------------------------------------------
# The story-lead's and review-lead's edits, and a lead session's


def context_name(trees: list[str]) -> str:
    """`context`, else `docs`, whichever holds `.ai-native.yml` or `INDEX.md` in some worktree; `context` if neither."""
    for folder in CONTEXT_FOLDERS:
        for tree in trees:
            base = os.path.join(tree, folder)
            if os.path.isfile(os.path.join(base, ".ai-native.yml")) or os.path.isfile(os.path.join(base, "INDEX.md")):
                return folder
    return CONTEXT_FOLDERS[0]


def check_edit(tool_input: dict, cwd: str, who: str, trees: list[str] | None = None) -> None:
    """Refuse an edit outside `.runs/` and the context root of every worktree. `who` is named in the refusal."""
    path = next((tool_input[k] for k in PATH_KEYS if tool_input.get(k)), None)
    if not isinstance(path, str):
        raise Refusal(f"{who} may edit only under `.runs/` and the context root, and this call names no file.")
    target = os.path.realpath(os.path.join(cwd, os.path.expanduser(path)))
    trees = worktrees(cwd) if trees is None else trees
    roots = _outside(target, trees)
    if roots:
        raise Refusal(
            f"{who} does not edit {target}. It writes only under `.runs/` and the context root "
            f"({roots[0]} and {roots[1]}, and the same folders in the repo's other worktrees). "
            "Product code and tests are the builder's and the remediator's: launch one of them."
        )


def _outside(target: str, trees: list[str]) -> list[str]:
    """The allowed roots (`.runs/` and the context root of every worktree) when the resolved `target` is under none of
    them, else an empty list."""
    folder = context_name(trees)
    roots = [os.path.realpath(os.path.join(tree, name)) for tree in trees for name in (".runs", folder)]
    if any(target == root or target.startswith(root + os.sep) for root in roots):
        return []
    return roots


def write_guard(cwd: str, who: str, trees: list[str] | None = None) -> Writes:
    """The `writes` check of scan() for a session held to `.runs/` and the context root: the same path test as
    check_edit, on the file a Bash redirect or `tee` writes, read from the directory the shell is in at that point.
    The worktrees are listed on the first write, so a Bash line that writes no file runs no git."""
    known: list[list[str]] = [trees] if trees is not None else []

    def check(path: str, directory: str | None) -> None:
        if path in _DEVICES:
            return
        if directory is None and path.startswith(("/", "~")):
            directory = "/"  # an absolute path does not depend on where the shell is
        resolved = _resolve(directory, path)
        if resolved is None:
            raise Refusal(
                f"{who} writes files through Bash only under `.runs/` and the context root, and the hook cannot read "
                f"where `{path}` is (a variable, a glob, or a relative path after a `cd` it cannot follow). "
                "Write to a literal path, absolute or relative to the session's directory."
            )
        if not known:
            known.append(worktrees(cwd))
        target = os.path.realpath(resolved)
        # Only a file inside a worktree of the repo can be product code. A lead writes outside them (isolated smoke
        # resources under a temp folder) and into the git dir (`.git/info/exclude`), so both pass.
        inside = [os.path.realpath(tree) for tree in known[0]]
        if not any(target.startswith(tree + os.sep) for tree in inside):
            return
        if any(target.startswith(os.path.join(tree, ".git") + os.sep) for tree in inside):
            return
        roots = _outside(target, known[0])
        if roots:
            raise Refusal(
                f"{who} does not write {target} through a Bash redirect or `tee`. It writes only under `.runs/` and the "
                f"context root ({roots[0]} and {roots[1]}, and the same folders in the repo's other worktrees); "
                "`/dev/null` and fd duplications like `2>&1` are fine. Product code and tests are the builder's and "
                "the remediator's: launch one of them."
            )

    return check


# ---------------------------------------------------------------------------
# The main session under a marker


def session_trees(cwd: str) -> list[str]:
    """Every worktree of the repo `cwd` is in, plus the session's project dir (`CLAUDE_PROJECT_DIR`) and the worktrees of
    its repo when it is not one of them: a session that started in a subfolder, or whose shell moved out of the repo."""
    trees = worktrees(cwd)
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    if project and os.path.isdir(project):
        known = {os.path.realpath(tree) for tree in trees}
        if os.path.realpath(project) not in known:
            known.add(os.path.realpath(project))
            trees = [*trees, project, *(tree for tree in worktrees(project) if os.path.realpath(tree) not in known)]
    return trees


def find_marker(session: object, kind: str, cwd: str) -> str | None:
    """The path of `.runs/.markers/<session>.<kind>` in the project dir (`CLAUDE_PROJECT_DIR`, else `cwd`) when it is
    there, else None. A session id that is not a plain id has none."""
    if not isinstance(session, str) or not _SESSION_ID.fullmatch(session):
        return None
    path = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR") or cwd, *MARKER_DIR, f"{session}.{kind}")
    return path if os.path.isfile(path) else None


_MARKER_STEP = {PLAN: "`/10x:program plan`", LEAD: "`/10x:program run` or a standalone `/10x:implement`"}


def _naming(refusal: str, kind: str, marker: str) -> Refusal:
    """A marker refusal that names the marker and how to clear it, so a leftover marker never strands the session."""
    return Refusal(
        f"{refusal} (This session's {kind} marker {marker} is in place. If {_MARKER_STEP[kind]} is no longer running in "
        f"this session, clear it with `rm -f \"{marker}\"` and try again.)"
    )


def judge_main(data: dict, tool: object, tool_input: dict, cwd: str) -> None:
    """The plan gate and the lead gate, for a call with no agent_type: refused only under this session's own marker."""
    command = tool_input.get("command")
    kinds: list[str] = []
    if tool == LAUNCH_TOOL:
        kinds = [PLAN]
    elif tool == "Bash" and isinstance(command, str):
        # A Bash line that never says `git` cannot create a branch, and one with no `>` and no `tee` writes no file
        # through the shell, so neither needs a marker lookup.
        if "git" in command:
            kinds.append(PLAN)
        if ">" in command or "tee" in command:
            kinds.append(LEAD)
    elif tool in EDIT_TOOLS:
        kinds = [LEAD]
    try:
        markers = [(kind, find_marker(data.get("session_id"), kind, cwd)) for kind in kinds]
    except Exception:  # no decision: a failure to look for a marker never blocks a session that has none
        return
    lead = "a session that leads a run (`/10x:program run`, `/10x:implement`)"
    for kind, marker in markers:
        if marker is None:
            continue
        try:
            if kind == LEAD and tool in EDIT_TOOLS:
                check_edit(tool_input, cwd, lead, session_trees(cwd))
            elif kind == LEAD:
                scan(command, cwd, rules=LEAD, writes=write_guard(cwd, lead, session_trees(cwd)))
            elif tool == LAUNCH_TOOL:
                raise Refusal(_PLAN_AGENT)
            else:
                scan(command, cwd, rules=PLAN)
        except Refusal as refusal:
            raise _naming(str(refusal), kind, marker) from None
        except Exception as error:  # the marker says this session is gated, so a call the hook cannot judge is refused
            failed = f"the PreToolUse hook failed on this call ({type(error).__name__}: {error}), and it refuses what it cannot judge."
            raise _naming(failed, kind, marker) from None


# ---------------------------------------------------------------------------


def judge(data: dict) -> None:
    tool, tool_input = data.get("tool_name"), data.get("tool_input")
    if not isinstance(tool_input, dict):
        return
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) and data.get("cwd") else os.getcwd()
    agent = data.get("agent_type")
    if not agent and not data.get("agent_id"):  # the main session
        judge_main(data, tool, tool_input, cwd)
        return
    if not isinstance(agent, str) or not agent.startswith(PLUGIN + ":"):
        return
    who = f"the {agent[len(PLUGIN) + 1:]}"
    if tool == "Bash":
        command = tool_input.get("command")
        if isinstance(command, str):
            scan(command, cwd, writes=write_guard(cwd, who) if agent in EDIT_GUARDED_AGENTS else None)
    elif tool in EDIT_TOOLS and agent in EDIT_GUARDED_AGENTS:
        check_edit(tool_input, cwd, who)


def deny(reason: str) -> None:
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"10x guardrail: {reason}",
            }
        },
        sys.stdout,
    )


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return
    if not isinstance(data, dict):
        return
    try:
        judge(data)
    except Refusal as refusal:
        deny(str(refusal))
    except Exception as error:  # a plugin agent's call the hook could not judge is refused, so the failure shows
        agent = data.get("agent_type")
        if isinstance(agent, str) and agent.startswith(PLUGIN + ":"):
            deny(f"the PreToolUse hook failed on this call ({type(error).__name__}: {error}), and it refuses what it cannot judge.")


if __name__ == "__main__":
    main()
    sys.exit(0)
