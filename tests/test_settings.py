"""The key comes from the environment, is read live, and is never stored."""
from __future__ import annotations

import json
from pathlib import Path

from ledbetter import settings as app_settings
from ledbetter.jobs import _llm_options


def _no_registry(monkeypatch):
    """Silence every non-environment credential, including the legacy one."""
    monkeypatch.setattr(app_settings, "_registry_env", lambda: None)
    monkeypatch.setattr(app_settings, "_mercury_registry", lambda: None)


def test_process_environment_is_used(monkeypatch):
    monkeypatch.setenv("OPENROUTER_KEY", "test-key-process")
    assert app_settings.resolve_key({}) == ("test-key-process", "process")


def test_api_key_name_is_accepted_too(monkeypatch):
    monkeypatch.delenv("OPENROUTER_KEY", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-alt")
    assert app_settings.resolve_key({}) == ("test-key-alt", "process")


def test_user_environment_is_read_when_the_process_has_none(monkeypatch):
    """setx writes to the user environment; a running app must see it."""
    monkeypatch.delenv("OPENROUTER_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(app_settings, "_registry_env",
                        lambda: ("test-key-user", "user"))
    assert app_settings.resolve_key({}) == ("test-key-user", "user")
    assert app_settings.key_source({}) == "user"


def test_nothing_anywhere_is_reported_honestly(monkeypatch):
    monkeypatch.delenv("OPENROUTER_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    _no_registry(monkeypatch)
    assert app_settings.resolve_key({}) == (None, "none")
    assert app_settings.key_source({}) == "none"


def test_a_stored_key_is_purged_and_never_used(tmp_path, monkeypatch):
    db = tmp_path / "studio.db"
    path = app_settings.path_for(db)
    path.write_text(json.dumps({
        "llm_enabled": True,
        "openrouter_api_key": "test-key-legacy",
        "openrouter_api_key_sealed": "dpapi:bm90LXJlYWw=",
    }, indent=2), encoding="utf-8")
    monkeypatch.delenv("OPENROUTER_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    _no_registry(monkeypatch)

    data = app_settings.load(db)

    assert "openrouter_api_key" not in data
    assert "openrouter_api_key_sealed" not in data
    assert app_settings.resolve_key(data) == (None, "none")
    on_disk = path.read_text(encoding="utf-8")
    assert "test-key-legacy" not in on_disk
    assert "dpapi:" not in on_disk


def test_fingerprint_shows_only_the_tail():
    assert app_settings.fingerprint("sk-or-v1-abcdef") == "...cdef"
    assert app_settings.fingerprint(None) == ""


def test_describe_names_the_layer():
    assert "user environment" in app_settings.describe("user")
    assert app_settings.describe("machine").startswith("the machine")


def test_jobs_resolve_the_environment_key(tmp_path, monkeypatch):
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": True, "llm_provider": "openrouter",
                           "openrouter_model": "test/model"})
    monkeypatch.setenv("OPENROUTER_KEY", "test-key-jobs")
    options = _llm_options(db)
    assert options is not None and options.api_key == "test-key-jobs"

    monkeypatch.delenv("OPENROUTER_KEY", raising=False)
    _no_registry(monkeypatch)
    # No key means no call that could work: the run is deterministic rather
    # than waiting on a model that cannot answer.
    assert _llm_options(db) is None


def test_settings_file_has_no_credential_fields(tmp_path):
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": True, "out_dir": "out"})
    stored = json.loads(Path(app_settings.path_for(db)).read_text(encoding="utf-8"))
    assert set(stored) == {"llm_enabled", "out_dir"}
