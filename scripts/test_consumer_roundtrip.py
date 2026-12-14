#!/usr/bin/env python3
"""Roundtrip checks for the generator CLI.

Run init (and upgrade) as a subprocess in temporary git repos and assert the
resulting tree. Needs git and ripgrep: set RG=/path/to/rg when `rg` is not on PATH.
"""

from __future__ import annotations

import importlib.util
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


# --- Cursor-layout consumers -------------------------------------------------
# What the pack wrote into a Cursor-layout repo before the Claude port (commit 091e288,
# `ai-native-init` run with `--tools graft,github --packs all`). The files upgrade reads
# (adapter markers, rules, .cursorignore, mcp.json, .gitignore, config, TOOLS.md) are
# verbatim: the rules and .cursorignore are rendered from upgrade's copies of the old
# templates, which test_upgrade_on_real_old_init_output checks against 091e288.
OLD_COMMIT = "091e288"
# The releases that shipped the v1 engineering rule (always-apply.v1.mdc.tmpl).
V1_RELEASES = {
    "v1.0.0": "fc7c7daa2e3da64966f0f8dbfae76d1bce0c9ced",
    "v1.1.0": "bb1f4ac5f4e6d8b8f5fe947af6038e83adc61b52",
    "v1.2.0": "1cef34bc87e9c9c7fcdfdb5ffd53b75920990291",
}
LEGACY = ROOT / "skills" / "ai-native-upgrade" / "legacy"
SLUG = "jarvis"
ADAPTER_NOTE = "Voice tickets use the `VOICE-` key prefix."
RULE_NOTE = "Run `make lint` before every commit."
OLD_RULE_BOILERPLATE = (
    "# Jarvis project notes\n\n"
    "Freeform conventions live here. Pack workflows stay in `/10x-engineer` and `/10x-jarvis`.\n"
    "Do not copy those workflows into this rule.\n"
)
OLD_GITIGNORE_BLOCK = ["# AI-native (generated graph + session notes)", "graft/", ".handoff/", ".ignore"]
OLD_WORK_GITIGNORE_ENTRIES = ["context/", ".cursorignore"]
OLD_TOOLS = """---
purpose: project-tool-glossary
---

```yaml
tools:
  - id: graft
    when: file and symbol discovery \u2014 before grep or reading a whole file
    how: graft ask / callers / skeleton / map; MCP in .cursor/mcp.json; protocol in .cursor/rules/graft.mdc
    not: ticket AC, PRs
  - id: github
    when: PR status, review, or opening a PR for HoeZey/jarvis
    how: Cursor plugin MCP plugin-github-github; or gh
    base: main
    not: ticket AC (INDEX.md + plan.md, not GitHub issues)
```
"""
GRAFT_ONLY_MCP = {"mcpServers": {"graft": {"command": "graft", "args": ["mcp"]}}}
# Cursor files the pack did not write: upgrade must leave them alone and list them.
FOREIGN_CURSOR_FILES = {
    ".cursor/rules/team-style.mdc": b"---\ndescription: team style\nalwaysApply: false\n---\nUse tabs.\n",
    ".cursor/commands/ship.md": b"ship it\n",
}


def legacy(name: str, clone: str = "personal", slug: str = SLUG, root: str = "context") -> str:
    """An old template rendered the way the old init rendered it."""
    kw = {
        "root": root, "slug": slug, "slug_title": slug.replace("-", " ").replace("_", " ").title(),
        "adapter": f"10x-{slug}", "default_branch": "main",
        "jira_line": f"This repo has no Jira. Product, PM, and engineering contract live under `{root}/`.",
        "memory_commit": (
            f"`{root}/` is committed working memory." if clone == "personal"
            else f"`{root}/` is gitignored working memory; `.cursorignore` re-includes it."
        ),
    }
    text = (LEGACY / name).read_text()
    for key, value in kw.items():
        text = text.replace("${" + key + "}", value)
    return text if text.endswith("\n") else text + "\n"


def have_commit(commit: str) -> bool:
    """True when the commit is in this clone. Under CI a missing commit fails the test instead of skipping it."""
    if run(["git", "-C", str(ROOT), "cat-file", "-e", f"{commit}^{{commit}}"]).returncode == 0:
        return True
    reason = f"commit {commit} is not in this clone's history (shallow clone?), so its init cannot be run"
    assert not os.environ.get("CI"), f"{reason}; CI must check out full history (fetch-depth: 0)"
    print(f"skip: {reason}")
    return False


def old_init_at(commit: str, dest: Path) -> Path:
    """The init.py of the pack at a commit, unpacked under dest."""
    dest.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(ROOT), "archive", commit, "skills/ai-native-init"], capture_output=True)
    assert archive.returncode == 0, archive.stderr
    assert subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout).returncode == 0
    return dest / "skills" / "ai-native-init" / "scripts" / "init.py"


def adapter_skill(notes: str) -> str:
    return (
        "---\nname: 10x-jarvis\ndescription: >-\n  Maps 10x skills onto this repo.\n---\n\n"
        "<!-- ai-native:generated:begin -->\n# Jarvis adapter\n\nAdapter. Not a second 10x.\n"
        "<!-- ai-native:generated:end -->\n\n"
        f"<!-- ai-native:project:begin -->{notes}<!-- ai-native:project:end -->\n"
    )


def commit_all(repo: Path) -> None:
    commit = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "fixture"]
    assert run(["git", "add", "-A"], cwd=repo).returncode == 0 and run(commit, cwd=repo).returncode == 0


def cursor_consumer(
    repo: Path,
    clone: str = "personal",
    *,
    mcp: dict | str | None = GRAFT_ONLY_MCP,
    adapter_notes: str = f"\n{ADAPTER_NOTE}\n",
    rule_body: str = OLD_RULE_BOILERPLATE + f"\n{RULE_NOTE}\n",
    foreign: bool = True,
    github_repo: bool = True,
    tools: tuple[str, ...] = ("graft", "github"),
    tools_md: str = OLD_TOOLS,
    gitignore_eol: str = "\n",
) -> Path:
    """A committed Jarvis-shaped repo as the old init left it."""
    git_repo(repo)
    entries = OLD_GITIGNORE_BLOCK + (OLD_WORK_GITIGNORE_ENTRIES if clone == "work" else [])
    gitignore = ["node_modules/", "", *entries]
    (repo / ".gitignore").write_bytes((gitignore_eol.join(gitignore) + gitignore_eol).encode())
    config = {
        "pack": "1.4.0", "packs": ["all"], "root": "context", "layout": "features", "clone": clone,
        "default_branch": "main", "slug": SLUG, "board": "markdown", "tools": list(tools),
        "index_keys": "none", "decision_policy": "preliminary_until_feature_merge",
        "quota_note": "keep-me",
    }
    if github_repo:
        config["github_repo"] = "HoeZey/jarvis"
    (repo / "context").mkdir()
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config, indent=2) + "\n")
    (repo / "context" / "TOOLS.md").write_text(tools_md)
    cursor = repo / ".cursor"
    (cursor / "rules").mkdir(parents=True)
    (cursor / "skills" / f"10x-{SLUG}").mkdir(parents=True)
    (cursor / "rules" / f"{SLUG}-ai-native-engineering.mdc").write_text(legacy("always-apply.mdc.tmpl", clone))
    (cursor / "rules" / f"{SLUG}-project.mdc").write_text(
        "---\ndescription: >-\n  Project-owned conventions for Jarvis. Upgrade does not overwrite\n  this file.\n"
        "alwaysApply: true\n---\n\n" + rule_body
    )
    (cursor / "rules" / "graft.mdc").write_text(legacy("graft.mdc"))
    (cursor / "skills" / f"10x-{SLUG}" / "SKILL.md").write_text(adapter_skill(adapter_notes))
    (repo / ".cursorignore").write_text(legacy("cursorignore.tmpl", clone))
    if mcp is not None:
        (cursor / "mcp.json").write_text(mcp if isinstance(mcp, str) else json.dumps(mcp, indent=2) + "\n")
    if foreign:
        for rel, data in FOREIGN_CURSOR_FILES.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_bytes(data)
    commit_all(repo)
    return repo


def git_state(repo: Path) -> tuple[str, bytes, str]:
    """HEAD, the raw index file, and the staged entries."""
    head = run(["git", "rev-parse", "HEAD"], cwd=repo).stdout
    return head, (repo / ".git" / "index").read_bytes(), run(["git", "ls-files", "-s"], cwd=repo).stdout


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


