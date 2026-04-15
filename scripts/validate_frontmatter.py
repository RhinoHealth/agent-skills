#!/usr/bin/env python3
"""Validate YAML frontmatter in all SKILL.md and agent .md files."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("pyyaml is required: pip install pyyaml")

REPO_ROOT = Path(__file__).resolve().parents[1]

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)

SKILL_REQUIRED_FIELDS = {"name", "description"}
AGENT_REQUIRED_FIELDS = {"name", "description"}

BACKSLASH_PATH_RE = re.compile(r"[A-Za-z]:\\\\|\\\\[A-Za-z]")


def find_skill_files() -> list[Path]:
    files = list(REPO_ROOT.glob("skills/*/SKILL.md"))
    root_skill = REPO_ROOT / "SKILL.md"
    if root_skill.exists():
        files.append(root_skill)
    return files


def find_agent_files() -> list[Path]:
    return list(REPO_ROOT.glob("agents/*.md"))


def parse_frontmatter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if not match:
        return None
    return yaml.safe_load(match.group(1))


def get_plugin_version() -> str | None:
    plugin_json = REPO_ROOT / ".claude-plugin" / "plugin.json"
    if not plugin_json.exists():
        return None
    data = json.loads(plugin_json.read_text(encoding="utf-8"))
    return data.get("version")


def validate_file(
    path: Path, required_fields: set[str], plugin_version: str | None
) -> list[str]:
    errors: list[str] = []
    rel = path.relative_to(REPO_ROOT)

    fm = parse_frontmatter(path)
    if fm is None:
        errors.append(f"{rel}: missing or unparseable YAML frontmatter")
        return errors

    if not isinstance(fm, dict):
        errors.append(f"{rel}: frontmatter is not a mapping")
        return errors

    for field in sorted(required_fields):
        if field not in fm:
            errors.append(f"{rel}: missing required field '{field}'")

    metadata = fm.get("metadata", {})
    if isinstance(metadata, dict) and "version" in metadata and plugin_version:
        if metadata["version"] != plugin_version:
            errors.append(
                f"{rel}: metadata.version '{metadata['version']}' "
                f"does not match plugin.json version '{plugin_version}'"
            )

    text = path.read_text(encoding="utf-8")
    if BACKSLASH_PATH_RE.search(text):
        errors.append(f"{rel}: contains Windows-style backslash paths")

    return errors


def main() -> int:
    plugin_version = get_plugin_version()
    errors: list[str] = []

    skill_files = find_skill_files()
    agent_files = find_agent_files()

    for path in skill_files:
        errors.extend(validate_file(path, SKILL_REQUIRED_FIELDS, plugin_version))

    for path in agent_files:
        errors.extend(validate_file(path, AGENT_REQUIRED_FIELDS, plugin_version))

    if not errors:
        print(f"Frontmatter OK: {len(skill_files)} skills, {len(agent_files)} agents")
        return 0

    for err in errors:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
