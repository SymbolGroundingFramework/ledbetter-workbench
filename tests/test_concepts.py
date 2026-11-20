"""Concepts: a view over grounded terms, never a merge."""
from __future__ import annotations

from pathlib import Path

from ledbetter.concepts import build_concepts
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store, now

CRM = """-- A party that buys goods from us.
CREATE TABLE crm.customer (
    cust_id INTEGER PRIMARY KEY,
    cust_nm  TEXT
);
"""

ERP = """-- The buyer of record for billing.
CREATE TABLE erp.client (
    client_id INTEGER PRIMARY KEY,
    client_name TEXT
);
"""


def _store(tmp_path: Path) -> Store:
    root = tmp_path / "corpus"
    (root / "a").mkdir(parents=True)
    (root / "b").mkdir(parents=True)
    (root / "a" / "crm.sql").write_text(CRM, encoding="utf-8")
    (root / "b" / "erp.sql").write_text(ERP, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    return store


def _propose(store: Store, a: str, b: str, relation: str = "sameConcept",
             status: str = "proposed", confidence: float = 0.8) -> None:
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, file_a, file_b, relation, confidence,
            method, status, why, quote_a, quote_b, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (f"p-{a}-{b}", a, b, "a/crm.sql", "b/erp.sql", relation, confidence,
         "test", status, "test reason", "quote a", "quote b", now()))
    store.conn.commit()


def test_equivalent_terms_become_one_concept(tmp_path):
    store = _store(tmp_path)
    _propose(store, "customer", "client")

    view = build_concepts(store)
    grouped = [c for c in view["concepts"] if len(c["aliases"]) > 1]
    assert grouped, "customer and client should share a concept"
    names = {alias["name"] for alias in grouped[0]["aliases"]}
    assert names == {"customer", "client"}
    assert grouped[0]["label"].lower() in {"customer", "client"}
    assert grouped[0]["confidence"] == 0.8
    store.close()


def test_rejected_proposals_never_group(tmp_path):
    store = _store(tmp_path)
    _propose(store, "customer", "client", status="rejected")

    view = build_concepts(store)
    assert not [c for c in view["concepts"] if len(c["aliases"]) > 1]
    store.close()


def test_non_equivalence_stays_a_link(tmp_path):
    store = _store(tmp_path)
    _propose(store, "customer", "client", relation="broader")

    view = build_concepts(store)
    assert not [c for c in view["concepts"] if len(c["aliases"]) > 1]
    assert any(link["relation"] == "broader" for link in view["links"])
    store.close()


def test_every_alias_carries_its_quote_and_file(tmp_path):
    store = _store(tmp_path)
    _propose(store, "customer", "client")

    view = build_concepts(store)
    for concept in view["concepts"]:
        for alias in concept["aliases"]:
            assert (alias["quote"] or "").strip()
            assert alias["file"]
    store.close()


def test_concepts_page_renders(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from ledbetter.web import create_app

    store = _store(tmp_path)
    _propose(store, "customer", "client")
    store.close()

    monkeypatch.setenv("LEDBETTER_DEMO", "1")
    app = create_app(db_path=str(tmp_path / "studio.db"),
                     out_dir=str(tmp_path / "out"),
                     dist_dir=str(tmp_path / "dist"))
    with TestClient(app) as client:
        response = client.get("/concepts")
    assert response.status_code == 200
    assert "customer" in response.text.lower()


def test_distinct_decision_is_a_link_not_a_merge(tmp_path):
    store = _store(tmp_path)
    _propose(store, "customer", "client", status="distinct")

    view = build_concepts(store)
    assert not [c for c in view["concepts"] if len(c["aliases"]) > 1]
    assert any(link["relation"] == "distinct" for link in view["links"])
    store.close()


def test_a_table_without_a_comment_is_still_an_alias(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "a.sql").write_text("CREATE TABLE buyer (id INTEGER);\n", encoding="utf-8")
    (root / "b.sql").write_text(
        "-- A customer is the party that pays.\nCREATE TABLE customer (id INTEGER);\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    _propose(store, "buyer", "customer")

    view = build_concepts(store)
    names = {alias["name"] for concept in view["concepts"]
             for alias in concept["aliases"]}
    assert "buyer" in names
    store.close()
