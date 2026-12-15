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
--soft` and every other git command pass. A long option counts by any prefix git
takes (`--forc`, `--har`).

For the story-lead subagent (`10x:story-lead`), Edit, Write, MultiEdit and
NotebookEdit are refused unless the file is under `.runs/` or the context root.
So is a Bash shell redirect that writes a file (`>`, `>>`, `>|`, `&>`, `&>>`,
`N>`, `>&file`) or a `tee [-a] <file>`, with the same path test, the path read
from the directory the shell is in at that point (`cd` followed as above). A
target the hook cannot read (`> "$LOG"`, a relative path after a `cd` it cannot
follow) is refused. `/dev/null`, `/dev/stdout`, `/dev/stderr` and fd duplications
(`2>&1`, `>&2`, `>&-`) always pass, and so does the skill's
`echo "<time> <line>" >> <run folder>/events.log`. The builder and the
remediator are unaffected.

The user's checkout is the main worktree of the repo: the directory whose git
dir equals its common git dir (`git rev-parse --git-dir --git-common-dir`). A
linked worktree (a story or program worktree, made by `git worktree add`) has a
git dir under `<common>/worktrees/`, so it is not. Where a command acts is the
hook input's `cwd`, moved by any `cd <dir>` earlier in the same command line
and by `git -C <dir>`, `--work-tree`, `--git-dir`, `GIT_WORK_TREE` and
`GIT_DIR`. A directory the hook cannot read from the command text (`cd "$X"`)
is refused rather than guessed, and so is one where git fails or does not
answer within the hook's git budget (GIT_TIMEOUT, GIT_BUDGET). A `cd`, `-C` or
`--work-tree` target that does not exist when the hook runs is unknown too: a
failed `cd` leaves the shell where it was, so after `cd /typo; git checkout x`
git acts in the previous directory. The hook refuses it whatever joins the two
(`;`, a newline or `&&`), so a checkout in a directory made earlier in the same
line (`mkdir d && git -C d checkout x`) is refused as well: run it as its own call. The
same holds for `git reset --hard`, `git restore` and `git clean -f`. A line the
tokenizer cannot read (an unbalanced quote) runs one of those only when nothing
on it can move where git acts; its other rules are read from the plain text.
Shell comments are dropped first; a `$(` or backtick inside single quotes, or
escaped, is text, not a command.

The main session under a marker (Q6, Q13). A skill writes a marker file on entry
and clears it on exit: `.runs/.markers/<session_id>.plan` while `/10x:program
plan` runs, `.runs/.markers/<session_id>.lead` while `/10x:program run` or a
standalone `/10x:implement` leads a run. The skill gets its session_id from the
`${CLAUDE_SESSION_ID}` substitution in its own text, which is the `session_id` of
every hook call of that session, and of the same session after `--resume`. The hook
looks for `<session_id>.<kind>` in the `.runs/.markers/` of the project dir
`CLAUDE_PROJECT_DIR` (where the skills write it, by the absolute path that the
`${CLAUDE_PROJECT_DIR}` substitution gives them) and of every worktree of the repo
(the user checkout and the linked ones). A marker of another session_id is never read, so a
crash cannot gate a later session; a resumed session keeps its session_id and stays
gated until its marker is cleared. A subagent's call carries the parent's session_id,
so no marker applies to a call that has an `agent_type` or an `agent_id`.
  - plan marker: the `Agent` tool, and `git branch` that creates, copies, renames,
    deletes or retargets a branch, `git checkout -b/-B/--orphan/-t`, `git switch
    -c/-C/--orphan/-t` and `git worktree add`, are refused. `git status`, `git log`,
    `git branch` (plain, `--list`, `-a`, `-r`, `-v`, `--contains`, ...) pass, and so
    does every other call: the plan step writes the manifest with Write.
  - lead marker: Edit, Write, MultiEdit and NotebookEdit are refused unless the file
    is under `.runs/` or the context root, in any worktree of the repo (so the
    standalone story-lead's ticket and progress.md edits in the story worktree pass).
    A Bash redirect or `tee` is held to the same paths, as for the story-lead
    subagent (so `echo ... >> <run folder>/events.log` passes). That write rule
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
and the story worktree, where the ticket and progress files are tracked. A cwd
outside a repo has only its own `.runs/` and `context/`. Paths are resolved
first (`..`, symlinks), so a link out of `.runs/` does not pass.

Decision format: a refusal is exit 0 with
`{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision":
"deny", "permissionDecisionReason": "..."}}` on stdout. An allow is silence:
the hook never answers `allow`, because that would skip the user's own
permission rules.

Stated limits. This is a guardrail against a well-meaning agent, not a sandbox.
  - Only redirects and `tee` are policed among file writes through Bash, and only
    for the story-lead and a session under its lead marker. `sed -i`, `cp`, `mv`,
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
    session: the skill text is the rule there. A marker that cannot be read (no
    git, no `.runs/`) is no marker.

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
# Agent names these rules mention (the first is the story-lead). scripts/check-hooks.py reads this
# literal and requires an agents/<name>.md for each, so a renamed agent cannot silently lose its rule.
RULE_AGENTS = ("story-lead",)
EDIT_GUARDED_AGENT = f"{PLUGIN}:{RULE_AGENTS[0]}"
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
# Commands that run the command that follows them, with the options of theirs that take a value.
_WRAPPERS = {
    "env": {"-u", "-C", "-S", "--unset", "--chdir"},
    "command": set(),
    "builtin": set(),
    "exec": {"-a"},
    "nohup": set(),
    "nice": {"-n"},
    "ionice": {"-c", "-n", "-p"},
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-r", "-t", "-T", "-U"},
    "doas": {"-u", "-C"},
    "timeout": {"-s", "-k"},
    "xargs": {"-I", "-n", "-P", "-L", "-s", "-d", "-E", "-a"},
    "stdbuf": {"-i", "-o", "-e"},
    "setsid": set(),
    "caffeinate": set(),
    "unbuffer": set(),
    "watch": {"-n", "-d"},
}
_EXEC_FLAGS = {"-exec", "-execdir", "-ok", "-okdir"}
# git options that take their value as the next word (`--name=value` is one word).
_GIT_VALUE_OPTIONS = {"--namespace", "--super-prefix", "--config-env", "--attr-source"}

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
_RAW_PUSH = re.compile(r"\bgit\b[^;&|\n]*\bpush\b")
_RAW_REMOVE = re.compile(r"\bgit\b[^;&|\n]*\bworktree\b[^;&|\n]*\bremove\b")
_RAW_SWITCH = re.compile(r"\bgit\b[^;&|\n]*\b(checkout|switch)\b")
# The agent rules' plain-text reading of the subcommands that need their options read.
_RAW_AGENT = re.compile(r"\bgit\b[^;&|\n]*?(?<![\w-])(stash|branch|reset|restore|clean)(?![\w-])([^;&|\n]*)")
# A redirect that writes a file, and its target, in text the tokenizer cannot read (`>&` with a number is a dup).
_RAW_REDIRECT = re.compile(r"(&>>?|>>?\|?|>&)[ \t]*([^\s;&|()<>]+)")
_RAW_TEE = re.compile(r"(?:^|[\s;&|(])tee\b([^;&|\n]*)")
# The plan gate's plain-text reading: every `git ... <branch|checkout|switch|worktree> <rest of the command>`.
_RAW_PLAN = re.compile(r"\bgit\b[^;&|\n]*?(?<![\w-])(branch|checkout|switch|worktree)(?![\w-])([^;&|\n]*)")
# Text that can move where git acts; with it, unreadable text does not name the checkout statically.
_RAW_ELSEWHERE = re.compile(r"(?:^|[\s;&|(`])(?:cd|pushd|popd)\b|\s-C|--work-tree|--git-dir|\bGIT_(?:DIR|WORK_TREE)\b")
_WORD_START = " \t\r\n;&|()<>`"
_LITERAL_PAREN = "\ue000"  # _prepare: the `(` of a `$(` that is not a substitution
_LITERAL_BACKTICK = "\ue001"  # _prepare: a backtick that is not a substitution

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
_PLAN_AGENT = (
    "`/10x:program plan` launches no agent: the plan step reads the board and writes the manifest, nothing else. "
    "Finish the manifest and stop; `/10x:program run <manifest>` is the step that launches agents."
)
_PLAN_GIT = (
    "`/10x:program plan` creates no branch and no worktree ({what}). The plan step records the names the run will use "
    "in the manifest; `/10x:program run` creates them. Reading is fine: `git status`, `git log`, `git branch --list`."
)