def test_upgrade_moves_cursor_notes_and_deletes_pack_files(tmp: Path) -> None:
    for clone in ("personal", "work"):
        repo = cursor_consumer(tmp / clone, clone)
        before_git = git_state(repo)
        foreign_before = {rel: (repo / rel).read_bytes() for rel in FOREIGN_CURSOR_FILES}
        gitignore_before = (repo / ".gitignore").read_bytes()
        result = upgrade(repo)
        if clone == "personal":  # the old entries still cover .handoff/ and .ignore, so nothing is added or moved
            assert (repo / ".gitignore").read_bytes() == gitignore_before
        # The notes sit under the import, once each, in the file the user owns.
        text = (repo / user_file_of(clone)).read_text()
        assert text.index(IMPORT) < text.index(ADAPTER_NOTE) and text.index(IMPORT) < text.index(RULE_NOTE), text
        assert text.count(ADAPTER_NOTE) == 1 and text.count(RULE_NOTE) == 1
        assert "Freeform conventions" not in text and "10x-engineer" not in text, "the old template text is not a note"
        assert not (repo / ("CLAUDE.local.md" if clone == "personal" else "CLAUDE.md")).exists()
        # Q7's pack files are gone.
        for rel in (
            f".cursor/rules/{SLUG}-ai-native-engineering.mdc",
            f".cursor/rules/{SLUG}-project.mdc",
            ".cursor/rules/graft.mdc",
            ".cursorignore",
            f".cursor/skills/10x-{SLUG}",
            ".cursor/mcp.json",
        ):
            assert not (repo / rel).exists(), (clone, rel)
        # Every other .cursor file is untouched and listed.
        for rel, data in foreign_before.items():
            assert (repo / rel).read_bytes() == data and rel in result.stdout, (clone, rel)
        assert git_state(repo) == before_git, f"upgrade must not commit or stage ({clone})"
        assert (repo / "CLAUDE.10x.md").is_file()


def test_upgrade_migrates_cursor_config(tmp: Path) -> None:
    released = json.loads((ROOT / ".release-please-manifest.json").read_text())["."]
    cases = {"personal": (("graft", "github"), ["github"]), "work": (("graft", "godot"), ["godot"]), "only-graft": (("graft",), ["github"])}
    for name, (tools, expected) in cases.items():
        repo = cursor_consumer(tmp / name, "personal" if name == "only-graft" else name, tools=tools)
        upgrade(repo)
        config = read_config(repo)
        assert "packs" not in config and config["tools"] == expected, (name, config)
        assert config["pack"] == released != "1.4.0" and config["quota_note"] == "keep-me", name
        assert "graft" not in (repo / "context" / "TOOLS.md").read_text().lower(), name


def test_upgrade_cursor_mcp_json(tmp: Path) -> None:
    linear = {"url": "https://mcp.linear.app/sse"}
    # Another server stays. Only the graft entry goes.
    repo = cursor_consumer(tmp / "other", mcp={"mcpServers": {"graft": GRAFT_ONLY_MCP["mcpServers"]["graft"], "linear": linear}, "x": 1})
    result = upgrade(repo)
    assert json.loads((repo / ".cursor" / "mcp.json").read_text()) == {"mcpServers": {"linear": linear}, "x": 1}
    assert ".cursor/mcp.json" in result.stdout
    # Only graft, and nothing else under .cursor/: the file and the folder are gone.
    repo = cursor_consumer(tmp / "only", foreign=False)
    upgrade(repo)
    assert not (repo / ".cursor").exists()
    # No graft entry: the file keeps its bytes. Not plain JSON and no graft in it: untouched and listed.
    for name, text in {"clean": '{"mcpServers":{"linear":{"url":"u"}}}', "jsonc-no-graft": '{\n  // mine\n  "mcpServers": {}\n}\n'}.items():
        repo = cursor_consumer(tmp / name, mcp=text)
        result = upgrade(repo)
        assert (repo / ".cursor" / "mcp.json").read_text() == text and ".cursor/mcp.json" in result.stdout, name
        assert not (repo / "context" / "upgrade-review.md").exists(), name


def test_upgrade_unreadable_mcp_json_needs_review(tmp: Path) -> None:
    # Not plain JSON and it may still hold graft: untouched, and the review file says what to do.
    text = '{\n  // mine\n  "mcpServers": {"graft": {}}\n}\n'
    repo = cursor_consumer(tmp / "jsonc", mcp=text)
    result = upgrade(repo, check=False)
    assert result.returncode == 2, result.stdout + result.stderr
    assert (repo / ".cursor" / "mcp.json").read_text() == text and ".cursor/mcp.json" in result.stdout
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert "`.cursor/mcp.json`" in review and "`graft`" in review and "mcpServers" in review, review
    # Everything else still migrated.
    assert RULE_NOTE in (repo / "CLAUDE.md").read_text() and not (repo / ".cursor" / "rules" / "graft.mdc").exists()


def test_upgrade_moves_work_gitignore_entries_to_exclude(tmp: Path) -> None:
    for eol in ("\n", "\r\n"):
        repo = cursor_consumer(tmp / repr(eol), "work", gitignore_eol=eol)
        upgrade(repo)
        assert (repo / ".gitignore").read_bytes() == f"node_modules/{eol}".encode(), eol
        entries = exclude_lines(repo)
        for entry in OLD_GITIGNORE_BLOCK[1:] + OLD_WORK_GITIGNORE_ENTRIES:
            assert entry in entries, (eol, entry)
        assert is_ignored(repo, "context/INDEX.md") and is_ignored(repo, "CLAUDE.local.md")


def test_upgrade_restores_the_import_line_and_reruns_change_nothing(tmp: Path) -> None:
    for clone in ("personal", "work"):
        repo = cursor_consumer(tmp / clone, clone)
        upgrade(repo)
        first, git_first = snapshot(repo), git_state(repo)
        upgrade(repo)
        assert snapshot(repo) == first and git_state(repo) == git_first, f"second run ({clone})"
        user_file = repo / user_file_of(clone)
        user_file.write_text(user_file.read_text().replace(IMPORT + "\n", ""))
        assert IMPORT not in user_file.read_text()
        upgrade(repo)
        text = user_file.read_text()
        assert text.count(IMPORT) == 1 and text.count(ADAPTER_NOTE) == 1 and text.count(RULE_NOTE) == 1, clone
        restored = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == restored and git_state(repo) == git_first, f"run after the restore ({clone})"


