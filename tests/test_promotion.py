"""Promotion: candidates and defined terms become proposals; nothing is silent."""
from __future__ import annotations

from starlette.testclient import TestClient

from ledbetter import ontology as onto, settings as app_settings
from ledbetter.auth import add_user
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.web import create_app


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, "demo_corpus/easy")
    run_discover(store, str(tmp_path / "out"))
    return store


def test_promotion_creates_concepts_from_structure_and_prose(tmp_path):
    store = _store(tmp_path)
    assert store.conn.execute("SELECT COUNT(*) FROM concept").fetchone()[0] == 0
    created = onto.promote_concepts(store)
    assert created >= 4
    rows = {r["label"].lower(): r for r in store.conn.execute(
        "SELECT label, definition, source FROM concept")}
    assert "customer" in rows, "a table must become a concept"
    assert "active customer" in rows, "a defined term must become a concept"
    assert rows["active customer"]["source"] == "defined:prose"
    store.close()


def test_promotion_skips_sentences_and_duplicate_casing(tmp_path):
    store = _store(tmp_path)
    onto.promote_concepts(store)
    labels = [r[0].lower() for r in store.conn.execute("SELECT label FROM concept")]
    assert len(labels) == len(set(labels)), f"duplicate casing promoted: {labels}"
    assert not any("tiny corpus" in label for label in labels), \
        "a README sentence must not become a concept"
    assert not any(label.startswith(("a ", "an ", "the ")) for label in labels)
    store.close()


def test_promotion_is_idempotent(tmp_path):
    store = _store(tmp_path)
    first = onto.promote_concepts(store)
    second = onto.promote_concepts(store)
    assert first >= 1
    assert second == 0
    store.close()


def test_promotion_reports_what_it_did(tmp_path):
    db = tmp_path / "studio.db"
    app_settings.save(db, {"llm_enabled": False})
    store = Store(db)
    add_user(store, "admin", "admin", "secret-pass")
    run_ingest(store, "demo_corpus/easy")
    store.close()
    app = create_app(str(db), str(tmp_path / "dist"))
    client = TestClient(app, raise_server_exceptions=False)
    client.post("/login", data={"name": "admin", "password": "secret-pass"})
    response = client.post("/ontology/promote", follow_redirects=False)
    assert response.status_code == 303
    location = response.headers["location"]
    assert "promoted=" in location, "the button must say what it promoted"
    page = client.get(location)
    assert "promoted" in page.text.lower()
    assert "concept(s)" in page.text