class Refusal(Exception):
    """A tool call the guardrails refuse; the message is the reason Claude is shown."""


_SWITCHES = "`git checkout` and `git switch`"
_NEVER = {
    _SWITCHES: "Plugin agents never switch the user's checkout.",
    "discard": "Plugin agents never discard changes in the user's checkout: they may be the user's uncommitted work.",
}


def _checkout(where: str | None, known: bool = True, what: str = _SWITCHES) -> str:
    """The refusal of a command that acts (or may act) in the user's checkout. `what` names the command."""
    if where is None:
        named = "a directory this command does not name statically, or a `cd` target that does not exist"
    elif not os.path.isdir(where):
        named = f"{where}, which does not exist, so the hook cannot tell where git would act"
    elif known:
        named = f"the user's checkout ({where})"
    else:
        named = f"{where}, and git could not say in time whether that is the user's checkout"
    return (
        f"{what} would act in {named}. {_NEVER.get(what, _NEVER['discard'])} "
        "Work in a linked worktree: run the command from that worktree, or as `git -C <absolute worktree path> ...`, "
        "and do not chain `cd` before it."
    )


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


def is_user_checkout(directory: str, git_dir: str | None = None) -> bool | None:
    """Whether git run in `directory` (on `git_dir`, if one is named) acts on a main worktree; None when unknown.

    A main worktree is one whose git dir equals the repo's common dir. A linked
    worktree's git dir is `<common>/worktrees/<name>`. A directory that is not
    in a repo is not one: git itself fails there. A directory that does not
    exist is None: a failed `cd` before git leaves it in the previous directory.
    Any other git failure, or no answer in time, is None: the caller cannot tell, so it refuses.
    """
    if not os.path.isdir(directory):
        return None
    base = ["--git-dir", git_dir] if git_dir else []
    result = _run_git([*base, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir"], directory)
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
    """The script with its comments removed and its command substitutions made plain.

    Quotes are read as the tokenizer reads them. Outside quotes, a `#` at the
    start of a word starts a comment that runs to the end of the line. A backtick
    pair outside single quotes and not escaped becomes `$( ... )`. A `$(` or a
    backtick that is not a substitution (inside single quotes, or escaped) is
    written with a stand-in character, so nothing later reads it as one; _literal
    puts the real text back where a word is itself run as a command (`bash -c`).
    """
    out: list[str] = []
    quote = ""
    in_backtick = False
    word_start = True  # the next character starts a word
    i = 0
    while i < len(script):
        ch, nxt = script[i], script[i + 1 : i + 2]
        step, starts = 1, False
        if quote == "'":
            if ch == "'":
                quote = ""
            if ch == "$" and nxt == "(":
                out.append("$" + _LITERAL_PAREN)
                step = 2
            else:
                out.append(_LITERAL_BACKTICK if ch == "`" else ch)
        elif ch == "\\" and nxt:
            if nxt == "`":
                out.append(_LITERAL_BACKTICK)
            elif nxt == "$" and script[i + 2 : i + 3] == "(":
                out.append("$" + _LITERAL_PAREN)
                step = 3
            else:
                out.append(ch + nxt)
            step = max(step, 2)
        elif ch == "`":
            out.append(")" if in_backtick else "$(")
            in_backtick, starts = not in_backtick, True
        elif quote == '"':
            if ch == '"':
                quote = ""
            out.append(ch)
        elif ch in "'\"":
            quote = ch
            out.append(ch)
        elif ch == "#" and word_start:
            end = script.find("\n", i)
            step = (len(script) if end == -1 else end) - i
            starts = True
        else:
            out.append(ch)
            starts = ch in _WORD_START
        word_start = starts
        i += step
    return "".join(out)


def _literal(word: str) -> str:
    """A word as the shell passed it on: the stand-ins of _prepare back to `(` and a backtick."""
    return word.replace(_LITERAL_PAREN, "(").replace(_LITERAL_BACKTICK, "`")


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
    script = _prepare(script)
    try:
        tokens = _tokens(script)
    except ValueError:  # an unbalanced quote: judge the plain text instead
        _scan_raw(script, cwd, rules, writes)
        return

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
                writes(_literal(token), scopes[-1])
            continue
        for body in _inner_substitutions(token):
            scan(body, scopes[-1], depth + 1, rules, writes)
        segment.append(token)
    flush()


def _scan_raw(script: str, cwd: str | None, rules: str = AGENT, writes: Writes | None = None) -> None:
    """Judge text the tokenizer cannot read. A checkout or switch passes only when it plainly acts in `cwd`."""
    elsewhere = cwd is None or _RAW_ELSEWHERE.search(script) is not None
    if writes is not None:
        where = None if elsewhere else cwd
        for match in _RAW_REDIRECT.finditer(script):
            path = match.group(2).strip("'\"")
            if not (match.group(1) == ">&" and (path.isdigit() or path == "-")):
                writes(path, where)
        for match in _RAW_TEE.finditer(script):
            for word in match.group(1).split():
                if not word.startswith("-"):
                    writes(word.strip("'\""), where)
    if rules == PLAN:
        for match in _RAW_PLAN.finditer(script):
            _plan_git(match.group(1), match.group(2).split())
        return
    if rules != AGENT:
        return
    if _RAW_PUSH.search(script):
        raise Refusal(_PUSH)
    if _RAW_REMOVE.search(script):
        raise Refusal(_REMOVE)

    def where_raw() -> tuple[str | None, bool | None]:
        return (None, None) if elsewhere else (cwd, is_user_checkout(cwd))

    if _RAW_SWITCH.search(script):
        _agent_git("checkout", [], where_raw)
    for match in _RAW_AGENT.finditer(script):
        _agent_git(match.group(1), match.group(2).split(), where_raw)


def _segment(words: list[str], cwd: str | None, depth: int, rules: str = AGENT, writes: Writes | None = None) -> str | None:
    """Judge one simple command. Returns the directory the next command runs in."""
    git_dir = work_tree = None

    def assignment(word: str) -> None:
        nonlocal git_dir, work_tree
        name, _, value = word.partition("=")
        if name == "GIT_DIR":
            git_dir = value
        elif name == "GIT_WORK_TREE":
            work_tree = value

    i = 0
    while i < len(words):
        word = words[i]
        wrapper = os.path.basename(word)
        if _ASSIGNMENT.match(word):
            assignment(word)
            i += 1
        elif word in _KEYWORDS:
            i += 1
        elif wrapper in _WRAPPERS:
            takes_value = _WRAPPERS[wrapper]
            i += 1
            while i < len(words):
                option = words[i]
                if option in takes_value:
                    i += 2
                elif option.startswith("-") or _DURATION.fullmatch(option):
                    i += 1
                elif _ASSIGNMENT.match(option):
                    assignment(option)
                    i += 1
                else:
                    break
        else:
            break
    if i >= len(words):
        return cwd
    program, args = os.path.basename(words[i]), words[i + 1 :]

    for at, arg in enumerate(args):  # find ... -exec <command> ... ;
        if arg in _EXEC_FLAGS:
            end = next((k for k in range(at + 1, len(args)) if args[k] in (";", "+")), len(args))
            _segment(args[at + 1 : end], cwd, depth, rules, writes)

    if program == "git":
        _git(args, cwd, git_dir, work_tree, depth, rules, writes)
    elif program == "tee":
        if writes is not None:
            files = False  # after `--`, every word is a file
            for arg in args:
                if files or arg == "-" or not arg.startswith("-"):
                    writes(_literal(arg), cwd)
                files = files or arg == "--"
    elif program in _SHELLS:
        for at, arg in enumerate(args):
            if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:] and at + 1 < len(args):
                scan(_literal(args[at + 1]), cwd, depth + 1, rules, writes)
                break
    elif program == "eval":
        scan(_literal(" ".join(args)), cwd, depth + 1, rules, writes)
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
    args: list[str],
    cwd: str | None,
    git_dir: str | None,
    work_tree: str | None,
    depth: int,
    rules: str = AGENT,
    writes: Writes | None = None,
) -> None:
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
                aliases[name[len("alias.") :].lower()] = _literal(alias)
            i += 2
        elif arg == "--git-dir":
            git_dir = value
            i += 2
        elif arg.startswith("--git-dir="):
            git_dir = arg.partition("=")[2]
            i += 1
        elif arg == "--work-tree":
            work_tree = value
            i += 2
        elif arg.startswith("--work-tree="):
            work_tree = arg.partition("=")[2]
            i += 1
        elif arg in _GIT_VALUE_OPTIONS:
            i += 2
        elif arg.startswith("-"):
            i += 1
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
        return
    if rules != AGENT:
        return

    def where() -> tuple[str | None, bool | None]:
        """The directory git acts in and whether it is the user's checkout (None: unknown)."""
        acts_in = directory
        if work_tree is not None:
            acts_in = _resolve(acts_in, work_tree)
        explicit_git_dir = None
        if git_dir is not None:
            explicit_git_dir = _resolve(acts_in, git_dir)
            if explicit_git_dir is None:
                acts_in = None
        return acts_in, None if acts_in is None else is_user_checkout(acts_in, explicit_git_dir)

    _agent_git(sub, rest, where)


