"""Profile values and checks for `.ai-native.yml`."""

from __future__ import annotations

PACK_VERSION = "2.0.0"  # x-release-please-version

LAYOUTS = {"features", "sprints", "epics", "flat"}
ROOTS = {"context", "docs"}
CLONES = {"personal", "work"}
BOARDS = {"markdown", "jira"}
INDEX_KEYS = {"none", "scenes", "alembic"}
DECISION_POLICIES = {"preliminary_until_feature_merge", "locked_on_record"}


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


def bump_pack_version(data: dict) -> dict:
    out = dict(data)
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
