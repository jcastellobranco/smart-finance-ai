"""Settings for running the test suite without Postgres or Redis.

Usage: python manage.py test --settings=config.settings_test
"""

import os
import tempfile

os.environ.setdefault("SECRET_KEY", "test-only-secret-key")
# Read at import by settings.py; unused because DATABASES is overridden below.
os.environ.setdefault("POSTGRES_PASSWORD", "unused-in-tests")

from .settings import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

MEDIA_ROOT = tempfile.mkdtemp(prefix="smart-finance-test-media-")

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# The test client speaks plain HTTP; without this every request gets a 301
# unless DEBUG=true happens to be set.
SECURE_SSL_REDIRECT = False