def can_block_writes() -> bool:
    """A read-only mode stops this user's writes (not root): the interrupted-run tests need that."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        print("skip: running as root, so a read-only file cannot interrupt upgrade")
        return False
    return True


def test_upgrade_rerun_after_a_failed_delete_does_not_repeat_notes(tmp: Path) -> None:
    # The notes move first and the sources go last: a run that dies at the deletes reruns cleanly.
    if not can_block_writes():
        return
    repo = cursor_consumer(tmp / "interrupted")
    rules = repo / ".cursor" / "rules"
    rules.chmod(0o555)
    try:
        first = upgrade(repo, check=False)
    finally:
        rules.chmod(0o755)
    assert first.returncode not in (0, 2), "the read-only rules folder must stop the first run"
    assert (rules / f"{SLUG}-project.mdc").exists() and RULE_NOTE in (repo / "CLAUDE.md").read_text()
    upgrade(repo)
    text = (repo / "CLAUDE.md").read_text()
    assert text.count(ADAPTER_NOTE) == 1 and text.count(RULE_NOTE) == 1, text
    assert not (rules / f"{SLUG}-project.mdc").exists()


def test_upgrade_rerun_after_a_failed_exclude_write_keeps_the_gitignore_entries(tmp: Path) -> None:
    # The excludes are written before .gitignore loses its block, so a failed exclude write loses nothing.
    if not can_block_writes():
        return
    repo = cursor_consumer(tmp / "exclude-fails", "work")
    exclude = repo / ".git" / "info" / "exclude"
    # What the Claude init excludes is there already, so the first write is the move from .gitignore.
    exclude.write_text("# AI-native (pack files and working memory)\nCLAUDE.10x.md\nCLAUDE.local.md\ncontext/\n.ignore\n.handoff/\n")
    gitignore = (repo / ".gitignore").read_bytes()
    exclude.chmod(0o444)
    try:
        first = upgrade(repo, check=False)
    finally:
        exclude.chmod(0o644)
    assert first.returncode not in (0, 2), "the read-only exclude file must stop the first run"
    assert (repo / ".gitignore").read_bytes() == gitignore, ".gitignore must keep its block until the excludes are written"
    upgrade(repo)
    assert (repo / ".gitignore").read_bytes() == b"node_modules/\n"
    assert {"graft/", ".cursorignore", "context/"} <= set(exclude_lines(repo))
    assert is_ignored(repo, "context/INDEX.md")


def test_upgrade_drops_the_graft_row_from_a_kept_tools_file(tmp: Path) -> None:
    repo = cursor_consumer(tmp / "no-github-repo", github_repo=False)
    result = upgrade(repo)
    assert "kept" in result.stdout
    graft_row, github_row = OLD_TOOLS.index("  - id: graft"), OLD_TOOLS.index("  - id: github")
    assert (repo / "context" / "TOOLS.md").read_text() == OLD_TOOLS[:graft_row] + OLD_TOOLS[github_row:]
    # A file that held only graft has no row left, so it is written again from the catalog.
    repo = cursor_consumer(tmp / "only-graft-row", github_repo=False, tools=("graft",), tools_md=OLD_TOOLS[:github_row] + "```\n")
    upgrade(repo)
    tools = (repo / "context" / "TOOLS.md").read_text()
    assert "- id: github" in tools and "graft" not in tools.lower(), tools


def test_upgrade_moves_only_real_notes(tmp: Path) -> None:
    # The text the old init wrote is not a note: nothing lands under the import.
    repo = cursor_consumer(tmp / "template-only", adapter_notes="\n", rule_body=OLD_RULE_BOILERPLATE)
    upgrade(repo)
    assert (repo / "CLAUDE.md").read_text() == IMPORT + "\n"
    # A rule the user rewrote moves whole.
    repo = cursor_consumer(tmp / "rewritten", adapter_notes="\n", rule_body="# House rules\n\nOnly mine.\n")
    upgrade(repo)
    assert (repo / "CLAUDE.md").read_text() == IMPORT + "\n\n# House rules\n\nOnly mine.\n"


def test_upgrade_keeps_user_file_bytes_and_its_line_ending(tmp: Path) -> None:
    repo = cursor_consumer(tmp / "crlf")
    original = b"# Mine\r\nKeep me.\r\n"
    (repo / "CLAUDE.md").write_bytes(original)
    upgrade(repo)
    data = (repo / "CLAUDE.md").read_bytes()
    assert data.startswith(original) and not re.search(rb"(?<!\r)\n", data), data
    text = data.decode()
    assert text.index(IMPORT) < text.index(ADAPTER_NOTE) < text.index(RULE_NOTE)


def test_upgrade_does_not_delete_what_it_cannot_move(tmp: Path) -> None:
    # An adapter without its project markers: its notes cannot be found, so the folder stays for a human.
    repo = cursor_consumer(tmp / "no-markers")
    adapter = repo / ".cursor" / "skills" / f"10x-{SLUG}" / "SKILL.md"
    adapter.write_text("# my own adapter, markers deleted\n")
    result = upgrade(repo, check=False)
    assert result.returncode == 2 and adapter.read_text() == "# my own adapter, markers deleted\n"
    assert ".cursor/skills/10x-jarvis/SKILL.md" in (repo / "context" / "upgrade-review.md").read_text()
    assert RULE_NOTE in (repo / "CLAUDE.md").read_text() and not (repo / ".cursor" / "rules" / f"{SLUG}-project.mdc").exists()
    # Extra files in the adapter folder are not the pack's: they stay and are listed.
    repo = cursor_consumer(tmp / "extra-file")
    extra = repo / ".cursor" / "skills" / f"10x-{SLUG}" / "extra.md"
    extra.write_text("mine\n")
    result = upgrade(repo)
    assert extra.read_text() == "mine\n" and ".cursor/skills/10x-jarvis/extra.md" in result.stdout
    assert not (repo / ".cursor" / "skills" / f"10x-{SLUG}" / "SKILL.md").exists()
    # A slug whose file names would point outside .cursor/: those files are not looked for, and the
    # review file says what to do by hand. The files named after the old slug are not the pack's now.
    repo = cursor_consumer(tmp / "odd-slug")
    config = read_config(repo)
    config["slug"] = "../../x"
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
    before = snapshot(repo)
    assert upgrade(repo, check=False).returncode == 2
    assert all((repo / rel).exists() for rel in before if rel.startswith(".cursor/") and "graft" not in rel and "mcp" not in rel)
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert "'../../x'" in review and "x-project.mdc" in review and "by hand" in review, review


def test_upgrade_accepts_any_slug_the_old_init_accepted(tmp: Path) -> None:
    # No Cursor layout: the slug is never turned into a path, so it cannot fail the run.
    repo = git_repo(tmp / "space-no-cursor")
    result = run([sys.executable, str(INIT), "--target", str(repo), "--slug", "my repo"])
    assert result.returncode == 0, result.stdout + result.stderr
    result = upgrade(repo, check=False)
    assert result.returncode == 0 and not (repo / "context" / "upgrade-review.md").exists(), result.stdout + result.stderr


def test_upgrade_keeps_a_cursorignore_the_pack_did_not_write(tmp: Path) -> None:
    # What the old init wrote goes, even with trailing spaces and extra newlines.
    repo = cursor_consumer(tmp / "pack-written")
    (repo / ".cursorignore").write_text(legacy("cursorignore.tmpl").replace("graft/.cache/", "graft/.cache/  ") + "\n\n")
    upgrade(repo)
    assert not (repo / ".cursorignore").exists()
    # A file the user wrote stays, and is listed with the other leftovers.
    repo = cursor_consumer(tmp / "user-authored")
    mine = legacy("cursorignore.tmpl") + "!/vendor/\n"
    (repo / ".cursorignore").write_text(mine)
    result = upgrade(repo)
    assert (repo / ".cursorignore").read_text() == mine and ".cursorignore" in result.stdout, result.stdout
    # A work clone where git tracks it: the team's file, even with the pack's text. git sees no change to it.
    repo = cursor_consumer(tmp / "team-tracked", "work")
    assert run(["git", "add", "-f", ".cursorignore"], cwd=repo).returncode == 0
    commit_all(repo)
    assert run(["git", "status", "--porcelain"], cwd=repo).stdout == ""
    team = (repo / ".cursorignore").read_bytes()
    result = upgrade(repo)
    assert (repo / ".cursorignore").read_bytes() == team and ".cursorignore" in result.stdout, result.stdout
    assert run(["git", "status", "--porcelain", "--", ".cursorignore"], cwd=repo).stdout == ""


def test_upgrade_does_not_silently_delete_an_edited_rule(tmp: Path) -> None:
    engineering = f".cursor/rules/{SLUG}-ai-native-engineering.mdc"
    # Edited in place: kept, and the review file says what to do.
    repo = cursor_consumer(tmp / "edited")
    edited = legacy("always-apply.mdc.tmpl").replace("One skill per turn.", "Two skills per turn.")
    (repo / engineering).write_text(edited)
    result = upgrade(repo, check=False)
    assert result.returncode == 2 and (repo / engineering).read_text() == edited, result.stdout
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert f"`{engineering}`" in review and "matches no released version" in review, review
    assert not (repo / ".cursor" / "rules" / f"{SLUG}-project.mdc").exists() and RULE_NOTE in (repo / "CLAUDE.md").read_text()
    # Text added after the pack's: that text is a note, so it moves like the project rule's, and the rule goes.
    repo = cursor_consumer(tmp / "appended")
    (repo / engineering).write_text(legacy("always-apply.mdc.tmpl") + "\nUse pnpm, not npm.\n")
    upgrade(repo)
    text = (repo / "CLAUDE.md").read_text()
    assert not (repo / engineering).exists() and text.count("Use pnpm, not npm.") == 1 and text.index(IMPORT) < text.index("pnpm")
    assert "10x-engineer" not in text
    # The same for the rule v1.0.0-v1.2.0 shipped.
    repo = cursor_consumer(tmp / "v1-appended")
    (repo / engineering).write_text(legacy("always-apply.v1.mdc.tmpl") + "\nUse pnpm, not npm.\n")
    upgrade(repo)
    text = (repo / "CLAUDE.md").read_text()
    assert not (repo / engineering).exists() and text.count("Use pnpm, not npm.") == 1, text
    # graft.mdc edited: kept and listed.
    repo = cursor_consumer(tmp / "graft-edited")
    graft = legacy("graft.mdc") + "\nOur graft notes.\n"
    (repo / ".cursor" / "rules" / "graft.mdc").write_text(graft)
    result = upgrade(repo)
    assert (repo / ".cursor" / "rules" / "graft.mdc").read_text() == graft and ".cursor/rules/graft.mdc" in result.stdout


def test_upgrade_on_real_old_init_output(tmp: Path) -> None:
    """Generate the consumer with the init at 091e288, then run today's upgrade on it."""
    if not have_commit(OLD_COMMIT):
        return
    old = tmp / "old-pack"
    old_init = old_init_at(OLD_COMMIT, old)
    for name in ("cursorignore.tmpl", "graft.mdc", "always-apply.mdc.tmpl"):
        assert (LEGACY / name).read_bytes() == (old / "skills/ai-native-init/templates/protocol" / name).read_bytes(), name
    for clone, slug in (("personal", "jarvis"), ("work", "my repo")):
        repo = git_repo(tmp / clone)
        (repo / ".gitignore").write_text("node_modules/\n")
        args = ["--clone", clone, "--tools", "graft,github", "--packs", "all", "--github-repo", "HoeZey/jarvis"]
        result = run([sys.executable, str(old_init), "--target", str(repo), "--slug", slug, *args])
        assert result.returncode == 0, result.stdout + result.stderr
        # The old upgrade too, as a consumer that kept up would have run it.
        assert run([sys.executable, str(old_init), "--target", str(repo), "--slug", slug, "--upgrade"]).returncode == 0
        adapter = repo / ".cursor" / "skills" / f"10x-{slug}" / "SKILL.md"
        adapter.write_text(adapter.read_text().replace("<!-- ai-native:project:end -->", f"\n{ADAPTER_NOTE}\n<!-- ai-native:project:end -->"))
        rule = repo / ".cursor" / "rules" / f"{slug}-project.mdc"
        rule.write_text(rule.read_text() + f"\n{RULE_NOTE}\n")
        for rel, data in FOREIGN_CURSOR_FILES.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_bytes(data)
        commit_all(repo)
        before_git = git_state(repo)
        result = upgrade(repo)
        text = (repo / user_file_of(clone)).read_text()
        assert text.index(IMPORT) < text.index(ADAPTER_NOTE) < text.index(RULE_NOTE), (clone, text)
        assert "Freeform conventions" not in text and "10x-engineer" not in text, (clone, text)
        for rel in (
            f".cursor/rules/{slug}-ai-native-engineering.mdc", f".cursor/rules/{slug}-project.mdc",
            ".cursor/rules/graft.mdc", ".cursorignore", f".cursor/skills/10x-{slug}", ".cursor/mcp.json",
        ):
            assert not (repo / rel).exists(), (clone, rel, result.stdout)
        for rel, data in FOREIGN_CURSOR_FILES.items():
            assert (repo / rel).read_bytes() == data and rel in result.stdout, (clone, rel)
        assert not (repo / "context" / "upgrade-review.md").exists(), clone
        assert git_state(repo) == before_git, clone
        config = read_config(repo)
        assert "packs" not in config and "graft" not in config["tools"], config
        if clone == "work":
            assert "AI-native (generated" not in (repo / ".gitignore").read_text()
            assert is_ignored(repo, "context/INDEX.md")
        first = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == first, f"second run ({clone})"


