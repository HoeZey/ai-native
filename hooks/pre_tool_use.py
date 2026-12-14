#!/usr/bin/env python3
"""PreToolUse hook: guardrails for the plugin's agents (Q4, Q12).

Plugin agents ignore `hooks` and `permissionMode` in their frontmatter, so the
guardrails live here, in the plugin's own hook config. The rules key on the
hook input's `agent_type`: `10x:<agent>` for a plugin agent's call, absent for
the main session. These rules never refuse the main session.

For every plugin agent (`10x:*`), a Bash call is refused when it runs
  - `git push`;
  - `git worktree remove`;
  - `git checkout` or `git switch` that acts in the user's checkout.
`git status`, `git log` and every other git command pass.

For the story-lead subagent (`10x:story-lead`), Edit, Write, MultiEdit and
NotebookEdit are refused unless the file is under `.runs/` or the context root.
The builder and the remediator are unaffected.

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
line (`mkdir d && git -C d checkout x`) is refused as well: run it as its own call. A line the
tokenizer cannot read (an unbalanced quote) runs a checkout or switch only
when nothing on it can move where git acts. Shell comments are dropped first;
a `$(` or backtick inside single quotes, or escaped, is text, not a command.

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
  - File writes through Bash are not policed (`echo x > file`, `sed -i`,
    `tee`, `python -c`). The story-lead's role text is the rule there.
  - Commands are read from their text. A command built at run time (variables,
    a script that calls git, `printf 'git push' | sh`,
    `python -c "subprocess.run(['git', 'push'])"`) is not seen. A git alias is
    followed when it is in git's config when the call is made, so one defined
    and used in the same command line (`git config alias.p push && git p`) is not.
  - Only the three git rules above. `git reset --hard`, `git restore`,
    `git branch -f` or `git worktree prune` in the user's checkout pass.

Input the hook cannot read is not a decision (exit 0, no output). A bug in the
hook while judging a plugin agent's call is a refusal, so the failure shows
instead of silently opening the guardrail.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time

PLUGIN = "10x"
# Agent names these rules mention (the first is the story-lead). scripts/check-hooks.py reads this
# literal and requires an agents/<name>.md for each, so a renamed agent cannot silently lose its rule.
RULE_AGENTS = ("story-lead",)
EDIT_GUARDED_AGENT = f"{PLUGIN}:{RULE_AGENTS[0]}"
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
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


class Refusal(Exception):
    """A tool call the guardrails refuse; the message is the reason Claude is shown."""


def _checkout(where: str | None, known: bool = True) -> str:
    if where is None:
        named = "a directory this command does not name statically, or a `cd` target that does not exist"
    elif not os.path.isdir(where):
        named = f"{where}, which does not exist, so the hook cannot tell where git would act"
    elif known:
        named = f"the user's checkout ({where})"
    else:
        named = f"{where}, and git could not say in time whether that is the user's checkout"
    return (
        f"`git checkout` and `git switch` would act in {named}. Plugin agents never switch the user's checkout. "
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


def scan(script: str, cwd: str | None, depth: int = 0) -> None:
    """Raise Refusal when the shell text runs a refused command. `cwd` None means unknown."""
    if depth > MAX_DEPTH:
        return
    script = script.replace("\\\n", "")
    script, shell_bodies = _split_heredocs(script)
    for body in shell_bodies:
        scan(body, cwd, depth + 1)
    script = _prepare(script)
    try:
        tokens = _tokens(script)
    except ValueError:  # an unbalanced quote: judge the plain text instead
        _scan_raw(script, cwd)
        return

    scopes = [cwd]  # the directory each parenthesis level runs in
    segment: list[str] = []
    skip_next = False

    def flush() -> None:
        nonlocal segment
        if segment:
            scopes[-1] = _segment(segment, scopes[-1], depth)
        segment = []

    for token in tokens:
        if all(ch in _PUNCTUATION for ch in token):
            redirect = False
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
            continue
        if skip_next:
            skip_next = False
            continue
        for body in _inner_substitutions(token):
            scan(body, scopes[-1], depth + 1)
        segment.append(token)
    flush()


def _scan_raw(script: str, cwd: str | None) -> None:
    """Judge text the tokenizer cannot read. A checkout or switch passes only when it plainly acts in `cwd`."""
    if _RAW_PUSH.search(script):
        raise Refusal(_PUSH)
    if _RAW_REMOVE.search(script):
        raise Refusal(_REMOVE)
    if _RAW_SWITCH.search(script):
        if cwd is None or _RAW_ELSEWHERE.search(script):
            raise Refusal(_checkout(None))
        mine = is_user_checkout(cwd)
        if mine is not False:
            raise Refusal(_checkout(cwd, known=mine is not None))


def _segment(words: list[str], cwd: str | None, depth: int) -> str | None:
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
            _segment(args[at + 1 : end], cwd, depth)

    if program == "git":
        _git(args, cwd, git_dir, work_tree, depth)
    elif program in _SHELLS:
        for at, arg in enumerate(args):
            if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:] and at + 1 < len(args):
                scan(_literal(args[at + 1]), cwd, depth + 1)
                break
    elif program == "eval":
        scan(_literal(" ".join(args)), cwd, depth + 1)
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


def _git(args: list[str], cwd: str | None, git_dir: str | None, work_tree: str | None, depth: int) -> None:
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
            scan(alias[1:] + " " + " ".join(shlex.quote(a) for a in rest), directory, depth + 1)
            return
        words = alias.split()
        if not words:
            break
        sub, rest = words[0], words[1:] + rest

    if sub == "push":
        raise Refusal(_PUSH)
    if sub == "worktree":
        if next((a for a in rest if not a.startswith("-")), None) == "remove":
            raise Refusal(_REMOVE)
    elif sub in ("checkout", "switch"):
        if work_tree is not None:
            directory = _resolve(directory, work_tree)
        explicit_git_dir = None
        if git_dir is not None:
            explicit_git_dir = _resolve(directory, git_dir)
            if explicit_git_dir is None:
                directory = None
        mine = None if directory is None else is_user_checkout(directory, explicit_git_dir)
        if mine is not False:
            raise Refusal(_checkout(directory, known=mine is not None))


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


def check_edit(tool_input: dict, cwd: str) -> None:
    path = next((tool_input[k] for k in PATH_KEYS if tool_input.get(k)), None)
    if not isinstance(path, str):
        raise Refusal("the story-lead may edit only under `.runs/` and the context root, and this call names no file.")
    target = os.path.realpath(os.path.join(cwd, os.path.expanduser(path)))
    trees = worktrees(cwd)
    folder = context_name(trees)
    roots = [os.path.realpath(os.path.join(tree, name)) for tree in trees for name in (".runs", folder)]
    if any(target == root or target.startswith(root + os.sep) for root in roots):
        return
    raise Refusal(
        f"the story-lead does not edit {target}. It writes only under `.runs/` and the context root "
        f"({roots[0]} and {roots[1]}, and the same folders in the repo's other worktrees). "
        "Product code and tests are the builder's and the remediator's: launch one of them."
    )


# ---------------------------------------------------------------------------


def judge(data: dict) -> None:
    agent = data.get("agent_type")
    if not isinstance(agent, str) or not agent.startswith(PLUGIN + ":"):
        return
    tool, tool_input = data.get("tool_name"), data.get("tool_input")
    if not isinstance(tool_input, dict):
        return
    cwd = data.get("cwd") if isinstance(data.get("cwd"), str) and data.get("cwd") else os.getcwd()
    if tool == "Bash":
        command = tool_input.get("command")
        if isinstance(command, str):
            scan(command, cwd)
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
