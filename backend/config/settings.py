"""
Django settings for the Socratic Tutor backend.

Everything environment-specific comes from environment variables (see the
repo-root .env.example). For local development a .env file at the repo root
is loaded automatically; in production the host sets real env vars.
"""

import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
REPO_ROOT = BASE_DIR.parent

load_dotenv(REPO_ROOT / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes"}


DEBUG = env_bool("DJANGO_DEBUG", default=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false")
    SECRET_KEY = "dev-only-insecure-key"

def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def bare_host(value: str) -> str:
    """Forgive common copy-paste slips: 'https://x.app/' -> 'x.app'."""
    value = value.strip().removeprefix("https://").removeprefix("http://")
    return value.split("/", 1)[0]


ALLOWED_HOSTS = [bare_host(h) for h in env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")]
# Needed for POSTs to Django's own forms (e.g. /admin login) over HTTPS.
# Example: https://your-app.up.railway.app
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# Railway sets RAILWAY_PUBLIC_DOMAIN automatically; trust it without manual config.
RAILWAY_PUBLIC_DOMAIN = os.environ.get("RAILWAY_PUBLIC_DOMAIN", "").strip()
if RAILWAY_PUBLIC_DOMAIN:
    ALLOWED_HOSTS.append(bare_host(RAILWAY_PUBLIC_DOMAIN))
    CSRF_TRUSTED_ORIGINS.append(f"https://{bare_host(RAILWAY_PUBLIC_DOMAIN)}")

# The host's proxy terminates HTTPS and forwards plain HTTP to us; trust its
# X-Forwarded-Proto header so Django knows the original request was HTTPS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "tutor",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves the built React app and admin static files (DECISIONS.md D9).
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ASGI only: we need async views for streaming (SSE). Run with uvicorn.
ASGI_APPLICATION = "config.asgi.application"

# Production: Postgres via DATABASE_URL (Railway sets it). Locally and in tests,
# an empty DATABASE_URL falls back to SQLite. The container's disk is wiped on
# every deploy, so production must not use SQLite or sessions would vanish.
# conn_max_age=0: one connection per request; persistent connections are
# unreliable with Django's async views under ASGI.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip() or f"sqlite:///{BASE_DIR / 'db.sqlite3'}"
DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=0)}

AUTH_PASSWORD_VALIDATORS = []  # no real auth in this app (brief req. 7)

LANGUAGE_CODE = "en-au"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# The Vite build output. WhiteNoise serves its files at the site root
# (/assets/..., /favicon.svg); tutor.views.spa_index serves index.html.
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.exists() else None

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- App config ---
TUTOR_MODEL = os.environ.get("TUTOR_MODEL", "claude-sonnet-5-5")
ASSESSOR_MODEL = os.environ.get("ASSESSOR_MODEL", "claude-haiku-5-5")
TUTOR_EFFORT = os.environ.get("TUTOR_EFFORT", "low")  # low | medium | high
TUTOR_MAX_TOKENS = int(os.environ.get("TUTOR_MAX_TOKENS", "2048"))
STUDENT_TURNS_PER_MINUTE = int(os.environ.get("STUDENT_TURNS_PER_MINUTE", "12"))
LLM_TIMEOUT_SECONDS = float(os.environ.get("LLM_TIMEOUT_SECONDS", "60"))
ASSESSOR_TIMEOUT_SECONDS = float(os.environ.get("ASSESSOR_TIMEOUT_SECONDS", "15"))
SUMMARY_TIMEOUT_SECONDS = float(os.environ.get("SUMMARY_TIMEOUT_SECONDS", "30"))
TOPIC_FILE = REPO_ROOT / os.environ.get("TOPIC_FILE", "data/year8-science-cells.json")

# Log our own app at INFO (e.g. per-reply timing) alongside uvicorn's output.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "tutor": {"handlers": ["console"], "level": "INFO"},
        # e.g. "Invalid HTTP_HOST header" when ALLOWED_HOSTS is misconfigured.
        "django.security": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
