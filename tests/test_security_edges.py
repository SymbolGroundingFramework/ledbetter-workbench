"""Security edges: archive traversal, rendered content, unverifiable quotes."""
from __future__ import annotations

import zipfile
from pathlib import Path

from ledbetter.store import Store
from ledbetter.pipeline import run_ingest


def test_zip_slip_member_is_refused(tmp_path):
    archive_path = tmp_path / "corpus.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../escaped.txt", "should never be written outside")
        archive.writestr("schema/ok.sql", "CREATE TABLE t (id INTEGER PRIMARY KEY);")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(archive_path))
    store.close()
    assert not (tmp_path.parent / "escaped.txt").exists()
    assert not (tmp_path / "escaped.txt").exists()


def test_a_definition_containing_script_is_escaped_on_the_page(tmp_path):
    from starlette.testclient import TestClient
    from ledbetter.auth import add_user
    from ledbetter import ontology as onto
    from ledbetter.web import create_app

    db = tmp_path / "studio.db"
    store = Store(db)
    add_user(store, "admin", "admin", "secret-pass")
    cid = onto.add_concept(store, "Customer",
                           "<script>alert('x')</script> a party that buys")
    onto.decide(store, "concept", cid, "accepted")
    store.close()
    client = TestClient(create_app(str(db), str(tmp_path / "dist")))
    client.post("/login", data={"name": "admin", "password": "secret-pass"})
    page = client.get(f"/ontology/concept/{cid}")
    assert page.status_code == 200
    assert "<script>alert('x')</script>" not in page.text
    assert "&lt;script&gt;" in page.text


def test_busy_timeout_is_configured(tmp_path):
    store = Store(tmp_path / "studio.db")
    assert store.conn.execute("PRAGMA busy_timeout").fetchone()[0] >= 30000
    store.close()


def test_anonymous_workspace_switch_is_refused(tmp_path):
    """Switching the corpus is a signed-in action; it used to be open."""
    from starlette.testclient import TestClient
    from ledbetter import settings as app_settings
    from ledbetter.auth import add_user
    from ledbetter.store import Store
    from ledbetter.web import create_app

    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": False})
    store = Store(db)
    add_user(store, "admin", "admin", "secret-pass")
    store.close()
    client = TestClient(create_app(str(db), str(tmp_path / "dist")),
                        raise_server_exceptions=False)
    assert client.post("/workspace", data={"name": "ALL"}).status_code == 401
    assert client.post("/settings/dismiss-llm").status_code == 401
