"""Smoke tests for the repository navigation router."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProjectRouterTests(unittest.TestCase):
    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, *args],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_manual_load_query_finds_feature_route(self) -> None:
        result = self.run_script(
            "scripts/project_router.py", "Загрузить объявления Avito", "--limit", "3"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Ручная загрузка объявлений", result.stdout)
        self.assertIn("handlers/nav.py", result.stdout)
        self.assertIn("poller.py", result.stdout)

    def test_map_is_current_and_feature_paths_exist(self) -> None:
        result = self.run_script("scripts/update_project_map.py", "--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Project map is up to date", result.stdout)


if __name__ == "__main__":
    unittest.main()