# ---------------------------------------------------------------------------
# The agent rules for one git subcommand

_FORCE_BRANCH_LETTERS = "fDMC"  # -f force, -D delete --force, -M move --force, -C copy --force
_DISCARDS = {"reset": "`git reset --hard`", "restore": "`git restore`", "clean": "`git clean -f`"}


def _options(words: list[str], value_letters: str = "") -> tuple[list[str], str]:
    """The long option names and the short option letters before `--`. A letter in `value_letters` takes the rest of
    its word, or the next word, as its value, so the value's letters are not read as options (`-uorigin/feat`)."""
    longs: list[str] = []
    letters = ""
    skip = False
    for word in words:
        if skip:
            skip = False
        elif word == "--":
            break
        elif word.startswith("--"):
            longs.append(word.partition("=")[0])
        elif word.startswith("-") and len(word) > 1:
            for at, letter in enumerate(word[1:]):
                letters += letter
                if letter in value_letters:
                    skip = at == len(word) - 2  # the value is the next word
                    break
    return longs, letters


def _forces_branch(words: list[str]) -> bool:
    """Whether `git branch <words>` forces: `-f`/`--force`, `-D`, `-M`, `-C` (alone or in a letter group)."""
    longs, letters = _options(words, value_letters="u")
    return any(_long(name, ("--force",)) for name in longs) or any(letter in _FORCE_BRANCH_LETTERS for letter in letters)


