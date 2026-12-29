#!/usr/bin/env python3
"""Tests for skills/close-merged/scripts/merged.py, run as the skill runs it, in temporary git repos.

Run: python3 scripts/test_close_merged.py
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "close-merged" / "scripts" / "merged.py"


class Project:
    """A repo on `main` with a context root. `feature/x` is a second base."""

    def __init__(self, tmp: str) -> None:
        self.path = pathlib.Path(tmp).resolve() / "app"
        self.path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("context/INDEX.md", "---\nlayout: features\n---\n")
        self.write("context/.ai-native.yml", '{\n  "default_branch": "main"\n}\n')
        self.write(".git/info/exclude", ".runs/\ncontext/\n")  # a work clone, so ticket edits stay out of the commits
        self.write("app.txt", "".join(f"line {n}\n" for n in range(20)))
        self.commit("seed")
        self.git("branch", "feature/x")

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        done = subprocess.run(["git", "-C", str(self.path), *identity, *args], check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def write(self, name: str, text: str) -> None:
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def ticket(self, key: str, status: str, base: str = "", feature: str = "x") -> None:
        folder = "done" if status == "done" else "tickets"
        line = f"base: {base}\n" if base else ""
        self.write(f"context/features/{feature}/{folder}/{key}/INDEX.md", f"---\nkey: {key}\nstatus: {status}\n{line}---\n")

    def close(self, key: str, feature: str = "x") -> None:
        (self.path / f"context/features/{feature}/tickets/{key}/INDEX.md").unlink()
        self.ticket(key, "done", feature=feature)

    def branch(self, name: str, start: str, *files: str) -> str:
        """A branch with one commit per file; back on main after it."""
        self.git("checkout", "-q", "-b", name, start)
        sha = self.git("rev-parse", "HEAD")
        for file in files:
            self.write(file, f"{name}\n")
            sha = self.commit(f"{name}: {file}")
        self.git("checkout", "-q", "main")
        return sha

    def merge(self, branch: str, into: str, squash: bool = False) -> None:
        self.git("checkout", "-q", into)
        if squash:
            self.git("merge", "-q", "--squash", branch)
            self.commit("squash")
        else:
            self.git("merge", "-q", "--no-ff", "-m", "merge", branch)
        self.git("checkout", "-q", "main")

    def program(self, status: str = "COMPLETE", worktree: str = "removed") -> None:
        """A run for feature x: X-1 and X-2 integrated by squash, X-3 parked. Its delivery base is feature/x."""
        base = self.git("rev-parse", "feature/x")
        heads = {key: self.branch(f"story/x/{key}", "feature/x", f"{key}.txt") for key in ("X-1", "X-2", "X-3")}
        self.git("branch", "program/x", "feature/x")
        for key in ("X-1", "X-2"):
            self.merge(f"story/x/{key}", "program/x", squash=True)
        rows = [f"| {k} | {s} | 1 | {heads[k]} | removed |" for k, s in (("X-1", "integrated"), ("X-2", "integrated"), ("X-3", "parked"))]
        self.write(
            ".runs/2026-01-01-x/scoreboard.md",
            f"# Scoreboard\n\n```text\nstatus: {status}\nprogram_branch: program/x\nprogram_head: {self.git('rev-parse', 'program/x')}\n"
            f"program_worktree: {worktree}\ndelivery_base: feature/x@{base}\n```\n\n## Stories\n\n"
            "| id | status | wave | head | worktree |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n## Waves\n",
        )

    def run(self, *args: str, cwd: pathlib.Path | None = None) -> str:
        done = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd or self.path, capture_output=True, text=True)
        assert done.returncode == 0, f"exit {done.returncode}: {done.stdout}{done.stderr}"
        return done.stdout

    def branches(self) -> set:
        return set(self.git("for-each-ref", "--format=%(refname:short)", "refs/heads").split())


def lines(output: str, kind: str) -> list:
    """The names on the report lines of one kind."""
    return [line.split()[1] for line in output.splitlines() if line.startswith(f"{kind} ")]


def test_a_story_closes_when_it_reaches_its_own_base(p: Project) -> None:
    p.ticket("A-1", "in_review", base="feature/x")
    p.branch("story/A-1", "feature/x", "a.txt")
    assert lines(p.run(), "check") == ["A-1"] and not lines(p.run(), "close")
    p.merge("story/A-1", "feature/x")
    out = p.run()
    assert lines(out, "close") == ["A-1"] and "story/A-1 is in feature/x" in out, out


def test_without_a_base_the_default_branch_decides(p: Project) -> None:
    p.ticket("A-1", "in_review")
    p.branch("story/A-1", "main", "a.txt")
    p.merge("story/A-1", "feature/x")
    assert lines(p.run(), "check") == ["A-1"]
    p.merge("story/A-1", "main")
    assert lines(p.run(), "close") == ["A-1"]


def test_a_base_deleted_after_its_own_merge_falls_back_to_the_default_branch(p: Project) -> None:
    p.ticket("A-1", "in_review", base="feature/x")
    p.branch("story/A-1", "feature/x", "a.txt")
    p.merge("story/A-1", "feature/x")
    p.merge("feature/x", "main")
    p.git("branch", "-D", "feature/x")
    assert "story/A-1 is in main" in p.run()


def test_a_squash_merge_counts_and_later_commits_do_not_hide_it(p: Project) -> None:
    p.ticket("A-1", "in_review")
    p.branch("story/A-1", "main", "a.txt", "b.txt")
    p.merge("story/A-1", "main", squash=True)
    p.write("app.txt", "changed later\n")
    p.commit("later")
    assert lines(p.run(), "close") == ["A-1"]


def test_a_partly_merged_story_stays_open(p: Project) -> None:
    p.ticket("A-1", "in_review")
    p.branch("story/A-1", "main", "a.txt")
    p.merge("story/A-1", "main", squash=True)
    p.git("checkout", "-q", "story/A-1")
    p.write("b.txt", "more\n")
    p.commit("more")
    p.git("checkout", "-q", "main")
    assert lines(p.run(), "check") == ["A-1"]


def test_a_story_not_in_review_never_closes_on_its_branch(p: Project) -> None:
    """A new story branch has no commits yet, so it is trivially in its base."""
    p.ticket("A-1", "doing")
    p.git("branch", "story/A-1", "main")
    assert p.run().startswith("nothing merged")


def test_a_merge_seen_only_on_origin_counts(p: Project) -> None:
    p.ticket("A-1", "in_review")
    p.branch("story/A-1", "main", "a.txt")
    p.git("clone", "-q", "--bare", str(p.path), str(p.path.parent / "origin.git"))
    p.git("remote", "add", "origin", str(p.path.parent / "origin.git"))
    sha = p.git("rev-parse", "main")
    p.merge("story/A-1", "main")
    p.git("push", "-q", "origin", "main")
    p.git("update-ref", "-d", "refs/remotes/origin/main")
    p.git("reset", "-q", "--hard", sha)
    assert lines(p.run(), "check") == ["A-1"], "nothing fetched yet"
    assert "story/A-1 is in origin/main" in p.run("--fetch")


def test_a_program_closes_its_integrated_stories_and_no_other(p: Project) -> None:
    p.ticket("X-1", "in_review")
    p.ticket("X-2", "todo")  # a run writes in_review only when its manifest allows it
    p.ticket("X-3", "in_review")
    p.program()
    assert lines(p.run(), "close") == [], "the program has not merged"
    p.merge("program/x", "feature/x", squash=True)
    out = p.run()
    assert lines(out, "close") == ["X-1", "X-2"] and lines(out, "check") == ["X-3"], out
    assert "integrated in program/x, which is in feature/x" in out, out


def test_a_program_named_differently_from_its_feature_folder_still_matches(p: Project) -> None:
    p.ticket("X-1", "in_review", feature="other-name")
    p.program()
    p.merge("program/x", "feature/x")
    assert lines(p.run(), "close") == ["X-1"]
    p.ticket("X-1", "in_review", feature="third")
    assert lines(p.run(), "close") == [], "two tickets share the key, and neither feature is the program's"


def test_clean_waits_for_the_close_then_removes_the_program(p: Project) -> None:
    for key in ("X-1", "X-2"):
        p.ticket(key, "in_review")
    p.ticket("X-3", "todo")
    p.program()
    p.merge("program/x", "feature/x")
    before = p.branches()
    assert p.run("--clean").strip() == "nothing to remove" and p.branches() == before
    p.close("X-1")
    p.close("X-2")
    assert lines(p.run(), "leftover") == ["story/x/X-1", "story/x/X-2", "program/x"]
    sha = p.git("rev-parse", "story/x/X-1")
    out = p.run("--clean")
    assert f"removed story/x/X-1 | was {sha}" in out, out
    assert p.branches() == {"main", "feature/x", "story/x/X-3"}, "the parked story keeps its branch"
    assert (p.path / ".runs/2026-01-01-x/scoreboard.md").is_file()


def test_a_run_that_can_resume_keeps_its_branches(p: Project) -> None:
    p.ticket("X-1", "done")
    p.ticket("X-2", "done")
    p.program(status="STOPPED")
    p.merge("program/x", "feature/x")
    before = p.branches()
    p.run("--clean")
    assert p.branches() == before


def test_a_branch_with_unmerged_commits_is_kept(p: Project) -> None:
    p.ticket("A-1", "done")
    p.branch("story/A-1", "main", "a.txt")
    out = p.run()
    assert lines(out, "kept") == ["story/A-1"] and not lines(out, "leftover"), out
    p.run("--clean")
    assert "story/A-1" in p.branches()


def test_program_work_after_the_recorded_head_keeps_the_branch(p: Project) -> None:
    p.ticket("X-1", "done")
    p.ticket("X-2", "done")
    p.program()
    p.merge("program/x", "feature/x")
    p.git("checkout", "-q", "program/x")
    p.write("late.txt", "late\n")
    p.commit("late")
    p.git("checkout", "-q", "main")
    p.run("--clean")
    assert "program/x" in p.branches() and "story/x/X-1" not in p.branches()


def test_worktrees_go_only_when_a_run_made_them_and_they_are_clean(p: Project) -> None:
    runs = pathlib.Path(f"{p.path}.worktrees") / "2026-01-01-A"
    places = {"A-1": runs / "A-1", "A-2": runs / "A-2", "A-3": p.path.parent / "mine"}
    for key, place in places.items():
        p.ticket(key, "done")
        p.branch(f"story/{key}", "main", f"{key}.txt")
        p.merge(f"story/{key}", "main")
        p.git("worktree", "add", "-q", str(place), f"story/{key}")
    (places["A-2"] / "notes.txt").write_text("not committed\n")
    out = p.run()
    assert lines(out, "leftover") == ["story/A-1"] and lines(out, "kept") == ["story/A-2", "story/A-3"], out
    p.run("--clean")
    assert not places["A-1"].exists() and (places["A-2"] / "notes.txt").is_file() and places["A-3"].is_dir()
    (places["A-2"] / "notes.txt").unlink()
    p.run("--clean")
    assert not runs.exists(), "the run's empty worktree folder goes too"


def test_a_linked_worktree_judges_nothing(p: Project) -> None:
    p.ticket("A-1", "done")
    p.branch("story/A-1", "main", "a.txt")
    p.merge("story/A-1", "main")
    linked = p.path.parent / "linked"
    p.git("worktree", "add", "-q", str(linked), "-b", "other")
    (linked / "context").mkdir()
    (linked / "context" / "INDEX.md").write_text("---\nlayout: features\n---\n")
    assert "nothing judged" in p.run("--clean", cwd=linked)
    assert "story/A-1" in p.branches()


def test_a_scoreboard_value_is_never_a_git_option(p: Project) -> None:
    p.ticket("X-1", "in_review")
    p.program()
    board = p.path / ".runs/2026-01-01-x/scoreboard.md"
    text = board.read_text().replace("program_branch: program/x", "program_branch: --all")
    board.write_text("\n".join("program_head: --help" if line.startswith("program_head:") else line for line in text.splitlines()))
    assert lines(p.run(), "close") == []


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            with tempfile.TemporaryDirectory() as tmp:
                test(Project(tmp))
            print(f"ok {name}")
    print("ok")
