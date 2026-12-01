"""Settings for pytest: safe defaults so tests run without a .env file."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-insecure-key")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-real")  # tests never call the real API

from .settings import *  # noqa: E402,F401,F403