def _discards(sub: str, words: list[str]) -> bool:
    """Whether `git reset --hard`, `git restore` (other than `--staged` alone) or `git clean -f` drops tree changes."""
    if sub == "reset":
        longs, _ = _options(words)
        return any(_long(name, ("--hard",)) for name in longs)
    if sub == "restore":
        longs, letters = _options(words, value_letters="s")
        staged = "S" in letters or any(_long(name, ("--staged",)) for name in longs)
        worktree = "W" in letters or any(_long(name, ("--worktree",)) for name in longs)
        return worktree or not staged
    if sub == "clean":
        longs, letters = _options(words, value_letters="e")
        return "f" in letters or any(_long(name, ("--force",)) for name in longs)
    return False


def _agent_git(sub: str, rest: list[str], where: Callable[[], "tuple[str | None, bool | None]"]) -> None:
    """The agent rule set for one resolved subcommand. `where()` gives the directory git acts in and whether it is the
    user's checkout (None when the hook cannot tell); it runs git, so it is called only for a command that needs it."""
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
        directory, mine = where()
        if mine is not False:
            raise Refusal(_checkout(directory, known=mine is not None, what=_DISCARDS.get(sub, _SWITCHES)))


# ---------------------------------------------------------------------------
# The plan gate: no branch, no worktree

