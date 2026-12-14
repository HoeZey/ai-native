#!/usr/bin/env python3
"""Self-check for scripts/check-cursor-terms.py, and the check itself on this tree.

Run: python3 scripts/test_check_cursor_terms.py

Each case builds a small tree in a temp folder and asserts the exit code and the
files named. The last cases run the check on this repo, and compare it with the
inventory's own grep. The checker is loaded by path because its file name has a hyphen.
"""

import contextlib
import importlib.util
import io
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("check_cursor_terms", "check-cursor-terms.py")
UPGRADE_SKILL = "skills/ai-native-upgrade/SKILL.md"


def make_tree(tmp: str, files: dict[str, str]) -> pathlib.Path:
    root = pathlib.Path(tmp)
    base = {"skills/grill-me/SKILL.md": "# Grill\n", "README.md": "# R\n", "REFERENCES.md": "# R\n"}
    for rel, text in {**base, **files}.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def result(files: dict[str, str]) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = make_tree(tmp, files)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check.run(root)
        return code, out.getvalue()


def test_clean_tree_passes():
    code, out = result({})
    assert code == 0 and out.startswith("ok:"), out


def test_every_inventory_term_fails_in_a_skill_a_readme_and_references():
    terms = ["cursor", ".mdc", "alwaysApply", "Agent mode", "Plan mode", "IDE", "new chat", "fresh chat", "a Task here"]
    for term in terms:
        for rel in ("skills/grill-me/SKILL.md", "skills/ai-native-init/templates/x.tmpl", "README.md", "REFERENCES.md"):
            code, out = result({rel: f"fine\nuse {term} here\n"})
            assert code == 1 and f"FAIL {rel}:2:" in out, (term, rel, out)


def test_near_misses_pass():
    for text in ("Tasks", "a task", "agent mode", "Cursor", "idea", "new session"):
        code, out = result({"README.md": text + "\n"})
        assert code == 0, (text, out)


def test_the_install_section_of_readme_is_not_skipped():
    code, out = result({"README.md": "# R\n\n## Install\n\nuse .cursorignore\n"})
    assert code == 1 and "README.md:5:" in out, out


def test_files_of_any_type_under_skills_are_scanned():
    for rel in ("skills/grill-me/run.sh", "skills/grill-me/notes.rst", "skills/ai-native-init/scripts/init.py"):
        code, out = result({rel: "open a new chat\n"})
        assert code == 1 and f"FAIL {rel}:1:" in out, (rel, out)


def test_upgrade_migration_code_is_exempt():
    names_cursor = "delete .cursor/rules/x.mdc and .cursorignore\nalwaysApply: true\n"
    code, out = result({
        "skills/ai-native-upgrade/scripts/upgrade.py": names_cursor,
        "skills/ai-native-upgrade/legacy/graft.mdc": names_cursor,
        "skills/ai-native-upgrade/legacy/always-apply.mdc.tmpl": names_cursor,
        "skills/ai-native-upgrade/legacy/nested/old.tmpl": names_cursor,
    })
    assert code == 0, out


def test_the_exemption_covers_only_upgrades_own_paths():
    names_cursor = "delete .cursorignore\n"
    for rel in (
        "skills/ai-native-init/scripts/upgrade.py",
        "skills/ai-native-init/legacy/graft.mdc",
        "skills/ai-native-upgrade/scripts/other.py",
        "skills/ai-native-upgrade/templates/x.tmpl",
        "skills/ai-native-upgrade/legacy-notes.md",
        "skills/ai-native-upgrade/README.md",
    ):
        code, out = result({rel: names_cursor})
        assert code == 1 and f"FAIL {rel}:1:" in out, (rel, out)


