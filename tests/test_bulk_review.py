"""Bulk decisions and reviewer actions on relationships and concepts."""
from __future__ import annotations

from starlette.testclient import TestClient

from ledbetter import ontology as onto
from ledbetter.auth import add_user
from ledbetter.store import Store
from ledbetter.web import create_app


def _app(tmp_path):
    db = tmp_path / "studio.db"
    store = Store(db)
    add_user(store, "admin", "admin", "secret-pass")
    ids = []
    for label, subj, obj in (("places", "Customer", "Order"),
                             ("worksIn", "Employee", "Department")):
        onto.add_predicate(store, label, subj, obj)
        row = store.conn.execute(
            "SELECT predicate_id FROM predicate WHERE label=?", (label,)).fetchone()
        ids.append(row["predicate_id"])
    store.close()
    return create_app(str(db), str(tmp_path / "out")), db, ids


def _signed_in(app):
    client = TestClient(app)
    client.post("/login", data={"name": "admin", "password": "secret-pass"})
    return client


def test_bulk_accept_decides_every_selected_predicate(tmp_path):
    app, db, ids = _app(tmp_path)
    client = _signed_in(app)
    response = client.post("/ontology/bulk", data={
        "kind": "predicate", "status": "accepted", "ids": ids},
        follow_redirects=False)
    assert response.status_code == 303
    store = Store(db)
    accepted = [r["label"] for r in store.conn.execute(
        "SELECT label FROM predicate WHERE status='accepted'")]
    store.close()
    assert set(accepted) == {"places", "worksIn"}


def test_bulk_skips_unknown_ids_without_inventing(tmp_path):
    app, db, _ids = _app(tmp_path)
    client = _signed_in(app)
    client.post("/ontology/bulk", data={
        "kind": "predicate", "status": "accepted", "ids": ["nope", "also-nope"]},
        follow_redirects=False)
    store = Store(db)
    assert store.conn.execute(
        "SELECT COUNT(*) FROM review_event WHERE subject_id='nope'").fetchone()[0] == 0
    store.close()


def test_relationships_page_offers_bulk_and_filter(tmp_path):
    app, _db, _ids = _app(tmp_path)
    client = _signed_in(app)
    page = client.get("/relationships?status=proposed")
    assert page.status_code == 200
    assert "Accept selected" in page.text
    assert 'name="ids"' in page.text
    assert "places" in page.text


def test_concept_page_offers_decisions(tmp_path):
    app, db, _ids = _app(tmp_path)
    store = Store(db)
    cid = onto.add_concept(store, "CustomerOfPage", "a buyer")
    store.close()
    client = _signed_in(app)
    page = client.get(f"/ontology/concept/{cid}")
    assert "Decision" in page.text
    assert "Accept" in page.text and "Reject" in page.text
