import importlib

import config.settings as settings_module


def load_settings(monkeypatch, **env):
    for name in ["DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS", "RAILWAY_PUBLIC_DOMAIN"]:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return importlib.reload(settings_module)


def test_allowed_hosts_forgive_scheme_and_slash(monkeypatch):
    s = load_settings(monkeypatch, DJANGO_ALLOWED_HOSTS="https://x.up.railway.app/, localhost")
    assert s.ALLOWED_HOSTS == ["x.up.railway.app", "localhost"]


def test_railway_domain_is_trusted_automatically(monkeypatch):
    s = load_settings(monkeypatch, DJANGO_ALLOWED_HOSTS="localhost", RAILWAY_PUBLIC_DOMAIN="x.up.railway.app")
    assert "x.up.railway.app" in s.ALLOWED_HOSTS
    assert "https://x.up.railway.app" in s.CSRF_TRUSTED_ORIGINS


def teardown_module():
    importlib.reload(settings_module)  # leave settings as the test run configured them