_BRANCH_CHANGE = (
    "--delete", "--move", "--copy", "--force", "--set-upstream-to", "--set-upstream", "--unset-upstream",
    "--edit-description", "--track", "--no-track", "--create-reflog",
)
_BRANCH_LIST = ("--list", "--show-current", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at")
# Long options that take the next word as their value when it is not attached with `=`.
_BRANCH_VALUE = ("--sort", "--format", "--contains", "--no-contains", "--merged", "--no-merged", "--points-at")
_BRANCH_CHANGE_LETTERS = "dDmMcCfut"  # -d -D delete, -m -M move, -c -C copy, -f force, -u upstream, -t track
_CREATE = {  # option letters and long options that make `git checkout` / `git switch` create a branch
    "checkout": ("bBt", ("--orphan", "--track"), ()),
    "switch": ("cCt", ("--create", "--force-create", "--orphan", "--track"), ("--force",)),
}


def _long(name: str, options: tuple[str, ...], not_prefixes: tuple[str, ...] = ()) -> bool:
    """Whether a long option is one of `options`: git takes any unambiguous prefix (`--delet`), so a prefix counts."""
    if name in options:
        return True
    return len(name) > 3 and name not in not_prefixes and any(option.startswith(name) for option in options)


def _branch_changes(words: list[str]) -> bool:
    """Whether `git branch <words>` creates, copies, renames, deletes or retargets a branch. Listing does not."""
    positional = listing = skip = False
    for at, word in enumerate(words):
        if skip:
            skip = False
        elif word == "--":
            positional = positional or at + 1 < len(words)
            break
        elif word.startswith("--"):
            name = word.partition("=")[0]
            if _long(name, _BRANCH_CHANGE):
                return True
            listing = listing or _long(name, _BRANCH_LIST)
            skip = "=" not in word and _long(name, _BRANCH_VALUE)
        elif word.startswith("-") and len(word) > 1:
            if any(letter in _BRANCH_CHANGE_LETTERS for letter in word[1:]):
                return True
            listing = listing or "l" in word[1:]
        else:
            positional = True
    return positional and not listing


def _creates_branch(sub: str, words: list[str]) -> bool:
    """Whether `git checkout` or `git switch <words>` creates a branch (-b, -c, --orphan, --track, ...)."""
    letters, options, not_prefixes = _CREATE[sub]
    for word in words:
        if word == "--":
            break
        if word.startswith("--"):
            if _long(word.partition("=")[0], options, not_prefixes):
                return True
        elif word.startswith("-") and any(letter in letters for letter in word[1:]):
            return True
    return False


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
# The story-lead's edits


def context_name(trees: list[str]) -> str:
    """`context`, else `docs`, whichever holds `.ai-native.yml` or `INDEX.md` in some worktree; `context` if neither."""
    for folder in CONTEXT_FOLDERS:
        for tree in trees:
            base = os.path.join(tree, folder)
            if os.path.isfile(os.path.join(base, ".ai-native.yml")) or os.path.isfile(os.path.join(base, "INDEX.md")):
                return folder
    return CONTEXT_FOLDERS[0]


def check_edit(tool_input: dict, cwd: str, who: str = "the story-lead", trees: list[str] | None = None) -> None:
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


def find_marker(session: object, kind: str, trees: list[str]) -> str | None:
    """The path of `.runs/.markers/<session>.<kind>` in the first checkout that has it, else None. A session id that is
    not a plain id has none."""
    if not isinstance(session, str) or not _SESSION_ID.fullmatch(session):
        return None
    paths = (os.path.join(tree, *MARKER_DIR, f"{session}.{kind}") for tree in trees)
    return next((path for path in paths if os.path.isfile(path)), None)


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
    if not kinds:
        return
    try:
        trees = session_trees(cwd)
        markers = [(kind, find_marker(data.get("session_id"), kind, trees)) for kind in kinds]
    except Exception:  # no decision: a failure to look for a marker never blocks a session that has none
        return
    lead = "a session that leads a run (`/10x:program run`, `/10x:implement`)"
    for kind, marker in markers:
        if marker is None:
            continue
        try:
            if kind == LEAD and tool in EDIT_TOOLS:
                check_edit(tool_input, cwd, lead, trees)
            elif kind == LEAD:
                scan(command, cwd, rules=LEAD, writes=write_guard(cwd, lead, trees))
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
    if tool == "Bash":
        command = tool_input.get("command")
        if isinstance(command, str):
            scan(command, cwd, writes=write_guard(cwd, "the story-lead") if agent == EDIT_GUARDED_AGENT else None)
    elif tool in EDIT_TOOLS and agent == EDIT_GUARDED_AGENT:
        check_edit(tool_input, cwd)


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