def test_upgrade_skill_may_name_the_deleted_paths_and_nothing_else():
    paths = (
        "2. It deletes `.cursor/rules/<slug>-ai-native-engineering.mdc`, `.cursor/rules/<slug>-project.mdc`, "
        "`.cursor/rules/graft.mdc`, `.cursorignore`, `.cursor/skills/10x-<slug>/` and the entry in `.cursor/mcp.json`.\n"
    )
    code, out = result({UPGRADE_SKILL: paths})
    assert code == 0, out
    for prose in (
        "Upgrade moves a cursor repo over.\n",
        "Works in Agent mode.\n",
        "It deletes `.cursor/rules/<slug>-project.mdc`, then asks in a new chat.\n",
        "The rule is `alwaysApply`.\n",
        "A file named `rules.mdc`.\n",
        "A folder `docs/.cursor/` is not the deleted path.\n",
        "It also deletes `.cursor/hooks.json`.\n",
        "Unquoted .cursorignore is prose.\n",
    ):
        code, out = result({UPGRADE_SKILL: prose})
        assert code == 1 and f"FAIL {UPGRADE_SKILL}:1:" in out, (prose, out)


def test_the_deleted_paths_are_the_six_the_roundtrip_test_pins():
    roundtrip = (ROOT / "scripts/test_consumer_roundtrip.py").read_text(encoding="utf-8")
    assert len(check.DELETED_PATHS) == 6
    for path in check.DELETED_PATHS:
        assert f'"{path}"' in roundtrip, path


def test_the_same_path_line_fails_in_any_other_skill():
    line = "It deletes `.cursor/rules/graft.mdc` and `.cursorignore`.\n"
    for rel in ("skills/ai-native-init/SKILL.md", "skills/grill-me/SKILL.md", "README.md"):
        code, out = result({rel: line})
        assert code == 1 and f"FAIL {rel}:1:" in out, (rel, out)


def test_undecodable_file_fails_by_name():
    with tempfile.TemporaryDirectory() as tmp:
        root = make_tree(tmp, {})
        (root / "skills/grill-me/notes.md").write_bytes(b"caf\xe9 cursor\n")
        (root / "skills/grill-me/__pycache__").mkdir()
        (root / "skills/grill-me/__pycache__/x.pyc").write_bytes(b"\xff\xfecursor")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check.run(root)
        assert code == 1 and "skills/grill-me/notes.md" in out.getvalue(), out.getvalue()
        assert "__pycache__" not in out.getvalue(), "compiled files are not text and are skipped"


def test_missing_docs_and_missing_skills_fail_by_name():
    with tempfile.TemporaryDirectory() as tmp:
        root = make_tree(tmp, {})
        (root / "REFERENCES.md").unlink()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert check.run(root) == 1
        assert "REFERENCES.md: file is missing" in out.getvalue(), out.getvalue()
    with tempfile.TemporaryDirectory() as tmp:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert check.run(pathlib.Path(tmp)) == 1
        assert "skills: folder is missing" in out.getvalue(), out.getvalue()


def test_the_regex_is_the_inventory_line_and_the_other_checkers():
    inventory = ROOT / "context/features/claude-port/inventory.md"
    if inventory.exists():  # the feature folder may move once the port ships
        assert f"grep -rnE '{check.CURSOR_PATTERN}'" in inventory.read_text(encoding="utf-8"), "must be the exact inventory regex"
    refs = load("check_skill_refs", "check-skill-refs.py")
    assert check.CURSOR_PATTERN == refs.CURSOR_PATTERN


def test_the_exemptions_name_files_that_exist():
    # A renamed migration file must not leave a silent hole behind.
    for rel in sorted(check.EXEMPT_FILES | check.PATH_SPAN_FILES):
        assert (ROOT / rel).is_file(), rel
    for rel in check.EXEMPT_DIRS:
        assert (ROOT / rel).is_dir(), rel


def test_this_tree_passes():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = check.run(ROOT)
    assert code == 0, out.getvalue()


def test_this_tree_agrees_with_the_inventory_grep():
    # The inventory's own command, over the same scope, minus the documented exemptions.
    if not shutil.which("grep"):
        return
    proc = subprocess.run(
        ["grep", "-rnE", "--exclude-dir=__pycache__", "--exclude=.DS_Store", check.CURSOR_PATTERN, "skills", "README.md", "REFERENCES.md"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert proc.returncode in (0, 1), proc.stderr
    left = []
    for hit in proc.stdout.splitlines():
        rel, line, text = hit.split(":", 2)
        if check.is_exempt_file(rel):
            continue
        if rel in check.PATH_SPAN_FILES and not check.cursor_lines(text, True):
            continue
        left.append(hit)
    assert left == [], left


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for _, fn in tests:
        fn()
    print("ok")


if __name__ == "__main__":
    main()