def test_upgrade_on_v1_init_output(tmp: Path) -> None:
    """A consumer made by the v1.2.0 init that never ran the 2.0 upgrade: its pre-2.0 rule is the pack's, so it goes."""
    if not all(have_commit(commit) for commit in V1_RELEASES.values()):
        return
    templates = "skills/ai-native-init/templates/protocol"
    for tag, commit in V1_RELEASES.items():
        for legacy_name, name in (
            ("always-apply.v1.mdc.tmpl", "always-apply.mdc.tmpl"), ("graft.mdc", "graft.mdc"),
            ("cursorignore.tmpl", "cursorignore.tmpl"),
        ):
            shipped = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:{templates}/{name}"], capture_output=True)
            assert shipped.returncode == 0 and shipped.stdout == (LEGACY / legacy_name).read_bytes(), (tag, name)
    old_init = old_init_at(V1_RELEASES["v1.2.0"], tmp / "v1.2.0-pack")
    for clone in ("personal", "work"):
        repo = git_repo(tmp / clone)
        (repo / ".gitignore").write_text("node_modules/\n")
        args = ["--clone", clone, "--tools", "graft,github", "--packs", "all", "--github-repo", "HoeZey/jarvis"]
        result = run([sys.executable, str(old_init), "--target", str(repo), "--slug", SLUG, *args])
        assert result.returncode == 0, result.stdout + result.stderr
        engineering = repo / ".cursor" / "rules" / f"{SLUG}-ai-native-engineering.mdc"
        assert "multi-agent-implement" not in engineering.read_text(), "fixture must hold the pre-2.0 rule"
        commit_all(repo)
        result = upgrade(repo, check=False)
        assert result.returncode == 0, (clone, result.stdout + result.stderr)
        assert not (repo / "context" / "upgrade-review.md").exists(), clone
        for rel in (
            f".cursor/rules/{SLUG}-ai-native-engineering.mdc", f".cursor/rules/{SLUG}-project.mdc",
            ".cursor/rules/graft.mdc", ".cursorignore", f".cursor/skills/10x-{SLUG}", ".cursor",
        ):
            assert not (repo / rel).exists(), (clone, rel, result.stdout)
        text = (repo / user_file_of(clone)).read_text()
        assert "Freeform conventions" not in text and "10x-engineer" not in text, (clone, text)


def test_upgrade_skill_text_names_only_the_cursor_paths_it_deletes(tmp: Path) -> None:
    skill = (ROOT / "skills" / "ai-native-upgrade" / "SKILL.md").read_text()
    deleted = (
        ".cursor/rules/<slug>-ai-native-engineering.mdc", ".cursor/rules/<slug>-project.mdc", ".cursor/rules/graft.mdc",
        ".cursorignore", ".cursor/skills/10x-<slug>/", ".cursor/mcp.json",
    )
    for path in deleted:
        assert f"`{path}`" in skill, f"upgrade's skill text must name {path}"
        skill = skill.replace(path, "")
    stray = [line for line in skill.splitlines() if CURSOR_TERMS.search(line) or "cursor" in line.lower()]
    assert not stray, stray


