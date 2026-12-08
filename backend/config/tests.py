"""Checks on how config/settings.py behaves for different environments.

Each case imports the real settings module in a fresh interpreter, because
settings are evaluated once at import time.
"""

import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Import the module directly instead of django.setup(), so the probe does not
# need the Postgres driver installed.
PROBE = (
    "import config.settings as s; "
    "print(s.DEBUG, s.ALLOWED_HOSTS, getattr(s, 'SESSION_COOKIE_SECURE', False))"
)


def run_settings(**env: str) -> subprocess.CompletedProcess[str]:
    clean_env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"SECRET_KEY", "DEBUG", "ALLOWED_HOSTS"}
    }
    clean_env.update(env)
    return subprocess.run(
        [sys.executable, "-c", PROBE],
        cwd=BACKEND_DIR,
        env=clean_env,
        capture_output=True,
        check=False,
        text=True,
        timeout=60,
    )


class SettingsSecurityTests(SimpleTestCase):
    def test_debug_is_off_by_default(self):
        result = run_settings(SECRET_KEY="x" * 50)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("False"))

    def test_missing_secret_key_fails_when_debug_is_off(self):
        result = run_settings()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SECRET_KEY", result.stderr)

    def test_missing_secret_key_is_allowed_in_debug(self):
        result = run_settings(DEBUG="true")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_allowed_hosts_come_from_environment(self):
        result = run_settings(SECRET_KEY="x" * 50, ALLOWED_HOSTS="api.example.com")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("['api.example.com']", result.stdout)
        self.assertNotIn("'*'", result.stdout)

    def test_secure_cookies_when_debug_is_off(self):
        result = run_settings(SECRET_KEY="x" * 50)
        self.assertTrue(result.stdout.strip().endswith("True"), result.stdout)
