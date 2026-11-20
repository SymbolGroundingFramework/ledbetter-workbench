"""Switching corpora: a filter that is honest, and demo cards that act."""
from __future__ import annotations

import re

from starlette.testclient import TestClient

from ledbetter import settings as app_settings
from ledbetter import workspaces as ws
from ledbetter.auth import add_user
from ledbetter.store import Store
from ledbetter.web import create_app


def _app(tmp_path):
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": False})
    store = Store(db)
    add_user(store, "admin", "admin", "secret-pass")
    for unit, name in (("complex", "a.sql"), ("conglomerate", "b.sql")):
        store.conn.execute(
            """INSERT INTO source (source_id, kind, uri, display_name, sha256,
               byte_size, captured_at, system, department, status, context)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (f"s-{unit}", "ddl", f"C:/x/demo_corpus/{unit}/schema/{name}",
             name, "hash", 10, "2026-11-20T00:00:00Z", "", "", "parsed", ""))
    store.conn.commit()
    store.close()
    app = create_app(str(db), str(tmp_path / "dist"))
    client = TestClient(app, raise_server_exceptions=False)
    client.post("/login", data={"name": "admin", "password": "secret-pass"})
    return client, db


def _rows(html: str) -> int:
    return len(re.findall(r"/sources/[^/\"']+/view", html))


def test_default_is_all_corpora(tmp_path):
    client, db = _app(tmp_path)
    store = Store(db)
    assert ws.current(store) == ws.ALL
    store.close()
    page = client.get("/sources")
    assert page.status_code == 200
    assert _rows(page.text) == 2
    assert "Showing" not in page.text, "no scope banner when everything is shown"


def test_scoping_filters_sources_and_says_so(tmp_path):
    client, _db = _app(tmp_path)
    client.post("/workspace", data={"name": "complex"}, follow_redirects=False)
    page = client.get("/sources")
    assert _rows(page.text) == 1, "only the chosen corpus is listed"
    assert "Showing" in page.text
    assert "Atlas" in page.text, "the banner names the company, not just the folder"
    assert "whole register" in page.text, "it must say the other pages are not filtered"


def test_all_resets_the_filter(tmp_path):
    client, _db = _app(tmp_path)
    client.post("/workspace", data={"name": "complex"}, follow_redirects=False)
    client.post("/workspace", data={"name": "all"}, follow_redirects=False)
    page = client.get("/sources")
    assert _rows(page.text) == 2
    assert "Showing" not in page.text


def test_unknown_corpus_is_ignored(tmp_path):
    client, db = _app(tmp_path)
    client.post("/workspace", data={"name": "nope"}, follow_redirects=False)
    store = Store(db)
    assert ws.current(store) == ws.ALL
    store.close()


def test_demo_data_offers_analyze_and_view(tmp_path):
    client, _db = _app(tmp_path)
    page = client.get("/demo-data")
    assert page.status_code == 200
    assert 'action="/analysis/start"' in page.text
    assert 'name="folder" value="demo_corpus/' in page.text
    assert 'name="clean" value="1"' in page.text, \
        "switching a demo must clear the register, not blend two companies"
    assert 'action="/workspace"' in page.text