# --- Hand-ported Claude layout (Quota-shaped) --------------------------------
# No released pack wrote `.claude/`: the owner ported the Cursor files by hand. The contract
# (PRD "Upgrade") names three things, and the shape below is what the fixtures assume of them:
#   .claude/rules/<slug>-ai-native-engineering.md  the pack's rule, without its front matter, its
#                                                  `.cursor/rules/*.mdc` paths turned into `.claude/rules/*.md`
#   .claude/skills/10x-<slug>/SKILL.md             the adapter, with the same project-region markers
#   .claude/skills/<catalog skill>/                a copy of each catalog skill
# test_upgrade_on_a_real_old_init_output_ported_by_hand makes the first two from the real old init.
QUOTA = "quota"
PORTED_NOTE = "Quota invoices round to 0.05 EUR."
OWN_CLAUDE_FILES = {
    ".claude/skills/quota-deploy/SKILL.md": b"---\nname: quota-deploy\ndescription: Deploy Quota.\n---\nRun `make deploy`.\n",
    ".claude/skills/quota-deploy/deploy.sh": b"#!/bin/sh\nmake deploy\n",
    ".claude/skills/release-notes/SKILL.md": b"---\nname: release-notes\ndescription: Draft release notes.\n---\nList merged PRs.\n",
    ".claude/commands/ship.md": b"ship it\n",
    ".claude/rules/team-style.md": b"Use tabs.\n",
    ".claude/settings.json": b'{"permissions": {"allow": ["Bash(make:*)"]}}\n',
}
def upgrade_module():
    spec = importlib.util.spec_from_file_location("ai_native_upgrade", UPGRADE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def catalog_names() -> list[str]:
    """Every skill name the catalog has shipped, as upgrade.py lists them (checked against skills/ and git history)."""
    return sorted(upgrade_module().CATALOG_SKILLS)


def old_skill_md(name: str) -> str:
    """The last SKILL.md git has for a catalog skill no longer under skills/, or a stand-in without that history."""
    path = f"skills/{name}/SKILL.md"
    last = run(["git", "-C", str(ROOT), "log", "-1", "--format=%H", "HEAD", "--", path]).stdout.strip()
    shown = run(["git", "-C", str(ROOT), "show", f"{last}^:{path}"]) if last else None
    if shown is not None and shown.returncode == 0:
        return shown.stdout
    return f"---\nname: {name}\ndescription: Old copy.\n---\nOld.\n"


def ported_rule(clone: str, template: str = "always-apply.mdc.tmpl", *, slug: str = QUOTA, front_matter: bool = False) -> str:
    text = legacy(template, clone, slug=slug)
    text = text if front_matter else text.split("---\n", 2)[2].lstrip("\n")
    return text.replace(".cursor/rules/", ".claude/rules/").replace("-project.mdc", "-project.md")


def ported_adapter(notes: str, slug: str = QUOTA) -> str:
    return (
        f"---\nname: 10x-{slug}\ndescription: >-\n  Maps 10x skills onto this repo.\n---\n\n"
        f"<!-- ai-native:generated:begin -->\n# {slug.title()} adapter\n\nAdapter. Not a second 10x.\n"
        "<!-- ai-native:generated:end -->\n\n"
        f"<!-- ai-native:project:begin -->{notes}<!-- ai-native:project:end -->\n"
    )


def claude_layout(
    repo: Path,
    clone: str = "personal",
    slug: str = QUOTA,
    *,
    adapter_notes: str = f"\n{PORTED_NOTE}\n",
    rule: str | None = None,
    own: bool = True,
    copies: bool = True,
) -> None:
    """Write the hand-ported `.claude/` files into a repo."""
    claude = repo / ".claude"
    (claude / "rules").mkdir(parents=True, exist_ok=True)
    (claude / "rules" / f"{slug}-ai-native-engineering.md").write_text(rule if rule is not None else ported_rule(clone, slug=slug))
    (claude / "skills" / f"10x-{slug}").mkdir(parents=True)
    (claude / "skills" / f"10x-{slug}" / "SKILL.md").write_text(ported_adapter(adapter_notes, slug))
    if copies:
        for name in catalog_names():
            source = ROOT / "skills" / name
            if source.is_dir():
                shutil.copytree(source, claude / "skills" / name, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                (claude / "skills" / name).mkdir(parents=True)
                (claude / "skills" / name / "SKILL.md").write_text(old_skill_md(name))
    if own:
        for rel, data in OWN_CLAUDE_FILES.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_bytes(data)


def quota_consumer(repo: Path, clone: str = "personal", **layout) -> Path:
    """A committed Quota-shaped repo: the old pack's config and ignores, and the files ported by hand to `.claude/`."""
    git_repo(repo)
    entries = OLD_GITIGNORE_BLOCK + (OLD_WORK_GITIGNORE_ENTRIES if clone == "work" else [])
    (repo / ".gitignore").write_text("\n".join(["node_modules/", "", *entries]) + "\n")
    config = {
        "pack": "1.4.0", "packs": ["all"], "root": "context", "layout": "features", "clone": clone,
        "default_branch": "main", "slug": QUOTA, "board": "markdown", "tools": ["graft", "github"],
        "index_keys": "none", "decision_policy": "preliminary_until_feature_merge",
        "quota_note": "keep-me", "github_repo": "HoeZey/quota",
    }
    (repo / "context").mkdir()
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config, indent=2) + "\n")
    claude_layout(repo, clone, **layout)
    commit_all(repo)
    return repo


def listed(stdout: str) -> set[str]:
    """The paths under the 'left in place under .claude/' heading."""
    lines = stdout.splitlines()
    head = next((i for i, line in enumerate(lines) if line.startswith("left in place under .claude/")), None)
    found = set()
    for line in lines[head + 1 :] if head is not None else []:
        if not line.startswith("  "):
            break
        found.add(line.strip())
    return found


def test_upgrade_moves_a_hand_ported_layout(tmp: Path) -> None:
    released = json.loads((ROOT / ".release-please-manifest.json").read_text())["."]
    for clone in ("personal", "work"):
        repo = quota_consumer(tmp / clone, clone)
        own_before = {rel: (repo / rel).read_bytes() for rel in OWN_CLAUDE_FILES}
        before_git = git_state(repo)
        result = upgrade(repo)
        # The notes sit under the import, once, in the file the user owns. The pack's template text is not a note.
        text = (repo / user_file_of(clone)).read_text()
        assert text.index(IMPORT) < text.index(PORTED_NOTE) and text.count(PORTED_NOTE) == 1, text
        assert "Adapter. Not a second 10x" not in text and "10x-engineer" not in text, text
        assert not (repo / ("CLAUDE.local.md" if clone == "personal" else "CLAUDE.md")).exists()
        # The pack rule, `10x-<slug>`, and every copied catalog skill are gone.
        assert not (repo / ".claude" / "rules" / f"{QUOTA}-ai-native-engineering.md").exists()
        assert not (repo / ".claude" / "skills" / f"10x-{QUOTA}").exists()
        assert len(catalog_names()) > 15
        for name in catalog_names():
            assert not (repo / ".claude" / "skills" / name).exists(), (clone, name)
        # The repo's own files are untouched, and listed. Nothing that went is listed.
        assert {rel: (repo / rel).read_bytes() for rel in OWN_CLAUDE_FILES} == own_before, clone
        assert listed(result.stdout) == set(OWN_CLAUDE_FILES), (clone, result.stdout)
        # Config migrated, nothing committed or staged, no review needed.
        config = read_config(repo)
        assert "packs" not in config and config["tools"] == ["github"] and config["pack"] == released != "1.4.0", config
        assert config["quota_note"] == "keep-me"
        assert git_state(repo) == before_git, f"upgrade must not commit or stage ({clone})"
        assert not (repo / "context" / "upgrade-review.md").exists(), clone
        assert (repo / "CLAUDE.10x.md").is_file()
        if clone == "work":
            assert "AI-native (generated" not in (repo / ".gitignore").read_text()
            assert is_ignored(repo, "context/INDEX.md") and is_ignored(repo, "CLAUDE.local.md")
        # A second run changes nothing.
        first = snapshot(repo)
        again = upgrade(repo)
        assert snapshot(repo) == first and git_state(repo) == before_git, f"second run ({clone})"
        assert listed(again.stdout) == set(), "a repo with no hand-ported layout left lists nothing"


def test_upgrade_empties_a_claude_folder_the_port_filled(tmp: Path) -> None:
    repo = quota_consumer(tmp / "only-pack-files", own=False)
    result = upgrade(repo)
    assert not (repo / ".claude").exists(), result.stdout
    assert PORTED_NOTE in (repo / "CLAUDE.md").read_text()
    assert not any("left in place" in line for line in result.stdout.splitlines())


def test_upgrade_recognises_each_form_of_the_ported_rule(tmp: Path) -> None:
    rule = f".claude/rules/{QUOTA}-ai-native-engineering.md"
    cases = {
        "with-front-matter": ported_rule("personal", front_matter=True),
        "unported-with-front-matter": legacy("always-apply.mdc.tmpl", slug=QUOTA),
        "paths-not-ported": legacy("always-apply.mdc.tmpl", slug=QUOTA).split("---\n", 2)[2],
        "v1": ported_rule("personal", "always-apply.v1.mdc.tmpl"),
        "trailing-spaces": ported_rule("personal").replace("One skill per turn.", "One skill per turn.  ") + "\n\n",
        "crlf": ported_rule("personal").replace("\n", "\r\n"),
    }
    for name, body in cases.items():
        repo = quota_consumer(tmp / name)
        (repo / rule).write_bytes(body.encode())  # bytes, so the CRLF case keeps its line endings
        result = upgrade(repo, check=False)
        assert result.returncode == 0 and not (repo / rule).exists(), (name, result.stdout, result.stderr)
        assert "Adapter. Not a second 10x" not in (repo / "CLAUDE.md").read_text() and "10x-engineer" not in (repo / "CLAUDE.md").read_text()
    # Text added after the pack's is a note: it moves under the import, once, and the rule goes.
    repo = quota_consumer(tmp / "appended", rule=ported_rule("personal") + "\nUse pnpm, not npm.\n")
    upgrade(repo)
    text = (repo / "CLAUDE.md").read_text()
    assert not (repo / rule).exists() and text.count("Use pnpm, not npm.") == 1 and text.index(IMPORT) < text.index("pnpm"), text
    assert "10x-engineer" not in text


