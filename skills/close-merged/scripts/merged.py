#!/usr/bin/env python3
"""Find the tickets whose work has merged, and what that work left behind.

  merged.py [--fetch]   report, one line per item, and change nothing
  merged.py --clean     remove the leftovers the report lists

Run it from the user checkout. In a linked worktree it reports nothing: ticket
status is moved in the user checkout, where the run records are. The SessionStart
hook imports `find` and prints the short form. Standard library only, and Python
3.9, because the hook runs on the system python3.

A ticket's targets are its base branch (`base:` in its front matter, or the
delivery base of the program run that integrated it) and `default_branch`. The
base may be gone after its own merge, so either one counts, local or on origin.

Work is in a target when its head is an ancestor of the target, or when merging
that head into the target changes no file. The second check finds a squash or a
rebase merge. It misses one when the target has since changed the same lines, so
a miss is "not found", never "not merged".
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

SHA = re.compile(r"[0-9a-f]{7,40}")
KEY = re.compile(r"[A-Za-z0-9][\w.-]*")
OPEN = {"todo", "doing", "in_review"}


class Ticket(NamedTuple):
    key: str
    feature: str  # empty outside `layout: features`
    status: str
    base: str
    path: Path


class Row(NamedTuple):
    key: str
    status: str
    head: str
    worktree: str


class Run(NamedTuple):
    run_id: str
    status: str
    program_branch: str
    program_head: str
    program_worktree: str
    base: str
    base_sha: str
    rows: List[Row]

    @property
    def feature(self) -> str:
        return self.program_branch.rpartition("/")[2]


class Close(NamedTuple):
    ticket: Ticket
    evidence: str


class Leftover(NamedTuple):
    branch: str
    sha: str
    worktree: str  # empty when the branch has none
    evidence: str


class Kept(NamedTuple):
    branch: str
    sha: str
    reason: str


class Found(NamedTuple):
    close: List[Close]
    check: List[Tuple[Ticket, List[str]]]  # in_review, and no evidence in git
    leftovers: List[Leftover]
    kept: List[Kept]


class Git:
    """Git in one repo, without a shell. `budget` is the seconds all calls together may take."""

    def __init__(self, repo: Path, budget: float = 300) -> None:
        self.repo = repo
        self.deadline = time.monotonic() + budget

    def run(self, *args: str) -> subprocess.CompletedProcess:
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("git took too long")
        return subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True, timeout=left)

    def out(self, *args: str) -> str:
        result = self.run(*args)
        return result.stdout.strip() if result.returncode == 0 else ""


# Reading the records


def front_matter(path: Path) -> Dict[str, str]:
    lines = path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff").splitlines()
    data: Dict[str, str] = {}
    if not lines or lines[0].strip() != "---":
        return data
    for line in lines[1:]:
        if line.strip() in ("---", "..."):
            return data
        m = re.match(r"(\w+):\s*(.*)$", line)
        if m:
            data[m.group(1)] = re.sub(r"\s+#.*$", "", m.group(2)).strip().strip("\"'")
    return {}


def default_branch(root: Path) -> str:
    config = root / ".ai-native.yml"  # YAML, or the JSON that init writes
    if not config.is_file():
        return ""
    m = re.search(r"(?:^|[{,])\s*\"?default_branch\"?\s*:\s*[\"']?([^\"',\s#]+)", config.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else ""


def read_tickets(root: Path) -> List[Ticket]:
    found = []
    for pattern in (
        "features/*/tickets/*/INDEX.md",
        "features/*/done/*/INDEX.md",
        "planning/tickets/*/INDEX.md",
        "planning/tickets/*.md",
    ):
        for path in sorted(root.glob(pattern)):
            data = front_matter(path)
            key = path.parent.name if path.name == "INDEX.md" else path.stem
            if "status" in data and KEY.fullmatch(key):
                feature = path.parts[-4] if pattern.startswith("features/") else ""
                found.append(Ticket(key, feature, data["status"], data.get("base", ""), path))
    return found


def read_run(scoreboard: Path) -> Run:
    head: Dict[str, str] = {}
    rows: List[Row] = []
    columns: List[str] = []
    section = ""
    for line in scoreboard.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            section, columns = line[3:].strip(), []
        elif not section:
            m = re.match(r"(\w+):\s*(.*)$", line)
            if m:
                head.setdefault(m.group(1), m.group(2).strip())
        elif section == "Stories" and line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if not columns:
                columns = cells
            elif not set(cells[0]) <= set("-: "):
                row = dict(zip(columns, cells))
                rows.append(Row(row.get("id", ""), row.get("status", ""), row.get("head", ""), row.get("worktree", "")))
    base, _, base_sha = head.get("delivery_base", "").rpartition("@")
    return Run(
        scoreboard.parent.name,
        head.get("status", ""),
        head.get("program_branch", ""),
        head.get("program_head", ""),
        head.get("program_worktree", ""),
        base,
        base_sha,
        rows,
    )


# Judging


class Repo:
    def __init__(self, git: Git, root: Path) -> None:
        self.git = git
        self.default = default_branch(root)
        self.tickets = read_tickets(root)
        self.runs = [read_run(p) for p in sorted(git.repo.glob(".runs/*/scoreboard.md"))]
        refs = git.out("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/remotes/origin")
        self.refs = dict(line.split(" ", 1) for line in refs.splitlines())
        self.heads = {ref[len("refs/heads/") :]: sha for ref, sha in self.refs.items() if ref.startswith("refs/heads/")}
        self.worktrees: Dict[str, str] = {}
        path = ""
        for line in git.out("worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                path = line[len("worktree ") :]
            elif line.startswith("branch refs/heads/"):
                self.worktrees[line[len("branch refs/heads/") :]] = path

    def targets(self, *names: str) -> List[str]:
        """The refs that exist for these branch names, in order, local before origin."""
        found: List[str] = []
        for name in names:
            for ref in (f"refs/heads/{name}", f"refs/remotes/origin/{name}"):
                if name and ref in self.refs and ref not in found:
                    found.append(ref)
        return found

    def merged_into(self, sha: str, *names: str) -> str:
        """The short name of the first target that holds the work at `sha`, else empty."""
        if not SHA.fullmatch(sha) or self.git.run("cat-file", "-e", f"{sha}^{{commit}}").returncode:
            return ""
        for ref in self.targets(*names):
            short = ref.split("/", 2)[2]
            if self.git.run("merge-base", "--is-ancestor", sha, ref).returncode == 0:
                return short
            merged = self.git.run("merge-tree", "--write-tree", ref, sha)
            if merged.returncode == 0 and merged.stdout.split()[:1] == [self.git.out("rev-parse", f"{ref}^{{tree}}")]:
                return short
        return ""

    def base_of(self, run: Run) -> str:
        """The branch the program merges into. A second run on the same program branch records that branch as its own
        base, so take the base of the run that started it."""
        for other in self.runs:
            if other.program_branch == run.program_branch and other.base != run.program_branch:
                return other.base
        return ""

    def run_merged_into(self, run: Run) -> str:
        """The target that holds what this run integrated: the head it recorded, or the program branch's head now (a
        squash merge of later commits may hide the recorded one)."""
        for sha in (run.program_head, self.heads.get(run.program_branch, "")):
            target = "" if sha == run.base_sha else self.merged_into(sha, self.base_of(run), self.default)
            if target:
                return target
        return ""

    def integrated(self, key: str, feature: str) -> Optional[Tuple[Run, Row]]:
        """The latest run that integrated this story. The program branch usually names the feature
        (`program/<feature>`). When none does, any run counts, as long as only one ticket has the key."""
        hits = [(run, row) for run in reversed(self.runs) for row in run.rows if (row.key, row.status) == (key, "integrated")]
        named = [hit for hit in hits if hit[0].feature == feature]
        if named or sum(t.key == key for t in self.tickets) > 1:
            hits = named
        return hits[0] if hits else None

    def ticket(self, key: str, feature: str) -> Optional[Ticket]:
        same = [t for t in self.tickets if t.key == key]
        if len(same) > 1:
            same = [t for t in same if t.feature == feature]
        return same[0] if len(same) == 1 else None

    def story_branches(self, ticket: Ticket) -> List[str]:
        """`story/<KEY>` of `/10x:implement`, `story/<feature>/<KEY>` of a program run."""
        names = [f"story/{ticket.key}"]
        if ticket.feature:
            names.append(f"story/{ticket.feature}/{ticket.key}")
        return [name for name in names if name in self.heads]

    def evidence(self, ticket: Ticket) -> str:
        hit = self.integrated(ticket.key, ticket.feature)
        if hit:
            target = self.run_merged_into(hit[0])
            if target:
                return f"integrated in {hit[0].program_branch}, which is in {target}"
        if ticket.status != "in_review":
            return ""  # an unfinished story: its new branch is trivially "in" the branch it started from
        base = ticket.base or (self.base_of(hit[0]) if hit else "")
        for name in self.story_branches(ticket):
            target = self.merged_into(self.heads[name], base, self.default)
            if target:
                return f"{name} is in {target}"
        return ""

    def removable(self, branch: str, evidence: str, recorded: str) -> "Leftover | Kept":
        """A merged branch, with its worktree when a run made that worktree and it is clean."""
        sha, path = self.heads[branch], self.worktrees.get(branch, "")
        if not path:
            return Leftover(branch, sha, "", evidence)
        ours = Path(f"{self.git.repo}.worktrees") in Path(path).parents or path == recorded
        if not ours:
            return Kept(branch, sha, f"checked out at {path}, which no run made")
        status = self.git.run("-C", path, "status", "--porcelain")
        if status.returncode or status.stdout.strip():
            return Kept(branch, sha, f"its worktree has uncommitted files: {path}")
        return Leftover(branch, sha, path, evidence)

    def left_behind(self) -> List["Leftover | Kept"]:
        """The branches of closed tickets and of merged, complete runs. A ticket is closed first: its branch is the evidence."""
        found: List["Leftover | Kept"] = []
        for branch in sorted(self.heads):
            parts = branch.split("/")
            if parts[0] != "story" or len(parts) not in (2, 3):
                continue
            key, feature = parts[-1], parts[1] if len(parts) == 3 else ""
            ticket, hit = self.ticket(key, feature), self.integrated(key, feature) if feature else None
            if (ticket and ticket.status != "done") or not (ticket or hit):
                continue
            if hit and hit[0].status != "COMPLETE":
                continue  # the run can still resume from its branches
            sha, base = self.heads[branch], (ticket.base if ticket else "") or (self.base_of(hit[0]) if hit else "")
            target = self.merged_into(sha, base, self.default)
            evidence = f"it is in {target}" if target else ""
            if not evidence and hit and hit[1].head == sha:
                target = self.run_merged_into(hit[0])
                evidence = f"integrated in {hit[0].program_branch}, which is in {target}" if target else ""
            if evidence:
                found.append(self.removable(branch, evidence, hit[1].worktree if hit else ""))
            else:
                found.append(Kept(branch, sha, "its ticket is done, but this head was not found in the base or the default branch"))
        for run in self.runs:
            branch = run.program_branch
            if run.status != "COMPLETE" or not branch.startswith("program/") or branch not in self.heads:
                continue
            tickets = [self.ticket(row.key, run.feature) for row in run.rows if row.status == "integrated"]
            if any(t and t.status in OPEN for t in tickets) or any(item.branch == branch for item in found):
                continue
            target = self.merged_into(self.heads[branch], self.base_of(run), self.default)
            if target and self.heads[branch] != run.base_sha:
                found.append(self.removable(branch, f"it is in {target}", run.program_worktree))
        return found


def find(start: Path, budget: float = 300) -> Optional[Tuple[Repo, Found]]:
    """What merged in the repo that holds `start`. None outside a user checkout with a context root."""
    top = Git(start, budget).out("rev-parse", "--show-toplevel")
    if not top or not (Path(top) / ".git").is_dir():
        return None  # outside git, or a linked worktree, where `.git` is a file
    roots = [Path(top) / name for name in ("context", "docs") if (Path(top) / name / "INDEX.md").is_file()]
    if not roots:
        return None
    repo = Repo(Git(Path(top), budget), roots[0])
    close, check = [], []
    for ticket in repo.tickets:
        if ticket.status not in OPEN:
            continue
        evidence = repo.evidence(ticket)
        if evidence:
            close.append(Close(ticket, evidence))
        elif ticket.status == "in_review":
            hit = repo.integrated(ticket.key, ticket.feature)
            check.append((ticket, [n for n in (ticket.base or (repo.base_of(hit[0]) if hit else ""), repo.default) if n]))
    left = repo.left_behind()
    return repo, Found(
        close, check, [x for x in left if isinstance(x, Leftover)], [x for x in left if isinstance(x, Kept)]
    )


# Commands


def report(repo: Repo, found: Found) -> None:
    for ticket, evidence in found.close:
        print(f"close {ticket.key} | {ticket.path.relative_to(repo.git.repo)} | {evidence}")
    for ticket, names in found.check:
        where = " or ".join(dict.fromkeys(names)) or "any branch: default_branch is not set"
        print(f"check {ticket.key} | {ticket.path.relative_to(repo.git.repo)} | not found in {where}")
    for item in found.leftovers:
        tree = f" and its worktree {item.worktree}" if item.worktree else ""
        print(f"leftover {item.branch}{tree} | {item.sha} | {item.evidence}")
    for kept in found.kept:
        print(f"kept {kept.branch} | {kept.sha} | {kept.reason}")
    if not any(found):
        print("nothing merged is open, and nothing is left behind")


def clean(repo: Repo, found: Found) -> int:
    """Remove each leftover's worktree and local branch. Never forces a worktree, and never touches a remote."""
    failed = 0
    for item in found.leftovers:
        if item.worktree:
            result = repo.git.run("worktree", "remove", item.worktree)
            if result.returncode:
                print(f"kept {item.branch} | {item.sha} | {result.stderr.strip()}")
                failed += 1
                continue
            folder = Path(item.worktree).parent
            if folder.parent == Path(f"{repo.git.repo}.worktrees") and not any(folder.iterdir()):
                folder.rmdir()
        # -D, because git's own check behind -d does not see a squash merge. The merge was judged above, at this SHA.
        result = repo.git.run("branch", "-D", "--", item.branch)
        if result.returncode:
            print(f"kept {item.branch} | {item.sha} | {result.stderr.strip()}")
            failed += 1
        else:
            print(f"removed {item.branch} | was {item.sha}")
    if not found.leftovers:
        print("nothing to remove")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Find tickets whose work has merged, and what that work left behind.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="fetch origin before judging")
    mode.add_argument("--clean", action="store_true", help="remove the leftovers the report lists")
    args = parser.parse_args()
    here = Path.cwd()
    if args.fetch and Git(here).out("remote", "get-url", "origin"):
        if Git(here).run("fetch", "--quiet", "origin").returncode:
            print("note: the fetch of origin failed; judged against the refs already here")
    result = find(here)
    if result is None:
        print("not a user checkout with a context root; nothing judged")
        return 0
    repo, found = result
    if args.clean:
        return clean(repo, found)
    report(repo, found)
    return 0


if __name__ == "__main__":
    sys.exit(main())
