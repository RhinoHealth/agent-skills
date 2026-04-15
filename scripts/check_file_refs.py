#!/usr/bin/env python3
"""Check that file paths referenced in SKILL.md files actually exist on disk."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Matches paths like `references/sdk_reference.md` or **`context/examples/INDEX.md`**
KNOWN_REF_PATTERNS = re.compile(
    r"(?:references|context|skills|agents|hooks|scripts|tools)/[\w./-]+"
)

IGNORE_EXTENSIONS = {".html", ".css", ".svg", ".png", ".jpg", ".gif"}
IGNORE_PREFIXES = ("http://", "https://")


def find_skill_files() -> list[Path]:
    files = list(REPO_ROOT.glob("skills/*/SKILL.md"))
    root_skill = REPO_ROOT / "SKILL.md"
    if root_skill.exists():
        files.append(root_skill)
    return files


def extract_refs(text: str) -> set[str]:
    refs: set[str] = set()
    for m in KNOWN_REF_PATTERNS.finditer(text):
        refs.add(m.group(0))
    return refs


def resolve_ref(ref: str, skill_dir: Path) -> bool:
    cleaned = ref.rstrip(".,;:)")
    if any(cleaned.endswith(ext) for ext in IGNORE_EXTENSIONS):
        return True
    if any(cleaned.startswith(p) for p in IGNORE_PREFIXES):
        return True
    candidates = [
        REPO_ROOT / cleaned,
        skill_dir / cleaned,
    ]
    return any(c.exists() for c in candidates)


def main() -> int:
    errors: list[str] = []
    checked = 0

    skill_files = find_skill_files()
    for skill_path in skill_files:
        text = skill_path.read_text(encoding="utf-8")
        skill_dir = skill_path.parent
        refs = extract_refs(text)

        for ref in sorted(refs):
            checked += 1
            if not resolve_ref(ref, skill_dir):
                rel = skill_path.relative_to(REPO_ROOT)
                errors.append(f"{rel}: broken reference '{ref}'")

    if not errors:
        print(f"File references OK: {checked} refs checked in {len(skill_files)} skills")
        return 0

    for err in errors:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
