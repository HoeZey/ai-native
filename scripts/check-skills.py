#!/usr/bin/env python3
"""The package check: skill names and agent definitions.

Run: python3 scripts/check-skills.py [ROOT]

- skills/<dir>/SKILL.md frontmatter name: matches <dir>.
- agents/*.md pass scripts/check-agents.py (names, models, read-only reviewers,
  preloads).

ROOT defaults to the repo root. Exits non-zero on any failure.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent

spec = importlib.util.spec_from_file_location("check_agents", HERE / "check-agents.py")
check_agents = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_agents)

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
sys.exit(1 if failed else 0)
