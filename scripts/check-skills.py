#!/usr/bin/env python3
"""The package check: skill names, agent definitions and hook definitions.

Run: python3 scripts/check-skills.py [ROOT]

- skills/<dir>/SKILL.md frontmatter name: matches <dir>.
- agents/*.md pass scripts/check-agents.py (names, models, read-only reviewers,
  preloads).
- hooks/hooks.json passes scripts/check-hooks.py (referenced scripts exist, the
  agent names a hook's rules mention have agent definitions).

ROOT defaults to the repo root. Exits non-zero on any failure.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent


def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_agents = load("check_agents", "check-agents.py")
check_hooks = load("check_hooks", "check-hooks.py")

pat = re.compile(r"^name:\s*(.+)\s*$", re.M)
failed = 0
for skill_md in sorted((ROOT / "skills").glob("*/SKILL.md")):
    dirname = skill_md.parent.name
    text = skill_md.read_text()
    m = pat.search(text)
    if not m:
        print(f"FAIL {dirname}: no name: in frontmatter")
        failed += 1
        continue
    name = m.group(1).strip()
    if name != dirname:
        print(f"FAIL {dirname}: name: {name!r} != directory")
        failed += 1
        continue
    print(f"ok {dirname}")
failed += check_agents.run(ROOT)
failed += check_hooks.run(ROOT)
sys.exit(1 if failed else 0)
