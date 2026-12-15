"""Profile values, checks and migration for `.ai-native.yml`."""

from __future__ import annotations

PACK_VERSION = "2.0.0"  # x-release-please-version

LAYOUTS = {"features", "sprints", "epics", "flat"}
ROOTS = {"context", "docs"}
CLONES = {"personal", "work"}
BOARDS = {"markdown", "jira"}
INDEX_KEYS = {"none", "scenes", "alembic"}
DECISION_POLICIES = {"preliminary_until_feature_merge", "locked_on_record"}
# Tools an older profile may still list. Graft and trail are no longer part of the catalog.
RETIRED_TOOLS = {"graft", "trail"}


def classify_profile(data: dict) -> list[str]:
    """Incompatible recognized values. Unknown keys are not issues."""
    issues: list[str] = []
    checks = (
        ("root", ROOTS),
        ("layout", LAYOUTS),
        ("clone", CLONES),
        ("board", BOARDS),
        ("index_keys", INDEX_KEYS),
        ("decision_policy", DECISION_POLICIES),
    )
    for key, allowed in checks:
        if key in data and data[key] not in allowed:
            issues.append(f"{key}={data[key]!r} is not supported ({', '.join(sorted(allowed))})")
    if "tools" in data and (
        not isinstance(data["tools"], list) or any(not isinstance(t, str) for t in data["tools"])
    ):
        issues.append("tools must be a list of strings")
    if "tracker" in data and not isinstance(data["tracker"], dict):
        issues.append("tracker must be an object")
    if "slug" in data and not isinstance(data["slug"], str):
        issues.append("slug must be a string")
    if "default_branch" in data and not isinstance(data["default_branch"], str):
        issues.append("default_branch must be a string")
    return issues


def live_tools(tools: list[str]) -> list[str]:
    """The tools the pack still ships. A list left empty falls back to github."""
    return [tool for tool in tools if tool not in RETIRED_TOOLS] or ["github"]


def migrate_profile(data: dict) -> dict:
    """The profile as the current pack writes it: no `packs`, no retired tool, `pack` bumped."""
    out = dict(data)
    out.pop("packs", None)
    if isinstance(out.get("tools"), list):
        out["tools"] = live_tools(out["tools"])
    out["pack"] = PACK_VERSION
    return out


def default_jira_tracker() -> dict:
    return {
        "kind": "jira",
        "site": "",
        "project": "",
        "capabilities": ["hierarchy", "sprints", "estimates", "owners"],
        "issue_types": {"map": "Epic", "story": "Story", "subtask": "Sub-task"},
        "fields": {"estimate": "", "owner": "assignee", "sprint": "", "parent": "parent"},
        "statuses": {
            "todo": "To Do",
            "doing": "In Progress",
            "in_review": "In Review",
            "done": "Done",
        },
        "hierarchy": "parent-child",
    }
