"""Tests for hooks/validate_sdk_imports.py hook validator."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOK_PATH = REPO_ROOT / "hooks" / "validate_sdk_imports.py"


def load_hook_module():
    spec = importlib.util.spec_from_file_location("validate_sdk_imports", HOOK_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestBadPatterns(unittest.TestCase):
    """Test that BAD_PATTERNS catches known-bad imports."""

    def setUp(self):
        self.module = load_hook_module()

    def _check_patterns(self, code: str) -> list[str]:
        warnings = []
        for lineno, line in enumerate(code.splitlines(), start=1):
            for pattern, message in self.module.BAD_PATTERNS:
                if pattern.search(line):
                    warnings.append(f"  Line {lineno}: {message}")
        return warnings

    def test_valid_code_passes_clean(self):
        code = (
            "from rhino_health.lib.metrics import Mean\n"
            "from rhino_health.lib.endpoints.project import ProjectEndpoints\n"
            'session = rh.login(username="user", password=getpass())\n'
        )
        self.assertEqual(self._check_patterns(code), [])

    def test_wrong_metrics_import(self):
        code = "from rhino_health.metrics import Mean\n"
        warnings = self._check_patterns(code)
        self.assertEqual(len(warnings), 1)
        self.assertIn("rhino_health.lib.metrics", warnings[0])

    def test_wrong_endpoints_import(self):
        code = "from rhino_health.endpoints import ProjectEndpoints\n"
        warnings = self._check_patterns(code)
        self.assertEqual(len(warnings), 1)
        self.assertIn("rhino_health.lib.endpoints", warnings[0])

    def test_plaintext_password(self):
        code = 'rh.login(username="user", password="secret123")\n'
        warnings = self._check_patterns(code)
        self.assertEqual(len(warnings), 1)
        self.assertIn("plaintext password", warnings[0])

    def test_getpass_password_is_clean(self):
        code = 'rh.login(username="user", password=getpass())\n'
        self.assertEqual(self._check_patterns(code), [])

    def test_no_rhino_code_is_clean(self):
        code = "import pandas as pd\ndf = pd.read_csv('data.csv')\n"
        self.assertEqual(self._check_patterns(code), [])


class TestExtractFilePath(unittest.TestCase):
    """Test the _extract_file_path helper."""

    def setUp(self):
        self.module = load_hook_module()

    def test_top_level_file_path(self):
        self.assertEqual(
            self.module._extract_file_path({"file_path": "/tmp/test.py"}),
            "/tmp/test.py",
        )

    def test_tool_input_path(self):
        self.assertEqual(
            self.module._extract_file_path(
                {"tool_input": {"file_path": "/tmp/test.py"}}
            ),
            "/tmp/test.py",
        )

    def test_empty_input(self):
        self.assertEqual(self.module._extract_file_path({}), "")


class TestMainFunction(unittest.TestCase):
    """Integration tests for the hook's main() via subprocess-like stdin."""

    def setUp(self):
        self.module = load_hook_module()

    def _run_hook_with_file(self, filename: str, content: str) -> dict:
        """Write content to a temp file and simulate hook invocation."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=filename, delete=False, encoding="utf-8"
        ) as f:
            f.write(content)
            f.flush()
            path = f.name

        hook_input = {"file_path": path}

        import io
        from unittest.mock import patch

        stdin_data = json.dumps(hook_input)
        stdout_capture = io.StringIO()

        with patch("sys.stdin", io.StringIO(stdin_data)), patch(
            "sys.stdout", stdout_capture
        ):
            self.module.main()

        output = stdout_capture.getvalue().strip()
        Path(path).unlink(missing_ok=True)
        return json.loads(output) if output else {}

    def test_non_python_file_ignored(self):
        result = self._run_hook_with_file(".txt", "from rhino_health.metrics import X")
        self.assertEqual(result, {})

    def test_clean_python_file(self):
        result = self._run_hook_with_file(
            ".py", "from rhino_health.lib.metrics import Mean\n"
        )
        self.assertEqual(result, {})

    def test_bad_import_returns_warning(self):
        result = self._run_hook_with_file(
            ".py", "from rhino_health.metrics import Mean\n"
        )
        self.assertIn("systemMessage", result)
        self.assertTrue(result.get("continue", False))

    def test_no_rhino_content_ignored(self):
        result = self._run_hook_with_file(".py", "import os\nprint('hello')\n")
        self.assertEqual(result, {})


if __name__ == "__main__":
    unittest.main()
