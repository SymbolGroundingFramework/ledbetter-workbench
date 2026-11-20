"""Two layers: structural evidence vs. inferred semantic candidates."""
from __future__ import annotations

from ledbetter import relrules
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DDL = """
CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  status TEXT
);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  status TEXT CHECK (status IN ('new','paid','shipped')),
  total REAL CHECK (total >= 0)
);
CREATE TABLE invoices (
  invoice_id INTEGER PRIMARY KEY,
  customer_id INTEGER,
  status TEXT CHECK (status IN ('draft','sent','paid'))
);
CREATE TABLE notes (note_id INTEGER PRIMARY KEY, body TEXT);
"""


def _store(tmp_path) -> Store:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(DDL, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_structural_fk_edges_and_hubs(tmp_path):
    store = _store(tmp_path)
    data = relrules.structure(store)
    targets = {(e["from_table"], e["to_table"]) for e in data["fks"]}
    assert ("orders", "customers") in targets
    assert data["hubs"][0][0] == "customers"
    assert "notes" in data["orphans"]
    store.close()


def test_inferred_relationships_are_named_predicates(tmp_path):
    store = _store(tmp_path)
    candidates = relrules.infer_relationships(store)
    triples = {(c["subject"], c["predicate"], c["object"]) for c in candidates}
    # orders -> placedBy -> customers, from the FK
    assert ("orders", "placedBy", "customers") in triples
    # every candidate cites evidence
    assert all(c["evidence"] for c in candidates)
    # invoices.customer_id has no FK -> weak candidate
    weak = [c for c in candidates if c["subject"] == "invoices"]
    assert weak and all(c["status"] == "weak candidate" for c in weak)
    store.close()


def test_enum_conflict_and_gap(tmp_path):
    store = _store(tmp_path)
    data = relrules.rules(store)
    assert "status" in {c["column"] for c in data["conflicts"]}
    assert ("customers", "status") in {(g["table"], g["column"]) for g in data["gaps"]}
    store.close()


def test_candidate_business_rules_are_statements(tmp_path):
    store = _store(tmp_path)
    data = relrules.rules(store)
    statements = " ".join(r["statement"] for r in data["candidate_rules"])
    assert "must be one of" in statements  # enum -> allowed-values rule
    assert "must have a" in statements      # not null -> required rule
    assert all(r["evidence"] for r in data["candidate_rules"])
    store.close()
