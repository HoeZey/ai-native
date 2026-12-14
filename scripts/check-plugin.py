#!/usr/bin/env python3
"""Fail if the plugin package drifts from the pack version or the release config.

Checks, with no network and no Claude CLI:
- plugin.json is the `10x` plugin and its version equals the pack version
  (.release-please-manifest.json and PACK_VERSION in profile.py).
- marketplace.json lists that plugin once, with source ./ and no version of its own
  (a version in both places would be ignored by Claude Code and flagged by validate).
- release-please bumps plugin.json $.version together with the pack version.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ".claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"
PROFILE = "skills/ai-native-init/scripts/profile.py"

failures: list[str] = []


def check(ok: bool, message: str) -> None:
    print(("ok   " if ok else "FAIL ") + message)
    if not ok:
        failures.append(message)


def load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text())


plugin = load(PLUGIN)
marketplace = load(MARKETPLACE)
config = load("release-please-config.json")
manifest = load(".release-please-manifest.json")
pack_version = re.search(r'^PACK_VERSION = "([^"]+)"', (ROOT / PROFILE).read_text(), re.M).group(1)

check(plugin.get("name") == "10x", "plugin name is 10x")
check(plugin.get("version") == pack_version, f"plugin version {plugin.get('version')} == PACK_VERSION {pack_version}")
check(manifest.get(".") == pack_version, f"release-please manifest {manifest.get('.')} == PACK_VERSION {pack_version}")

entries = [p for p in marketplace.get("plugins", []) if p.get("name") == plugin.get("name")]
check(len(entries) == 1, "marketplace lists the plugin exactly once")
if entries:
    check(entries[0].get("source") == "./", "marketplace plugin source is ./")
    check("version" not in entries[0], "marketplace entry carries no version of its own")

extra_files = config.get("packages", {}).get(".", {}).get("extra-files", [])
bumps_plugin = any(
    f.get("type") == "json" and f.get("path") == PLUGIN and f.get("jsonpath") == "$.version" for f in extra_files
)
check(bumps_plugin, "release-please bumps plugin.json $.version with the pack version")

sys.exit(1 if failures else 0)
