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
INIT_DIR = ROOT / "skills" / "init"
INIT = INIT_DIR / "scripts" / "init.py"
UPGRADE = ROOT / "skills" / "upgrade" / "scripts" / "upgrade.py"

IMPORT = "@CLAUDE.10x.md"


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



def user_file_of(clone: str) -> str:
    return "CLAUDE.md" if clone == "personal" else "CLAUDE.local.md"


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


def test_pack_file_heading_names_the_slug(tmp: Path) -> None:
    repo = git_repo(tmp / "heading")
    init(repo, "--slug", "ai-native")
    first = (repo / "CLAUDE.10x.md").read_text().splitlines()[0]
    assert first == "# AI-native engineering (ai-native)", first


def test_pack_file_names_only_config_keys_that_exist(tmp: Path) -> None:
    for board in ("markdown", "jira"):
        repo = git_repo(tmp / board)
        init(repo, "--board", board)
        config = read_config(repo)
        text = (repo / "CLAUDE.10x.md").read_text()
        claims = [line for line in text.splitlines() if "live in `context/.ai-native.yml`" in line]
        assert claims, "the pack file must say where the config keys live"
        for line in claims:
            sentence = line.split("live in `context/.ai-native.yml`")[0]
            for key in re.findall(r"`([a-z_]+)`", sentence):
                assert key in config, f"{board}: CLAUDE.10x.md says `{key}` is in .ai-native.yml; it is not"
        assert ("tracker" in config) == (board == "jira"), config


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
    (repo / "README.md").write_text("# demo\n")  # a team file: with nothing to search, rg exits 2, not 1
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


def test_config_has_no_packs(tmp: Path) -> None:
    repo = git_repo(tmp / "config")
    init(repo)
    config = read_config(repo)
    assert "packs" not in config and config["tools"] == ["github"]
    assert init(git_repo(tmp / "retired-flag"), "--packs", "engineering", check=False).returncode != 0