def test_upgrade_keeps_what_is_not_recognisably_the_pack_s(tmp: Path) -> None:
    rule = f".claude/rules/{QUOTA}-ai-native-engineering.md"
    # A rule edited in the middle is the owner's: kept, with a note in the review file. The notes still move.
    repo = quota_consumer(tmp / "edited-rule", rule=ported_rule("personal").replace("One skill per turn.", "Two skills per turn."))
    edited = (repo / rule).read_text()
    result = upgrade(repo, check=False)
    assert result.returncode == 2 and (repo / rule).read_text() == edited, result.stdout
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert f"`{rule}`" in review and "matches no released version" in review, review
    assert PORTED_NOTE in (repo / "CLAUDE.md").read_text() and not (repo / ".claude" / "skills" / f"10x-{QUOTA}").exists()
    assert rule in listed(result.stdout), "a kept file is listed with the others"
    assert not (repo / ".claude" / "skills" / "tdd").exists(), "the rest of the migration still ran"
    again = upgrade(repo, check=False)
    assert again.returncode == 2 and (repo / "context" / "upgrade-review.md").read_text() == review, "a rerun says the same"
    # An adapter whose project markers are gone: its notes cannot be found, so it stays.
    repo = quota_consumer(tmp / "no-markers")
    adapter = repo / ".claude" / "skills" / f"10x-{QUOTA}" / "SKILL.md"
    adapter.write_text("# my own adapter, markers deleted\n")
    result = upgrade(repo, check=False)
    assert result.returncode == 2 and adapter.read_text() == "# my own adapter, markers deleted\n"
    assert f".claude/skills/10x-{QUOTA}/SKILL.md" in (repo / "context" / "upgrade-review.md").read_text()
    assert not (repo / rule).exists()
    # Extra files in the adapter folder are the owner's: they stay and are listed.
    repo = quota_consumer(tmp / "extra-file")
    extra = repo / ".claude" / "skills" / f"10x-{QUOTA}" / "extra.md"
    extra.write_text("mine\n")
    result = upgrade(repo)
    assert extra.read_text() == "mine\n" and f".claude/skills/10x-{QUOTA}/extra.md" in listed(result.stdout)
    assert not (repo / ".claude" / "skills" / f"10x-{QUOTA}" / "SKILL.md").exists()
    # A symlinked rule or adapter is not the pack's file.
    repo = quota_consumer(tmp / "linked-rule")
    (repo / rule).unlink()
    (repo / rule).symlink_to(repo / "CLAUDE.md")
    (repo / "CLAUDE.md").write_text("mine\n")
    result = upgrade(repo, check=False)
    assert result.returncode == 2 and (repo / rule).is_symlink() and "is a symlink" in (repo / "context" / "upgrade-review.md").read_text()


