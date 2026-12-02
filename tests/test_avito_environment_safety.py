"""Проверяет, что mock Avito и локальный JSON-файл не активируются в production."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest


class AvitoEnvironmentSafetyTests(unittest.TestCase):
    def _read_flags(self, **overrides: str) -> dict[str, str]:
        env = os.environ.copy()
        for key in (
            "APP_ENV", "AVITO_ENABLED", "AVITO_DEV_MOCK", "AVITO_FEED_URL",
            "AVITO_SEARCH_URL", "AVITO_FEED_FILE", "AVITO_LIVE_ENABLED",
        ):
            env.pop(key, None)
        env.update(overrides)
        code = (
            "import config; "
            "print(f'APP_ENV={config.APP_ENV}'); "
            "print(f'AVITO_ENABLED={config.AVITO_ENABLED}'); "
            "print(f'AVITO_DEV_MOCK={config.AVITO_DEV_MOCK}'); "
            "print(f'AVITO_PROVIDER_CONFIGURED={config.AVITO_PROVIDER_CONFIGURED}')"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=os.path.dirname(os.path.dirname(__file__)),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        return dict(line.split("=", 1) for line in result.stdout.splitlines())

    def test_mock_and_example_feed_are_ignored_in_production(self) -> None:
        flags = self._read_flags(
            APP_ENV="production",
            AVITO_ENABLED="true",
            AVITO_DEV_MOCK="true",
            AVITO_FEED_URL="https://partner.example/avito-feed.json",
        )
        self.assertEqual(flags["AVITO_DEV_MOCK"], "False")
        self.assertEqual(flags["AVITO_PROVIDER_CONFIGURED"], "False")

    def test_mock_can_be_used_in_local_development(self) -> None:
        flags = self._read_flags(
            APP_ENV="development",
            AVITO_ENABLED="true",
            AVITO_DEV_MOCK="true",
        )
        self.assertEqual(flags["AVITO_DEV_MOCK"], "True")
        self.assertEqual(flags["AVITO_PROVIDER_CONFIGURED"], "True")

    def test_avito_is_off_by_default(self) -> None:
        flags = self._read_flags(APP_ENV="production")
        self.assertEqual(flags["AVITO_ENABLED"], "False")
        self.assertEqual(flags["AVITO_PROVIDER_CONFIGURED"], "False")


if __name__ == "__main__":
    unittest.main()