def test_upgrade_refreshes_pack_file(tmp: Path) -> None:
    for clone in ("personal", "work"):
        repo = git_repo(tmp / f"upgrade-{clone}")
        init(repo, "--clone", clone, "--tools", "github,godot")
        (repo / "CLAUDE.10x.md").write_text("STALE\n")
        (repo / "context" / "README.md").write_text("STALE\n")
        (repo / "context" / "TOOLS.md").write_text("STALE\n")
        config = read_config(repo)
        config.update({"pack": "0.1.0", "quota_note": "keep-me", "github_repo": "HoeZey/demo"})
        (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
        result = upgrade(repo)
        refreshed = read_config(repo)
        assert "STALE" not in (repo / "CLAUDE.10x.md").read_text()
        assert "STALE" not in (repo / "context" / "README.md").read_text()
        tools = (repo / "context" / "TOOLS.md").read_text()
        assert "STALE" not in tools and "- id: github" in tools and "- id: godot-ai" in tools, tools
        version = re.search(r'^PACK_VERSION = "([^"]+)"', (INIT_DIR / "scripts" / "profile.py").read_text(), re.M)
        assert version and f"(pack {version.group(1)})" in result.stdout, result.stdout
        assert refreshed["pack"] != "0.1.0" and refreshed["quota_note"] == "keep-me"
        assert refreshed == {**config, "pack": refreshed["pack"]}
        first = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == first, clone


def test_upgrade_keeps_a_tools_file_when_the_profile_has_no_github_repo(tmp: Path) -> None:
    repo = git_repo(tmp / "kept-tools")
    init(repo)
    config = read_config(repo)
    config.pop("github_repo")
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
    (repo / "context" / "TOOLS.md").write_text("my own tools\n")
    result = upgrade(repo)
    assert "kept" in result.stdout
    assert (repo / "context" / "TOOLS.md").read_text() == "my own tools\n"
    # A missing TOOLS.md is written even without github_repo.
    (repo / "context" / "TOOLS.md").unlink()
    upgrade(repo)
    assert "- id: github" in (repo / "context" / "TOOLS.md").read_text()


def test_upgrade_restores_the_import_line_and_reruns_change_nothing(tmp: Path) -> None:
    for clone in ("personal", "work"):
        repo = git_repo(tmp / clone)
        init(repo, "--clone", clone)
        user_file = repo / user_file_of(clone)
        other = repo / ("CLAUDE.local.md" if clone == "personal" else "CLAUDE.md")
        user_file.write_text("# Mine\nKeep me.\n")
        upgrade(repo)
        text = user_file.read_text()
        assert text.startswith("# Mine\nKeep me.\n") and text.count(IMPORT) == 1, clone
        assert not other.exists(), f"the import goes to {user_file.name} only ({clone})"
        first = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == first, f"second run ({clone})"
        user_file.write_text(user_file.read_text().replace(IMPORT + "\n", ""))
        assert IMPORT not in user_file.read_text()
        upgrade(repo)
        text = user_file.read_text()
        assert text.count(IMPORT) == 1 and text.startswith("# Mine\nKeep me.\n"), clone
        restored = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == restored, f"run after the restore ({clone})"


def test_upgrade_keeps_user_file_bytes_and_its_line_ending(tmp: Path) -> None:
    repo = git_repo(tmp / "crlf")
    init(repo)
    original = b"# Mine\r\nKeep me.\r\n"
    (repo / "CLAUDE.md").write_bytes(original)
    upgrade(repo)
    assert (repo / "CLAUDE.md").read_bytes() == original + b"\r\n@CLAUDE.10x.md\r\n"


def test_upgrade_adds_the_import_to_a_work_clone_with_a_team_agents_file(tmp: Path) -> None:
    """A work clone's AGENTS.md import is init's job; upgrade only restores the line init always writes."""
    repo = git_repo(tmp / "agents")
    (repo / "AGENTS.md").write_text("team rules\n")
    init(repo, "--clone", "work")
    assert sorted((repo / "CLAUDE.local.md").read_text().splitlines()) == sorted([IMPORT, "@AGENTS.md"])
    (repo / "CLAUDE.local.md").write_text("# Mine\n")
    upgrade(repo)
    assert (repo / "CLAUDE.local.md").read_text().splitlines().count(IMPORT) == 1
    assert not (repo / "CLAUDE.md").exists()


def test_upgrade_refuses_an_unknown_tool_before_any_write(tmp: Path) -> None:
    repo = git_repo(tmp / "trail")
    init(repo, "--tools", "github,godot")
    config = read_config(repo)
    config["tools"] = ["trail", "github", "godot"]
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
    (repo / "CLAUDE.10x.md").write_text("STALE\n")
    before = snapshot(repo)
    result = upgrade(repo, check=False)
    assert result.returncode == 2, result.stdout + result.stderr
    assert (repo / "CLAUDE.10x.md").read_text() == "STALE\n"
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert "trail" in review and "not modified" in review, review
    assert {k: v for k, v in snapshot(repo).items() if "upgrade-review" not in k} == before
    # Fixing the config clears the review file.
    config["tools"] = ["github", "godot"]
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
    upgrade(repo)
    assert not (repo / "context" / "upgrade-review.md").exists()
    assert "STALE" not in (repo / "CLAUDE.10x.md").read_text()


def test_upgrade_stops_on_incompatible_profile(tmp: Path) -> None:
    repo = git_repo(tmp / "incompatible")
    init(repo)
    path = repo / "context" / ".ai-native.yml"
    config = read_config(repo)
    config["layout"] = "custom"
    path.write_text(json.dumps(config, indent=2) + "\n")
    (repo / "CLAUDE.10x.md").write_text("STALE\n")
    before = path.read_text()
    assert upgrade(repo, check=False).returncode == 2
    assert path.read_text() == before and (repo / "CLAUDE.10x.md").read_text() == "STALE\n"
    assert "custom" in (repo / "context" / "upgrade-review.md").read_text()


def test_upgrade_stops_on_a_missing_key(tmp: Path) -> None:
    repo = git_repo(tmp / "missing-key")
    init(repo)
    path = repo / "context" / ".ai-native.yml"
    config = read_config(repo)
    del config["tools"]
    path.write_text(json.dumps(config, indent=2) + "\n")
    (repo / "CLAUDE.10x.md").write_text("STALE\n")
    assert upgrade(repo, check=False).returncode == 2
    assert (repo / "CLAUDE.10x.md").read_text() == "STALE\n"
    assert "missing tools" in (repo / "context" / "upgrade-review.md").read_text()


OLD_STATUS_FILES = ("board.md", "backlog.md", "icebox.md", "pm-state.md", "sprint-log.md")


def test_no_board_and_no_progress_file_on_any_layout(tmp: Path) -> None:
    for layout in ("features", "sprints", "epics", "flat"):
        for board in ("markdown", "jira"):
            repo = git_repo(tmp / f"{layout}-{board}")
            init(repo, "--layout", layout, "--board", board)
            files = [path.relative_to(repo).as_posix() for path in repo.rglob("*") if path.is_file()]
            name = f"{layout}/{board}"
            assert not [f for f in files if f.endswith("/progress.md")], (name, files)
            for old in OLD_STATUS_FILES:
                assert not (repo / "context" / "planning" / old).exists(), (name, old)
            assert "board:" not in (repo / "context" / "INDEX.md").read_text(), name
            for rel in ("CLAUDE.10x.md", "context/README.md"):
                text = (repo / rel).read_text()
                assert "progress.md" not in text and "board.md" not in text, (name, rel)
                assert "board card" not in text and "thin card" not in text, (name, rel)


def test_pack_file_fits_the_layout(tmp: Path) -> None:
    features = git_repo(tmp / "features")
    init(features)
    text = (features / "CLAUDE.10x.md").read_text()
    assert "| Jira board | the feature INDEX status table, `context/features/<feature>/INDEX.md` |" in text
    assert "Next work comes from the feature INDEX status table, in `blocked_by` order." in text
    assert "`context/INDEX.md` `current_feature` → that feature INDEX's `ticket`" in text
    assert "`context/features/<feature>/map.md`" in text and "planning/maps" not in text
    assert text.count("a row on the feature INDEX status table") == 2, "to-issues and qa both add the row"

    flat = git_repo(tmp / "flat")
    init(flat, "--layout", "flat")
    text = (flat / "CLAUDE.10x.md").read_text()
    assert "| Jira board | each ticket's `status` under `context/planning/tickets/` |" in text
    assert "`context/planning/maps/<slug>.md`" in text and "current_feature` →" not in text
    assert "status table" not in text.split("## Path remaps")[1], "flat has no folder INDEX table"

    sprints = git_repo(tmp / "sprints")
    init(sprints, "--layout", "sprints")
    text = (sprints / "CLAUDE.10x.md").read_text()
    assert "the sprint INDEX status table, `context/planning/sprints/<sprint>/INDEX.md`" in text

    jira = git_repo(tmp / "jira")
    init(jira, "--board", "jira")
    text = (jira / "CLAUDE.10x.md").read_text()
    assert "| Jira board | the configured tracker |" in text
    assert "a row on the feature INDEX status table" in text, "local tickets still get their row"


def test_glossary_lives_in_the_users_file(tmp: Path) -> None:
    for clone in ("personal", "work"):
        repo = git_repo(tmp / clone)
        init(repo, "--clone", clone)
        assert not (repo / "CONTEXT.md").exists(), clone
        row = f"| Project glossary | the `## Glossary` section of `{user_file_of(clone)}`, terms only |"
        assert row in (repo / "CLAUDE.10x.md").read_text(), clone
        assert "CONTEXT.md" not in upgrade(repo).stdout, clone
        (repo / "CONTEXT.md").write_text("# Glossary\n\n**Seam** — mine\n")
        before = snapshot(repo)
        note = f"Move its terms under `## Glossary` in {user_file_of(clone)}"
        assert note in upgrade(repo).stdout, clone
        assert snapshot(repo) == before, "the script only prints; the user's files stay as they are"


def test_upgrade_leaves_old_status_files_alone(tmp: Path) -> None:
    repo = git_repo(tmp / "old")
    init(repo)
    planning = repo / "context" / "planning"
    planning.mkdir()
    old = {planning / name: f"# {name}\nkeep\n" for name in OLD_STATUS_FILES}
    old[repo / "context" / "features" / "seed" / "progress.md"] = "notes\n"
    for path, body in old.items():
        path.write_text(body)
    result = upgrade(repo)
    for path, body in old.items():
        assert path.read_text() == body, path
    for name in (*OLD_STATUS_FILES, "progress.md"):
        assert name not in result.stdout, result.stdout


def main() -> None:
    test_pack_version_matches_release()
    with tempfile.TemporaryDirectory() as raw:
        for test in (
            test_personal_init,
            test_pack_file_heading_names_the_slug,
            test_pack_file_names_only_config_keys_that_exist,
            test_work_init,
            test_work_clone_ripgrep_searches_context,
            test_work_clone_with_team_agents_file,
            test_rerun_keeps_user_content_and_adds_import_once,
            test_appends_keep_crlf_bytes,
            test_work_clone_writes_nothing_when_exclude_path_fails,
            test_config_has_no_packs,
            test_upgrade_refreshes_pack_file,
            test_upgrade_keeps_a_tools_file_when_the_profile_has_no_github_repo,
            test_upgrade_restores_the_import_line_and_reruns_change_nothing,
            test_upgrade_keeps_user_file_bytes_and_its_line_ending,
            test_upgrade_adds_the_import_to_a_work_clone_with_a_team_agents_file,
            test_upgrade_refuses_an_unknown_tool_before_any_write,
            test_upgrade_stops_on_incompatible_profile,
            test_upgrade_stops_on_a_missing_key,
            test_no_board_and_no_progress_file_on_any_layout,
            test_pack_file_fits_the_layout,
            test_glossary_lives_in_the_users_file,
            test_upgrade_leaves_old_status_files_alone,
        ):
            test(Path(raw) / test.__name__)
    print("ok")


if __name__ == "__main__":
    main()