def test_upgrade_deletes_a_catalog_folder_only_when_it_is_that_skill(tmp: Path) -> None:
    def rename(repo: Path) -> None:
        (repo / ".claude/skills/qa/SKILL.md").write_text("---\nname: our-qa\ndescription: ours\n---\nOurs.\n")

    def no_skill_md(repo: Path) -> None:
        (repo / ".claude/skills/qa/SKILL.md").unlink()

    def no_front_matter(repo: Path) -> None:
        (repo / ".claude/skills/qa/SKILL.md").write_text("# QA\nNo front matter.\n")

    def link_inside(repo: Path) -> None:
        target = repo.parent / f"{repo.name}-notes.md"
        target.write_text("outside the repo\n")
        (repo / ".claude/skills/qa/notes.md").symlink_to(target)

    def skill_md_link(repo: Path) -> None:
        skill = repo / ".claude/skills/qa/SKILL.md"
        (repo / ".claude/skills/qa/real.md").write_bytes(skill.read_bytes())
        skill.unlink()
        skill.symlink_to("real.md")

    def folder_link(repo: Path) -> None:
        shutil.rmtree(repo / ".claude/skills/qa")
        outside = repo.parent / f"{repo.name}-global-qa"
        outside.mkdir()
        (outside / "SKILL.md").write_text("---\nname: qa\n---\nGlobal.\n")
        (repo / ".claude/skills/qa").symlink_to(outside)

    reasons = {
        rename: "does not say `name: qa`",
        no_skill_md: "has no SKILL.md",
        no_front_matter: "does not say `name: qa`",
        link_inside: "holds a symlink",
        skill_md_link: "its SKILL.md is a symlink",
        folder_link: "it is a symlink",
    }
    for fixture in (rename, no_skill_md, no_front_matter, link_inside, skill_md_link, folder_link):
        repo = quota_consumer(tmp / fixture.__name__)
        fixture(repo)
        before = {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/skills/qa/")}
        result = upgrade(repo, check=False)
        name = fixture.__name__
        assert result.returncode == 2, (name, result.stdout, result.stderr)
        review = (repo / "context" / "upgrade-review.md").read_text()
        assert "`.claude/skills/qa/`" in review and "catalog skill `qa`" in review, (name, review)
        assert reasons[fixture] in review, (name, review)
        assert (repo / ".claude/skills/qa").is_symlink() or (repo / ".claude/skills/qa").is_dir(), name
        assert {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/skills/qa/")} == before, name
        assert not (repo / ".claude/skills/tdd").exists(), f"{name}: the other copies still go"
        if fixture is folder_link:
            assert (repo.parent / f"{repo.name}-global-qa" / "SKILL.md").read_text() == "---\nname: qa\n---\nGlobal.\n"
        again = upgrade(repo, check=False)
        assert again.returncode == 2 and (repo / "context" / "upgrade-review.md").read_text() == review, f"{name}: rerun"


def test_upgrade_leaves_own_skills_alone_without_a_hand_ported_layout(tmp: Path) -> None:
    # A repo's own skill can share a catalog name. With no pack rule and no `10x-<slug>` there is nothing to migrate.
    repo = git_repo(tmp / "own-review")
    init(repo)
    own = {
        ".claude/skills/review/SKILL.md": b"---\nname: review\ndescription: Our own review checklist.\n---\nOurs.\n",
        ".claude/skills/qa/SKILL.md": b"---\nname: qa\ndescription: Our QA.\n---\nOurs.\n",
        ".claude/settings.json": b"{}\n",
    }
    for rel, data in own.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(data)
    before = snapshot(repo)
    result = upgrade(repo)
    assert {rel: (repo / rel).read_bytes() for rel in own} == own and "left in place under .claude/" not in result.stdout
    assert {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/")} == {rel: before[rel] for rel in own}
    assert not (repo / "context" / "upgrade-review.md").exists()


def test_upgrade_moves_both_layouts_when_a_repo_has_both(tmp: Path) -> None:
    repo = cursor_consumer(tmp / "both")
    claude_layout(repo, slug=SLUG, adapter_notes=f"\n{PORTED_NOTE}\n", rule=ported_rule("personal", slug=SLUG))
    commit_all(repo)
    before_git = git_state(repo)
    result = upgrade(repo)
    text = (repo / "CLAUDE.md").read_text()
    for note in (ADAPTER_NOTE, RULE_NOTE, PORTED_NOTE):
        assert text.count(note) == 1 and text.index(IMPORT) < text.index(note), (note, text)
    assert not (repo / ".cursor" / "rules" / f"{SLUG}-ai-native-engineering.mdc").exists()
    assert not (repo / ".cursor" / "skills" / f"10x-{SLUG}").exists() and not (repo / ".claude" / "skills" / f"10x-{SLUG}").exists()
    assert not (repo / ".claude" / "rules" / f"{SLUG}-ai-native-engineering.md").exists()
    for rel in FOREIGN_CURSOR_FILES:
        assert rel in result.stdout
    assert listed(result.stdout) == set(OWN_CLAUDE_FILES)
    assert git_state(repo) == before_git
    first = snapshot(repo)
    upgrade(repo)
    assert snapshot(repo) == first
    # The same notes in both adapters are added once.
    repo = cursor_consumer(tmp / "same-note")
    claude_layout(repo, slug=SLUG, adapter_notes=f"\n{ADAPTER_NOTE}\n", rule=ported_rule("personal", slug=SLUG))
    upgrade(repo)
    assert (repo / "CLAUDE.md").read_text().count(ADAPTER_NOTE) == 1


def test_upgrade_does_not_follow_a_symlinked_claude_folder(tmp: Path) -> None:
    # `.claude/skills` points at a folder outside the repo (a shared one): nothing in it is deleted.
    repo = quota_consumer(tmp / "linked-skills")
    shared = tmp / "shared-skills"
    shutil.move(str(repo / ".claude" / "skills"), str(shared))
    (repo / ".claude" / "skills").symlink_to(shared)
    before = {path.relative_to(shared).as_posix(): path.read_bytes() for path in shared.rglob("*") if path.is_file()}
    rule = repo / ".claude" / "rules" / f"{QUOTA}-ai-native-engineering.md"
    kept = rule.read_bytes()
    result = upgrade(repo, check=False)
    assert result.returncode == 2, result.stdout + result.stderr
    assert {path.relative_to(shared).as_posix(): path.read_bytes() for path in shared.rglob("*") if path.is_file()} == before
    assert rule.read_bytes() == kept and PORTED_NOTE not in (repo / "CLAUDE.md").read_text()
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert "`.claude/skills` is a symlink" in review and "by hand" in review, review


def test_upgrade_lists_a_claude_worktrees_folder_as_one_entry(tmp: Path) -> None:
    repo = quota_consumer(tmp / "worktrees")
    for name in ("one", "two"):
        (repo / ".claude" / "worktrees" / name / "src").mkdir(parents=True)
        (repo / ".claude" / "worktrees" / name / "src" / "app.py").write_text("print(1)\n")
    result = upgrade(repo)
    assert listed(result.stdout) == set(OWN_CLAUDE_FILES) | {".claude/worktrees"}, result.stdout
    assert (repo / ".claude" / "worktrees" / "one" / "src" / "app.py").read_text() == "print(1)\n"


def test_upgrade_does_not_look_for_a_slug_that_is_not_a_file_name(tmp: Path) -> None:
    repo = quota_consumer(tmp / "odd-slug")
    config = read_config(repo)
    config["slug"] = "../../x"
    (repo / "context" / ".ai-native.yml").write_text(json.dumps(config))
    claude_before = {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/")}
    result = upgrade(repo, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/")} == claude_before


def test_upgrade_on_a_real_old_init_output_ported_by_hand(tmp: Path) -> None:
    """Generate the repo with the init at 091e288, then port its rule and adapter to `.claude/` the way the fixtures assume."""
    if not have_commit(OLD_COMMIT):
        return
    old_init = old_init_at(OLD_COMMIT, tmp / "old-pack")
    for clone in ("personal", "work"):
        repo = git_repo(tmp / clone)
        (repo / ".gitignore").write_text("node_modules/\n")
        args = ["--clone", clone, "--tools", "graft,github", "--packs", "all", "--github-repo", "HoeZey/quota"]
        result = run([sys.executable, str(old_init), "--target", str(repo), "--slug", QUOTA, *args])
        assert result.returncode == 0, result.stdout + result.stderr
        cursor = repo / ".cursor"
        adapter = (cursor / "skills" / f"10x-{QUOTA}" / "SKILL.md").read_text()
        adapter = adapter.replace("<!-- ai-native:project:end -->", f"\n{PORTED_NOTE}\n<!-- ai-native:project:end -->")
        ported = (cursor / "rules" / f"{QUOTA}-ai-native-engineering.mdc").read_text()
        ported = ported.split("---\n", 2)[2].lstrip("\n").replace(".cursor/rules/", ".claude/rules/").replace("-project.mdc", "-project.md")
        shutil.rmtree(cursor)
        (repo / ".cursorignore").unlink()
        (repo / ".claude" / "rules").mkdir(parents=True)
        (repo / ".claude" / "rules" / f"{QUOTA}-ai-native-engineering.md").write_text(ported)
        (repo / ".claude" / "skills" / f"10x-{QUOTA}").mkdir(parents=True)
        (repo / ".claude" / "skills" / f"10x-{QUOTA}" / "SKILL.md").write_text(adapter)
        (repo / ".claude" / "skills" / "release-notes").mkdir()
        (repo / ".claude" / "skills" / "release-notes" / "SKILL.md").write_bytes(OWN_CLAUDE_FILES[".claude/skills/release-notes/SKILL.md"])
        commit_all(repo)
        before_git = git_state(repo)
        result = upgrade(repo, check=False)
        assert result.returncode == 0, (clone, result.stdout + result.stderr)
        text = (repo / user_file_of(clone)).read_text()
        assert text.index(IMPORT) < text.index(PORTED_NOTE) and "Adapter. Not a second 10x" not in text, (clone, text)
        assert "10x-engineer" not in text, text
        assert sorted(path.relative_to(repo).as_posix() for path in (repo / ".claude").rglob("*") if path.is_file()) == [
            ".claude/skills/release-notes/SKILL.md"
        ], clone
        assert listed(result.stdout) == {".claude/skills/release-notes/SKILL.md"}, result.stdout
        assert git_state(repo) == before_git and not (repo / "context" / "upgrade-review.md").exists(), clone
        first = snapshot(repo)
        upgrade(repo)
        assert snapshot(repo) == first, f"second run ({clone})"


def test_upgrade_skill_text_names_the_hand_ported_paths(tmp: Path) -> None:
    skill = (ROOT / "skills" / "ai-native-upgrade" / "SKILL.md").read_text()
    for path in (".claude/rules/<slug>-ai-native-engineering.md", ".claude/skills/10x-<slug>/", ".claude/skills/<name>/"):
        assert f"`{path}`" in skill, f"upgrade's skill text must name {path}"


def test_catalog_skill_names_cover_every_skill_the_catalog_shipped(tmp: Path) -> None:
    names = set(upgrade_module().CATALOG_SKILLS)
    here = {path.name for path in (ROOT / "skills").iterdir() if (path / "SKILL.md").is_file()}
    assert here <= names, f"add {sorted(here - names)} to CATALOG_SKILLS in upgrade.py"
    assert {"long-running", "scrum-master", "10x-engineer", "code-review"} <= names, sorted(names)
    if not have_commit(OLD_COMMIT):
        return
    log = run(["git", "-C", str(ROOT), "log", "HEAD", "--diff-filter=A", "--name-only", "--format=", "--", "skills/*/SKILL.md"])
    assert log.returncode == 0, log.stderr
    ever = {line.split("/")[1] for line in log.stdout.split() if re.fullmatch(r"skills/[^/]+/SKILL\.md", line)}
    assert len(ever) > 20 and ever <= names, f"add {sorted(ever - names)} to CATALOG_SKILLS in upgrade.py"


def test_upgrade_refuses_to_run_from_inside_the_target_s_claude_folder(tmp: Path) -> None:
    # The hand port copied the catalog into `.claude/skills/`, upgrade included. Run from there, it would take its
    # own folder for a catalog copy: it changes nothing and says why.
    repo = quota_consumer(tmp / "vendored")
    vendored = repo / ".claude" / "skills" / "ai-native-upgrade" / "scripts" / "upgrade.py"
    assert vendored.is_file()
    before = snapshot(repo)
    result = run([sys.executable, str(vendored), "--target", str(repo)])
    assert result.returncode == 2, result.stdout + result.stderr
    review = (repo / "context" / "upgrade-review.md").read_text()
    assert "`.claude/skills/ai-native-upgrade/scripts/upgrade.py`" in review and "did not change anything" in review, review
    after = snapshot(repo)
    del after["context/upgrade-review.md"]
    assert after == before, "a refused run changes nothing"


def test_upgrade_from_a_copy_next_to_other_skills_keeps_the_repo_s_skills(tmp: Path) -> None:
    # A copy of upgrade whose folder also holds skills named like the repo's own: those are not catalog names.
    vendor = tmp / "vendor" / "skills"
    for name in ("ai-native-init", "ai-native-upgrade"):
        shutil.copytree(ROOT / "skills" / name, vendor / name, ignore=shutil.ignore_patterns("__pycache__"))
    for rel, data in OWN_CLAUDE_FILES.items():
        if rel.startswith(".claude/skills/"):
            (vendor / rel[len(".claude/skills/") :]).parent.mkdir(parents=True, exist_ok=True)
            (vendor / rel[len(".claude/skills/") :]).write_bytes(data)
    repo = quota_consumer(tmp / "repo")
    own_before = {rel: (repo / rel).read_bytes() for rel in OWN_CLAUDE_FILES}
    result = run([sys.executable, str(vendor / "ai-native-upgrade" / "scripts" / "upgrade.py"), "--target", str(repo)])
    assert result.returncode == 0, result.stdout + result.stderr
    assert {rel: (repo / rel).read_bytes() for rel in OWN_CLAUDE_FILES} == own_before
    assert listed(result.stdout) == set(OWN_CLAUDE_FILES), result.stdout
    for name in catalog_names():
        assert not (repo / ".claude" / "skills" / name).exists(), name


def test_upgrade_keeps_reporting_a_kept_catalog_folder_on_later_runs(tmp: Path) -> None:
    repo = quota_consumer(tmp / "rerun")
    qa = repo / ".claude" / "skills" / "qa"
    (qa / "SKILL.md").write_text("---\nname: our-qa\ndescription: ours\n---\nOurs.\n")
    first = upgrade(repo, check=False)
    review_path = repo / "context" / "upgrade-review.md"
    review = review_path.read_text()
    assert first.returncode == 2 and "`.claude/skills/qa/`" in review, first.stdout
    # The rule and the adapter are gone now, so a later run no longer sees the layout. It still names the folder.
    assert not (repo / ".claude" / "skills" / f"10x-{QUOTA}").exists()
    again = upgrade(repo, check=False)
    assert again.returncode == 2 and review_path.read_text() == review, again.stdout
    assert (qa / "SKILL.md").is_file(), "a later run does not delete it either"
    # Once the folder is gone, the review goes too.
    shutil.rmtree(qa)
    assert upgrade(repo, check=False).returncode == 0 and not review_path.exists()
    # Deleting the review file is how the owner says the folder is theirs: later runs stop naming it.
    repo = quota_consumer(tmp / "acknowledged")
    (repo / ".claude/skills/qa/SKILL.md").write_text("---\nname: our-qa\ndescription: ours\n---\nOurs.\n")
    assert upgrade(repo, check=False).returncode == 2
    (repo / "context" / "upgrade-review.md").unlink()
    assert upgrade(repo, check=False).returncode == 0 and (repo / ".claude/skills/qa/SKILL.md").is_file()
    assert not (repo / "context" / "upgrade-review.md").exists()


def test_upgrade_runs_that_stop_early_keep_reporting_a_kept_catalog_folder(tmp: Path) -> None:
    # A refused run and an incompatible-profile run rewrite the review file. They carry the kept-folder lines over,
    # so the next proper run still sees them.
    def vendored(repo: Path) -> subprocess.CompletedProcess[str]:
        skills = repo / ".claude" / "skills"
        for name in ("ai-native-init", "ai-native-upgrade"):
            shutil.copytree(ROOT / "skills" / name, skills / name, ignore=shutil.ignore_patterns("__pycache__"))
        result = run([sys.executable, str(skills / "ai-native-upgrade" / "scripts" / "upgrade.py"), "--target", str(repo)])
        assert "did not change anything" in (repo / "context" / "upgrade-review.md").read_text(), result.stdout
        for name in ("ai-native-init", "ai-native-upgrade"):
            shutil.rmtree(skills / name)
        return result

    def incompatible(repo: Path) -> subprocess.CompletedProcess[str]:
        path = repo / "context" / ".ai-native.yml"
        before = path.read_text()
        config = json.loads(before)
        config["layout"] = "custom"
        path.write_text(json.dumps(config, indent=2) + "\n")
        result = upgrade(repo, check=False)
        assert "custom" in (repo / "context" / "upgrade-review.md").read_text(), result.stdout
        path.write_text(before)
        return result

    for stop in (vendored, incompatible):
        repo = quota_consumer(tmp / stop.__name__)
        (repo / ".claude/skills/qa/SKILL.md").write_text("---\nname: our-qa\ndescription: ours\n---\nOurs.\n")
        review_path = repo / "context" / "upgrade-review.md"
        assert upgrade(repo, check=False).returncode == 2 and "`.claude/skills/qa/`" in review_path.read_text()
        stopped = stop(repo)
        assert stopped.returncode == 2, (stop.__name__, stopped.stdout, stopped.stderr)
        assert "`.claude/skills/qa/`" in review_path.read_text(), (stop.__name__, review_path.read_text())
        again = upgrade(repo, check=False)
        assert again.returncode == 2, (stop.__name__, again.stdout)
        assert "`.claude/skills/qa/`" in review_path.read_text(), (stop.__name__, review_path.read_text())
        assert (repo / ".claude/skills/qa/SKILL.md").is_file(), stop.__name__


def test_upgrade_keeps_a_catalog_copy_with_changes_git_does_not_have(tmp: Path) -> None:
    def modified(repo: Path) -> None:
        path = repo / ".claude/skills/qa/SKILL.md"
        path.write_text(path.read_text() + "\nOur extra QA step.\n")

    def staged(repo: Path) -> None:
        modified(repo)
        assert run(["git", "add", ".claude/skills/qa/SKILL.md"], cwd=repo).returncode == 0

    def untracked_file(repo: Path) -> None:
        (repo / ".claude/skills/qa/checklist.md").write_text("ours\n")

    def ignored_file(repo: Path) -> None:
        (repo / ".claude/skills/qa/.env").write_text("TOKEN=x\n")
        with (repo / ".git" / "info" / "exclude").open("a") as handle:
            handle.write(".env\n")

    def deleted_file(repo: Path) -> None:
        extra = repo / ".claude/skills/qa/notes.md"
        extra.write_text("ours\n")
        commit_all(repo)
        extra.unlink()

    for fixture in (modified, staged, untracked_file, ignored_file, deleted_file):
        repo = quota_consumer(tmp / fixture.__name__)
        fixture(repo)
        before = {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/skills/qa/")}
        result = upgrade(repo, check=False)
        name = fixture.__name__
        assert result.returncode == 2, (name, result.stdout, result.stderr)
        review = (repo / "context" / "upgrade-review.md").read_text()
        assert "`.claude/skills/qa/`" in review and "git" in review, (name, review)
        assert {rel: data for rel, data in snapshot(repo).items() if rel.startswith(".claude/skills/qa/")} == before, name
        assert not (repo / ".claude/skills/tdd").exists(), f"{name}: the clean copies still go"
    # A copy git does not track at all has no history to check: it goes on its name and `name:` alone.
    repo = quota_consumer(tmp / "untracked-copy")
    shutil.copytree(ROOT / "skills" / "grill-me", repo / ".claude" / "skills" / "grill-me", dirs_exist_ok=True)
    assert run(["git", "rm", "-rq", "--cached", ".claude/skills/grill-me"], cwd=repo).returncode == 0
    commit = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "untrack"]
    assert run(commit, cwd=repo).returncode == 0
    upgrade(repo)
    assert not (repo / ".claude" / "skills" / "grill-me").exists()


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
            test_pack_file_heading_names_the_slug,
            test_pack_file_names_only_config_keys_that_exist,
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
            test_upgrade_moves_cursor_notes_and_deletes_pack_files,
            test_upgrade_migrates_cursor_config,
            test_upgrade_cursor_mcp_json,
            test_upgrade_unreadable_mcp_json_needs_review,
            test_upgrade_moves_work_gitignore_entries_to_exclude,
            test_upgrade_restores_the_import_line_and_reruns_change_nothing,
            test_upgrade_rerun_after_a_failed_delete_does_not_repeat_notes,
            test_upgrade_rerun_after_a_failed_exclude_write_keeps_the_gitignore_entries,
            test_upgrade_drops_the_graft_row_from_a_kept_tools_file,
            test_upgrade_moves_only_real_notes,
            test_upgrade_keeps_user_file_bytes_and_its_line_ending,
            test_upgrade_does_not_delete_what_it_cannot_move,
            test_upgrade_accepts_any_slug_the_old_init_accepted,
            test_upgrade_keeps_a_cursorignore_the_pack_did_not_write,
            test_upgrade_does_not_silently_delete_an_edited_rule,
            test_upgrade_on_real_old_init_output,
            test_upgrade_on_v1_init_output,
            test_upgrade_skill_text_names_only_the_cursor_paths_it_deletes,
            test_upgrade_moves_a_hand_ported_layout,
            test_upgrade_empties_a_claude_folder_the_port_filled,
            test_upgrade_recognises_each_form_of_the_ported_rule,
            test_upgrade_keeps_what_is_not_recognisably_the_pack_s,
            test_upgrade_deletes_a_catalog_folder_only_when_it_is_that_skill,
            test_upgrade_leaves_own_skills_alone_without_a_hand_ported_layout,
            test_upgrade_moves_both_layouts_when_a_repo_has_both,
            test_upgrade_does_not_follow_a_symlinked_claude_folder,
            test_upgrade_lists_a_claude_worktrees_folder_as_one_entry,
            test_upgrade_does_not_look_for_a_slug_that_is_not_a_file_name,
            test_upgrade_on_a_real_old_init_output_ported_by_hand,
            test_upgrade_skill_text_names_the_hand_ported_paths,
            test_catalog_skill_names_cover_every_skill_the_catalog_shipped,
            test_upgrade_refuses_to_run_from_inside_the_target_s_claude_folder,
            test_upgrade_from_a_copy_next_to_other_skills_keeps_the_repo_s_skills,
            test_upgrade_keeps_reporting_a_kept_catalog_folder_on_later_runs,
            test_upgrade_runs_that_stop_early_keep_reporting_a_kept_catalog_folder,
            test_upgrade_keeps_a_catalog_copy_with_changes_git_does_not_have,
            test_upgrade_stops_on_incompatible_profile,
        ):
            test(Path(raw) / test.__name__)
    print("ok")


if __name__ == "__main__":
    main()
