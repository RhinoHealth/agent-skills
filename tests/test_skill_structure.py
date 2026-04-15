"""Structural tests for the entire agent-skills repository."""

import json
import os
import re
import unittest
from pathlib import Path

try:
    import yaml

    HAS_YAML = True
except ImportError:
    HAS_YAML = False

REPO_ROOT = Path(__file__).resolve().parents[1]
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)

EXPECTED_SKILLS = ["guide", "write", "plan", "debug", "metrics", "harmonize", "example"]


class TestSkillFrontmatter(unittest.TestCase):
    """Every SKILL.md must have valid YAML frontmatter with required fields."""

    def _get_skill_files(self) -> list[Path]:
        files = list(REPO_ROOT.glob("skills/*/SKILL.md"))
        root = REPO_ROOT / "SKILL.md"
        if root.exists():
            files.append(root)
        return files

    @unittest.skipUnless(HAS_YAML, "pyyaml not installed")
    def test_all_skills_have_valid_frontmatter(self):
        for path in self._get_skill_files():
            with self.subTest(skill=str(path.relative_to(REPO_ROOT))):
                text = path.read_text(encoding="utf-8")
                match = FRONTMATTER_RE.match(text)
                self.assertIsNotNone(match, f"No frontmatter in {path.name}")
                fm = yaml.safe_load(match.group(1))
                self.assertIsInstance(fm, dict)
                self.assertIn("name", fm)
                self.assertIn("description", fm)

    @unittest.skipUnless(HAS_YAML, "pyyaml not installed")
    def test_agent_files_have_valid_frontmatter(self):
        for path in REPO_ROOT.glob("agents/*.md"):
            with self.subTest(agent=path.name):
                text = path.read_text(encoding="utf-8")
                match = FRONTMATTER_RE.match(text)
                self.assertIsNotNone(match, f"No frontmatter in {path.name}")
                fm = yaml.safe_load(match.group(1))
                self.assertIsInstance(fm, dict)
                self.assertIn("name", fm)
                self.assertIn("description", fm)


class TestExpectedSkillsExist(unittest.TestCase):
    """Every skill listed in README exists on disk."""

    def test_all_expected_skills_exist(self):
        for skill_name in EXPECTED_SKILLS:
            skill_path = REPO_ROOT / "skills" / skill_name / "SKILL.md"
            self.assertTrue(
                skill_path.exists(),
                f"Expected skill missing: skills/{skill_name}/SKILL.md",
            )

    def test_root_skill_exists(self):
        self.assertTrue((REPO_ROOT / "SKILL.md").exists())


class TestJsonConfigs(unittest.TestCase):
    """All JSON config files must parse and contain required fields."""

    def _load_json(self, rel_path: str) -> dict:
        path = REPO_ROOT / rel_path
        self.assertTrue(path.exists(), f"{rel_path} not found")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_claude_plugin_json(self):
        data = self._load_json(".claude-plugin/plugin.json")
        for field in ("name", "version", "description"):
            self.assertIn(field, data)

    def test_cursor_plugin_json(self):
        data = self._load_json(".cursor-plugin/plugin.json")
        for field in ("name", "version", "description"):
            self.assertIn(field, data)

    def test_marketplace_json(self):
        data = self._load_json(".claude-plugin/marketplace.json")
        self.assertIn("plugins", data)
        self.assertGreater(len(data["plugins"]), 0)

    def test_hooks_json(self):
        self._load_json("hooks/hooks.json")

    def test_hooks_cursor_json(self):
        self._load_json("hooks/hooks-cursor.json")

    def test_feedback_schema_json(self):
        data = self._load_json("tools/feedback-loop/feedback_schema.json")
        self.assertIn("properties", data)


class TestVersionConsistency(unittest.TestCase):
    """Plugin versions must be consistent across all manifests."""

    def test_versions_match(self):
        claude = json.loads(
            (REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        cursor = json.loads(
            (REPO_ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        marketplace = json.loads(
            (REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(
                encoding="utf-8"
            )
        )

        version = claude["version"]
        self.assertEqual(cursor["version"], version)
        self.assertEqual(marketplace["plugins"][0]["version"], version)


class TestContextSync(unittest.TestCase):
    """context/ and references/ must be in sync."""

    SYNC_FILES = [
        "sdk_reference.md",
        "patterns_and_gotchas.md",
        "metrics_reference.md",
    ]

    def test_top_level_files_in_sync(self):
        import filecmp

        for name in self.SYNC_FILES:
            with self.subTest(file=name):
                src = REPO_ROOT / "context" / name
                dst = REPO_ROOT / "references" / name
                self.assertTrue(src.exists(), f"context/{name} missing")
                self.assertTrue(dst.exists(), f"references/{name} missing")
                self.assertTrue(
                    filecmp.cmp(src, dst, shallow=False),
                    f"context/{name} != references/{name} — run ./scripts/sync-context.sh",
                )

    def test_examples_in_sync(self):
        ctx = REPO_ROOT / "context" / "examples"
        ref = REPO_ROOT / "references" / "examples"
        if not ctx.is_dir():
            self.skipTest("context/examples/ missing")

        ctx_files = {f.name for f in ctx.iterdir() if f.is_file()}
        ref_files = {f.name for f in ref.iterdir() if f.is_file()} - {".gitkeep"}
        self.assertEqual(ctx_files, ref_files, "Example file sets differ")


class TestSyncScriptExecutable(unittest.TestCase):
    def test_sync_script_is_executable(self):
        script = REPO_ROOT / "scripts" / "sync-context.sh"
        self.assertTrue(script.exists())
        self.assertTrue(
            os.access(script, os.X_OK),
            "scripts/sync-context.sh is not executable",
        )


if __name__ == "__main__":
    unittest.main()
