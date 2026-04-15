#!/usr/bin/env python3
"""Validate JSON config files for structural correctness."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_PLUGIN_FIELDS = {"name", "version", "description"}


def load_json(path: Path) -> tuple[dict | list | None, str | None]:
    if not path.exists():
        return None, f"{path.relative_to(REPO_ROOT)}: file not found"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data, None
    except json.JSONDecodeError as exc:
        return None, f"{path.relative_to(REPO_ROOT)}: invalid JSON — {exc}"


def validate_plugin_json(path: Path) -> list[str]:
    errors: list[str] = []
    data, err = load_json(path)
    if err:
        return [err]
    if not isinstance(data, dict):
        return [f"{path.relative_to(REPO_ROOT)}: expected object, got {type(data).__name__}"]
    for field in sorted(REQUIRED_PLUGIN_FIELDS):
        if field not in data:
            errors.append(f"{path.relative_to(REPO_ROOT)}: missing required field '{field}'")
    return errors


def validate_marketplace_json(path: Path, plugin_version: str | None) -> list[str]:
    errors: list[str] = []
    data, err = load_json(path)
    if err:
        return [err]
    if not isinstance(data, dict):
        return [f"{path.relative_to(REPO_ROOT)}: expected object"]

    plugins = data.get("plugins", [])
    if not isinstance(plugins, list) or len(plugins) == 0:
        errors.append(f"{path.relative_to(REPO_ROOT)}: 'plugins' array is missing or empty")
        return errors

    for i, plugin in enumerate(plugins):
        if not isinstance(plugin, dict):
            errors.append(f"{path.relative_to(REPO_ROOT)}: plugins[{i}] is not an object")
            continue
        if plugin_version and plugin.get("version") != plugin_version:
            errors.append(
                f"{path.relative_to(REPO_ROOT)}: plugins[{i}].version "
                f"'{plugin.get('version')}' != plugin.json version '{plugin_version}'"
            )
    return errors


def validate_hooks_json(path: Path) -> list[str]:
    data, err = load_json(path)
    if err:
        return [err]
    if not isinstance(data, dict):
        return [f"{path.relative_to(REPO_ROOT)}: expected object"]
    return []


def main() -> int:
    errors: list[str] = []

    claude_plugin = REPO_ROOT / ".claude-plugin" / "plugin.json"
    errors.extend(validate_plugin_json(claude_plugin))

    cursor_plugin = REPO_ROOT / ".cursor-plugin" / "plugin.json"
    errors.extend(validate_plugin_json(cursor_plugin))

    plugin_version = None
    data, _ = load_json(claude_plugin)
    if isinstance(data, dict):
        plugin_version = data.get("version")

    cursor_data, _ = load_json(cursor_plugin)
    if isinstance(cursor_data, dict) and plugin_version:
        cursor_version = cursor_data.get("version")
        if cursor_version != plugin_version:
            errors.append(
                f".cursor-plugin/plugin.json version '{cursor_version}' "
                f"!= .claude-plugin/plugin.json version '{plugin_version}'"
            )

    marketplace = REPO_ROOT / ".claude-plugin" / "marketplace.json"
    if marketplace.exists():
        errors.extend(validate_marketplace_json(marketplace, plugin_version))

    for hooks_path in [
        REPO_ROOT / "hooks" / "hooks.json",
        REPO_ROOT / "hooks" / "hooks-cursor.json",
    ]:
        errors.extend(validate_hooks_json(hooks_path))

    feedback_schema = REPO_ROOT / "tools" / "feedback-loop" / "feedback_schema.json"
    _, err = load_json(feedback_schema)
    if err:
        errors.append(err)

    if not errors:
        print("JSON validation OK: all config files valid")
        return 0

    for err_msg in errors:
        print(f"ERROR: {err_msg}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
