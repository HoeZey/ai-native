#!/usr/bin/env python3
"""Roundtrip checks for the generator CLI.

Run init (and upgrade) as a subprocess in temporary git repos and assert the
resulting tree. Needs git and ripgrep: set RG=/path/to/rg when `rg` is not on PATH.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INIT_DIR = ROOT / "skills" / "ai-native-init"
INIT = INIT_DIR / "scripts" / "init.py"
UPGRADE = ROOT / "skills" / "ai-native-upgrade" / "scripts" / "upgrade.py"

IMPORT = "@CLAUDE.10x.md"
# Same pattern as the sweep line at the top of context/features/claude-port/inventory.md.
CURSOR_TERMS = re.compile(r"cursor|\.mdc|alwaysApply|Agent mode|Plan mode|IDE|new chat|fresh chat|Task\b")


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)


def git_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    result = run(["git", "init", "-q"], cwd=path)
    assert result.returncode == 0, result.stderr
    return path


def init(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = run([sys.executable, str(INIT), "--target", str(repo), "--slug", "demo", *args])
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def upgrade(repo: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = run([sys.executable, str(UPGRADE), "--target", str(repo)])
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def snapshot(repo: Path) -> dict[str, bytes]:
    """Every file in the repo, plus .git/info/exclude, as path -> bytes."""
    files = {}
    for path in sorted(repo.rglob("*")):
        rel = path.relative_to(repo).as_posix()
        if path.is_file() and (not rel.startswith(".git/") or rel == ".git/info/exclude"):
            files[rel] = path.read_bytes()
    return files


def exclude_lines(repo: Path) -> list[str]:
    return (repo / ".git" / "info" / "exclude").read_text().splitlines()


def is_ignored(repo: Path, rel: str) -> bool:
    return run(["git", "check-ignore", "-q", rel], cwd=repo).returncode == 0


def read_config(repo: Path) -> dict:
    return json.loads((repo / "context" / ".ai-native.yml").read_text())


def ripgrep(repo: Path, pattern: str) -> subprocess.CompletedProcess[str]:
    """A real `rg PATTERN` with no flags and no path, run from the repo."""
    rg = os.environ.get("RG") or shutil.which("rg")
    if not rg or not os.access(rg, os.X_OK):
        raise SystemExit("ripgrep not found: install it (CI: sudo apt-get install -y ripgrep) or set RG=/path/to/rg")
    env = {key: value for key, value in os.environ.items() if key != "RIPGREP_CONFIG_PATH"}
    # A closed stdin keeps rg from searching a pipe instead of the working directory.
    return subprocess.run([rg, pattern], cwd=repo, env=env, stdin=subprocess.DEVNULL, text=True, capture_output=True)


def test_pack_version_matches_release() -> None:
    manifest = json.loads((ROOT / ".release-please-manifest.json").read_text())
    marker = re.search(
        r'^PACK_VERSION = "([^"]+)"  # x-release-please-version$',
        (INIT_DIR / "scripts" / "profile.py").read_text(),
        re.M,
    )
    assert marker, "profile.py lost its release-please version marker"
    assert marker.group(1) == manifest["."]
    dogfood = json.loads((ROOT / "context" / ".ai-native.yml").read_text())
    assert dogfood["pack"] == marker.group(1)


def test_init_sources_have_no_cursor_terms() -> None:
    hits = []
    for path in sorted(INIT_DIR.rglob("*")):
        if path.is_file() and path.suffix != ".pyc":
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if CURSOR_TERMS.search(line):
                    hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:80]}")
    assert not hits, "\n".join(hits)


def test_personal_init(tmp: Path) -> None:
    repo = git_repo(tmp / "personal")
    init(repo)
    pack_file = (repo / "CLAUDE.10x.md").read_text()
    assert "/10x:implement" in pack_file and "context/INDEX.md" in pack_file
    assert (repo / "CLAUDE.md").read_text() == IMPORT + "\n"
    gitignore = (repo / ".gitignore").read_text().splitlines()
    assert ".handoff/" in gitignore and ".ignore" in gitignore
    assert not is_ignored(repo, "CLAUDE.10x.md"), "the import must not dangle in a fresh clone"
    assert not (repo / "CLAUDE.local.md").exists() and not (repo / ".ignore").exists()
    assert (repo / "context" / "features" / "seed" / "tickets" / "S00-01" / "INDEX.md").is_file()
    assert (repo / "context" / "sprint-planning" / "S00" / "sprint.yaml").is_file()
    tools = (repo / "context" / "TOOLS.md").read_text()
    github_row = re.search(r"- id: github\n(?:    .*\n)+", tools)
    assert github_row and "how: gh, or the GitHub connector" in github_row.group(0)


def test_work_init(tmp: Path) -> None:
    repo = git_repo(tmp / "work")
    gitignore = repo / ".gitignore"
    gitignore.write_bytes(b"node_modules/\n*.log")  # no trailing newline: any rewrite shows
    before = gitignore.read_bytes()
    init(repo, "--clone", "work")
    assert gitignore.read_bytes() == before
    assert (repo / "CLAUDE.local.md").read_text() == IMPORT + "\n"
    assert not (repo / "CLAUDE.md").exists()
    assert (repo / "CLAUDE.10x.md").is_file()
    entries = exclude_lines(repo)
    for entry in ("CLAUDE.10x.md", "CLAUDE.local.md", "context/", ".ignore", ".handoff/"):
        assert entry in entries, entry
    for path in ("CLAUDE.10x.md", "CLAUDE.local.md", "context/INDEX.md", ".ignore"):
        assert is_ignored(repo, path), path
    assert (repo / ".ignore").read_text().splitlines() == ["!/context/"]


def test_work_clone_ripgrep_searches_context(tmp: Path) -> None:
    repo = git_repo(tmp / "rg")
    init(repo, "--clone", "work")
    probe = repo / "context" / "notes" / "probe.md"
    probe.parent.mkdir(parents=True)
    probe.write_text("needle-4c1f9\n")
    hit = ripgrep(repo, "needle-4c1f9")
    assert hit.returncode == 0 and "context/notes/probe.md" in hit.stdout, hit.stdout + hit.stderr
    # Control: without the .ignore, git's exclude hides context/ from a plain rg.
    (repo / ".ignore").unlink()
    miss = ripgrep(repo, "needle-4c1f9")
    assert miss.returncode == 1 and miss.stdout == "", miss.stdout + miss.stderr


def test_work_clone_with_team_agents_file(tmp: Path) -> None:
    cases = {
        "agents-only": (["AGENTS.md"], True),
        "claude-md": (["AGENTS.md", "CLAUDE.md"], False),
        "dot-claude-md": (["AGENTS.md", ".claude/CLAUDE.md"], False),
        "no-agents": ([], False),
    }
    for name, (team_files, wants_agents) in cases.items():
        repo = git_repo(tmp / name)
        for rel in team_files:
            (repo / rel).parent.mkdir(exist_ok=True)
            (repo / rel).write_text("team rules\n")
        init(repo, "--clone", "work")
        lines = (repo / "CLAUDE.local.md").read_text().splitlines()
        assert sorted(lines) == sorted([IMPORT, "@AGENTS.md"] if wants_agents else [IMPORT]), name
        assert not (repo / ".gitignore").exists(), name


def test_rerun_keeps_user_content_and_adds_import_once(tmp: Path) -> None:
    cases = {
        "personal": ("CLAUDE.md", "# My notes\nKeep me."),
        "work": ("CLAUDE.local.md", "# Mine\nKeep me.\n"),
    }
    for clone, (user_file, original) in cases.items():
        repo = git_repo(tmp / f"rerun-{clone}")
        (repo / user_file).write_text(original)
        (repo / ".gitignore").write_text("dist/\n")
        if clone == "work":
            (repo / ".ignore").write_text("*.tmp\n")
        init(repo, "--clone", clone)
        text = (repo / user_file).read_text()
        assert text.startswith(original) and text.count(IMPORT) == 1, clone
        if clone == "work":
            ignore = (repo / ".ignore").read_text()
            assert ignore.startswith("*.tmp\n") and ignore.splitlines().count("!/context/") == 1
        first = snapshot(repo)
        init(repo, "--clone", clone)
        assert snapshot(repo) == first, clone


def test_appends_keep_crlf_bytes(tmp: Path) -> None:
    """Every file init appends to keeps its bytes and its own CRLF line ending."""
    cases = {
        "personal": {
            "CLAUDE.md": (b"# Notes\r\nkeep\r\n", b"\r\n@CLAUDE.10x.md\r\n"),
            ".gitignore": (b"dist/\r\n", b"\r\n# AI-native (session notes)\r\n.handoff/\r\n.ignore\r\n"),
        },
        "work": {
            "CLAUDE.local.md": (b"# Mine\r\nkeep", b"\r\n\r\n@CLAUDE.10x.md\r\n"),
            ".git/info/exclude": (b"# team\r\n*.swp\r\n\r\n", b"# AI-native (pack files and working memory)\r\nCLAUDE.10x.md\r\nCLAUDE.local.md\r\ncontext/\r\n.ignore\r\n.handoff/\r\n"),
            ".ignore": (b"*.tmp\r\n", b"\r\n!/context/\r\n"),
        },
    }
    for clone, files in cases.items():
        repo = git_repo(tmp / clone)
        for rel, (original, _) in files.items():
            (repo / rel).write_bytes(original)
        init(repo, "--clone", clone)
        for rel, (original, appended) in files.items():
            assert (repo / rel).read_bytes() == original + appended, (clone, rel, (repo / rel).read_bytes())
        first = snapshot(repo)
        init(repo, "--clone", clone)
        assert snapshot(repo) == first, clone


def test_work_clone_writes_nothing_when_exclude_path_fails(tmp: Path) -> None:
    repo = tmp / "broken-git"
    repo.mkdir(parents=True)
    (repo / ".git").write_text("gitdir: ./missing\n")  # exists, but git cannot resolve it
    result = init(repo, "--clone", "work", check=False)
    assert result.returncode != 0
    assert "Traceback" not in result.stderr and "info/exclude" in result.stderr, result.stderr
    assert sorted(snapshot(repo)) == [".git"], sorted(snapshot(repo))


def test_work_clone_leaves_tracked_ignore_alone(tmp: Path) -> None:
    repo = git_repo(tmp / "tracked-ignore")
    ignore = repo / ".ignore"
    ignore.write_bytes(b"*.tmp\n")
    commit = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "team ignore"]
    assert run(["git", "add", ".ignore"], cwd=repo).returncode == 0 and run(commit, cwd=repo).returncode == 0
    result = init(repo, "--clone", "work")
    assert ignore.read_bytes() == b"*.tmp\n"
    assert run(["git", "status", "--porcelain", "--", ".ignore"], cwd=repo).stdout == ""
    assert "!/context/" in result.stdout and ".ignore" in result.stdout, result.stdout
    assert init(repo, "--clone", "work").returncode == 0 and ignore.read_bytes() == b"*.tmp\n"


def test_work_clone_reads_non_utf8_tracked_ignore(tmp: Path) -> None:
    repo = git_repo(tmp / "tracked-ignore-bytes")
    ignore = repo / ".ignore"
    original = b"caf\xe9.tmp\n\xff\xfe\n"
    ignore.write_bytes(original)
    commit = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "team ignore"]
    assert run(["git", "add", ".ignore"], cwd=repo).returncode == 0 and run(commit, cwd=repo).returncode == 0
    result = init(repo, "--clone", "work")
    assert "Traceback" not in result.stderr, result.stderr
    assert ignore.read_bytes() == original
    assert "!/context/" in result.stdout and ".ignore" in result.stdout, result.stdout


def test_config_has_no_packs(tmp: Path) -> None:
    repo = git_repo(tmp / "config")
    init(repo)
    config = read_config(repo)
    assert "packs" not in config and config["tools"] == ["github"]
    assert init(git_repo(tmp / "retired-flag"), "--packs", "engineering", check=False).returncode != 0
    config["packs"] = ["engineering"]
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
    init(repo, "--force")
    assert "packs" not in read_config(repo)


def test_no_cursor_or_graft_output(tmp: Path) -> None:
    runs = [("features", "personal"), ("sprints", "personal"), ("epics", "personal"), ("flat", "personal"), ("features", "work")]
    for layout, clone in runs:
        repo = git_repo(tmp / f"clean-{layout}-{clone}")
        init(repo, "--layout", layout, "--clone", clone)
        for rel, data in snapshot(repo).items():
            assert not {".cursor", ".cursorignore", ".mcp.json"} & set(Path(rel).parts), rel
            text = data.decode(errors="ignore").lower()
            for term in ("graft", "cursor", ".mdc", "alwaysapply"):
                assert term not in text, f"{term!r} in {rel} ({layout}, {clone})"


def test_upgrade_refreshes_pack_file(tmp: Path) -> None:
    for clone in ("personal", "work"):
        repo = git_repo(tmp / f"upgrade-{clone}")
        init(repo, "--clone", clone)
        (repo / "CLAUDE.10x.md").write_text("STALE\n")
        config = read_config(repo)
        config.update({"pack": "0.1.0", "quota_note": "keep-me", "packs": ["engineering"], "tools": ["graft", "github"]})
        (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
        upgrade(repo)
        refreshed = read_config(repo)
        assert "STALE" not in (repo / "CLAUDE.10x.md").read_text()
        assert refreshed["pack"] != "0.1.0" and refreshed["quota_note"] == "keep-me"
        assert "graft" not in (repo / "context" / "TOOLS.md").read_text().lower()
        first = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == first, clone


def test_upgrade_stops_on_incompatible_profile(tmp: Path) -> None:
    repo = git_repo(tmp / "incompatible")
    init(repo)
    path = repo / "context" / ".ai-native.yml"
    config = read_config(repo)
    config["layout"] = "custom"
    path.write_text(json.dumps(config, indent=2) + "\n")
    before = path.read_text()
    assert upgrade(repo, check=False).returncode == 2
    assert path.read_text() == before
    assert "custom" in (repo / "context" / "upgrade-review.md").read_text()


def main() -> None:
    test_pack_version_matches_release()
    test_init_sources_have_no_cursor_terms()
    with tempfile.TemporaryDirectory() as raw:
        for test in (
            test_personal_init,
            test_work_init,
            test_work_clone_ripgrep_searches_context,
            test_work_clone_with_team_agents_file,
            test_rerun_keeps_user_content_and_adds_import_once,
            test_appends_keep_crlf_bytes,
            test_work_clone_writes_nothing_when_exclude_path_fails,
            test_work_clone_leaves_tracked_ignore_alone,
            test_work_clone_reads_non_utf8_tracked_ignore,
            test_config_has_no_packs,
            test_no_cursor_or_graft_output,
            test_upgrade_refreshes_pack_file,
            test_upgrade_stops_on_incompatible_profile,
        ):
            test(Path(raw) / test.__name__)
    print("ok")


if __name__ == "__main__":
    main()
