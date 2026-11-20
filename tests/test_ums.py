"""UMS seam: descriptor + candidates match the tabular-lane contract."""
from __future__ import annotations

import yaml

from ledbetter import ontology as onto, ums
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DDL = """
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, email TEXT);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  status TEXT
);
"""


def _store(tmp_path) -> Store:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(DDL, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_descriptor_matches_contract(tmp_path):
    store = _store(tmp_path)
    sid = store.conn.execute("SELECT source_id FROM source_table LIMIT 1").fetchone()[0]
    descriptor = ums.describe_source(store, sid, "testco")
    # contract keys
    assert set(descriptor) >= {"source", "connection", "snapshot", "tables"}
    assert descriptor["snapshot"]["strategy"] == "full"
    assert descriptor["connection"]["driver"] == "csv"
    assert "password" not in str(descriptor).lower()
    # the event table has grain + participants with legal roles
    orders = next(t for t in descriptor["tables"] if t["name"] == "orders")
    assert orders["grain"] == ["order_id"]
    assert orders["role"] == "event"
    assert orders["entity_class"] in ums.ENTITY_CLASSES
    assert all(p["role"] in ums.ROLES for p in orders["participants"])
    assert any(p["from"] == "customer_id" for p in orders["participants"])
    # human-stated predicate present
    assert orders["predicate"]
    store.close()


def test_write_descriptor_and_candidates(tmp_path):
    store = _store(tmp_path)
    sid = store.conn.execute("SELECT source_id FROM source_table LIMIT 1").fetchone()[0]
    out = tmp_path / "ums"
    path = ums.write_descriptor(store, sid, out, "testco")
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert loaded["source"]["id"] == "testco"
    cpath = ums.write_candidates(store, out)
    assert cpath.name == "candidates.jsonl"
    store.close()
