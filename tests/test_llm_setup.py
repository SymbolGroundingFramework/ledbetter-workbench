"""Model setup: honest status, an awareness banner, and a connection test."""
from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from ledbetter import settings as app_settings
from ledbetter.web import create_app


def _no_environment(monkeypatch):
    for name in ("OPENROUTER_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(app_settings, "_registry_env", lambda: None)
    monkeypatch.setattr(app_settings, "_mercury_registry", lambda: None)


def test_status_explains_what_is_missing(tmp_path, monkeypatch):
    _no_environment(monkeypatch)
    status = app_settings.llm_status({"llm_enabled": True})
    assert status["configured"] is False
    assert "OPENROUTER_KEY" in status["reason"]


def test_status_is_configured_with_a_key(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_KEY", "sk-or-v1-test")
    status = app_settings.llm_status({"llm_enabled": True})
    assert status["configured"] is True
    assert status["key_fingerprint"].startswith("...")


def test_ollama_needs_no_key(tmp_path, monkeypatch):
    _no_environment(monkeypatch)
    status = app_settings.llm_status(
        {"llm_enabled": True, "llm_provider": "ollama"})
    assert status["configured"] is True
    assert status["provider"] == "ollama"


def test_banner_appears_when_unconfigured(tmp_path, monkeypatch):
    _no_environment(monkeypatch)
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": False})
    client = TestClient(create_app(str(db), str(tmp_path / "out")))
    page = client.get("/welcome")
    assert "No model connected" in page.text
    assert "only structure is extracted" in page.text


def test_banner_can_be_dismissed(tmp_path, monkeypatch):
    _no_environment(monkeypatch)
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": False, "llm_banner_dismissed": True})
    client = TestClient(create_app(str(db), str(tmp_path / "out")))
    assert "Semantic layer off" not in client.get("/welcome").text


def test_connection_test_reports_unconfigured(tmp_path, monkeypatch):
    _no_environment(monkeypatch)
    from ledbetter.auth import add_user
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": True})
    app = create_app(str(db), str(tmp_path / "out"))
    # the route is admin-only; sign in through the real form
    with TestClient(app) as client:
        from ledbetter.store import Store
        store = Store(db)
        add_user(store, "admin", "admin", "secret-pass")
        store.close()
        client.post("/login", data={"name": "admin", "password": "secret-pass"})
        response = client.post("/settings/test-llm", follow_redirects=False)
    assert response.status_code == 303
    assert "test=off" in response.headers["location"]
