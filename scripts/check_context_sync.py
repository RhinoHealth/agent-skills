#!/usr/bin/env python3
"""Verify that context/ and references/ are in sync."""

from __future__ import annotations

import filecmp
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SYNC_PAIRS = [
    ("context/sdk_reference.md", "references/sdk_reference.md"),
    ("context/patterns_and_gotchas.md", "references/patterns_and_gotchas.md"),
    ("context/metrics_reference.md", "references/metrics_reference.md"),
]


def main() -> int:
    errors: list[str] = []

    for src_rel, dst_rel in SYNC_PAIRS:
        src = REPO_ROOT / src_rel
        dst = REPO_ROOT / dst_rel
        if not src.exists():
            errors.append(f"source missing: {src_rel}")
            continue
        if not dst.exists():
            errors.append(f"target missing: {dst_rel}")
            continue
        if not filecmp.cmp(src, dst, shallow=False):
            errors.append(f"out of sync: {src_rel} != {dst_rel}")

    context_examples = REPO_ROOT / "context" / "examples"
    ref_examples = REPO_ROOT / "references" / "examples"
    if context_examples.is_dir() and ref_examples.is_dir():
        ctx_files = {f.name for f in context_examples.iterdir() if f.is_file()}
        ref_files = {f.name for f in ref_examples.iterdir() if f.is_file()}

        for name in sorted(ctx_files - ref_files):
            errors.append(f"missing from references/examples/: {name}")
        for name in sorted(ref_files - ctx_files):
            if name == ".gitkeep":
                continue
            errors.append(f"extra in references/examples/ (not in context/): {name}")
        for name in sorted(ctx_files & ref_files):
            src = context_examples / name
            dst = ref_examples / name
            if not filecmp.cmp(src, dst, shallow=False):
                errors.append(
                    f"out of sync: context/examples/{name} != references/examples/{name}"
                )

    if not errors:
        print("Context sync OK: context/ and references/ are in sync")
        return 0

    for err in errors:
        print(f"ERROR: {err}", file=sys.stderr)
    print("\nRun ./scripts/sync-context.sh to fix.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
