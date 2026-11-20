"""Bugs found by sweeping: bad ids, bogus workspace names, unbounded probes."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from ledbetter import settings as app_settings
from ledbetter import workspaces as ws
from ledbetter.auth import add_user
from ledbetter.llm_extract import LLMOptions
from ledbetter.store import Store
from ledbetter.web import create_app


def _client(tmp_path):
    db = tmp_path / "studio.db"
    store = Store(db)
    add_user(store, "admin", "admin", "secret-pass")
    store.close()
    app = create_app(str(db), str(tmp_path / "dist"))
    client = TestClient(app, raise_server_exceptions=False)
    client.post("/login", data={"name": "admin", "password": "secret-pass"})
    return client, db


def test_unknown_competency_question_is_404_not_500(tmp_path):
    client, _db = _client(tmp_path)
    response = client.post("/methodology/questions/missing-id/check", data={})
    assert response.status_code == 404


def test_unknown_workspace_name_is_ignored(tmp_path):
    client, db = _client(tmp_path)
    store = Store(db)
    ws.set_current(store, "keep-me")
    store.close()
    response = client.post("/workspace", data={"name": "no-such-corpus"},
                           follow_redirects=False)
    assert response.status_code == 303
    store = Store(db)
    assert ws.current(store) == "keep-me"
    store.close()


def test_connection_probe_is_bounded():
    options = LLMOptions(enabled=True, timeout=90, retries=2)
    probe = app_settings.for_connection_test(options)
    assert probe.timeout <= 15
    assert probe.retries == 0
    assert probe.enabled is True


def test_welcome_page_is_get_only(tmp_path):
    client, _db = _client(tmp_path)
    assert client.get("/welcome").status_code == 200
    assert client.post("/welcome", data={}).status_code == 405
