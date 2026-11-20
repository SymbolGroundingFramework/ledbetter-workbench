"""The governed ontology registry: store, promote, review, version."""
from __future__ import annotations

from ledbetter import ontology as onto
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DDL = """
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, status TEXT);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  status TEXT CHECK (status IN ('new','paid','shipped'))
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


def test_promote_turns_inference_into_stored_proposals(tmp_path):
    store = _store(tmp_path)
    n = onto.promote_predicates(store)
    assert n >= 1
    preds = onto.predicates(store, "proposed")
    assert any(p["label"] == "placedBy" and p["subject"] == "orders"
               and p["object"] == "customers" for p in preds)
    # idempotent
    assert onto.promote_predicates(store) == 0
    store.close()


def test_promote_rules_from_structure(tmp_path):
    store = _store(tmp_path)
    n = onto.promote_rules(store)
    assert n >= 1
    statements = " ".join(r["statement"] for r in onto.rules(store, "proposed"))
    assert "must be one of" in statements or "must have a" in statements
    store.close()


def test_decide_accepts_and_records(tmp_path):
    store = _store(tmp_path)
    onto.promote_predicates(store)
    pred = onto.predicates(store, "proposed")[0]
    onto.decide(store, "predicate", pred["predicate_id"], "accepted", actor="Dana")
    assert onto.predicates(store, "accepted")
    event = store.conn.execute(
        "SELECT action, actor FROM review_event WHERE subject_id=?",
        (pred["predicate_id"],)).fetchone()
    assert event["action"] == "accept" and event["actor"] == "Dana"
    store.close()


def test_revise_concept_versions_and_deprecates(tmp_path):
    store = _store(tmp_path)
    cid = onto.add_concept(store, "Customer", "a buyer", domain="crm")
    onto.decide(store, "concept", cid, "accepted")
    new_id = onto.revise_concept(store, cid, "Client", "the party that buys")
    old = store.conn.execute("SELECT status, version FROM concept WHERE concept_id=?",
                             (cid,)).fetchone()
    new = store.conn.execute(
        "SELECT status, version, label, supersedes FROM concept WHERE concept_id=?",
        (new_id,)).fetchone()
    assert old["status"] == "deprecated"
    assert new["version"] == 2 and new["label"] == "Client"
    assert new["supersedes"] == cid
    store.close()


def test_revise_predicate_versions_and_deprecates(tmp_path):
    store = Store(tmp_path / "studio.db")
    pid = onto.add_predicate(store, "references", "orders", "customers")
    new_id = onto.revise_predicate(store, pid, "placedBy")
    old = store.conn.execute(
        "SELECT status FROM predicate WHERE predicate_id=?", (pid,)).fetchone()
    new = store.conn.execute(
        "SELECT version, label, supersedes FROM predicate WHERE predicate_id=?",
        (new_id,)).fetchone()
    assert old["status"] == "deprecated"
    assert new["version"] == 2 and new["label"] == "placedBy"
    assert new["supersedes"] == pid
    store.close()


def test_revise_rule_versions_and_deprecates(tmp_path):
    store = Store(tmp_path / "studio.db")
    rid = onto.add_rule(store, "Every order must have a customer.", kind="cardinality")
    new_id = onto.revise_rule(store, rid, "Every Order is placed by exactly one Customer.")
    old = store.conn.execute(
        "SELECT status FROM rule WHERE rule_id=?", (rid,)).fetchone()
    new = store.conn.execute(
        "SELECT version, statement, supersedes FROM rule WHERE rule_id=?",
        (new_id,)).fetchone()
    assert old["status"] == "deprecated"
    assert new["version"] == 2 and new["supersedes"] == rid
    store.close()


def test_concept_detail_assembles_everything(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "a buyer", domain="crm")
    onto.decide(store, "concept", cid, "accepted")
    onto.add_predicate(store, "places", "Customer", "Order")
    view = onto.detail(store, cid)
    assert view is not None
    assert view["concept"]["label"] == "Customer"
    assert any(p["label"] == "places" for p in view["predicates"])
    store.close()


def test_concept_detail_404_for_unknown(tmp_path):
    store = Store(tmp_path / "studio.db")
    assert onto.detail(store, "nope") is None
    store.close()


def test_curate_marks_concept_and_writes_definition(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "", domain="crm")
    onto.curate(store, cid, "A party that buys goods or services.", actor="Dana")
    row = store.conn.execute(
        "SELECT definition, curated FROM concept WHERE concept_id=?", (cid,)).fetchone()
    assert row["curated"] == 1
    assert "buys goods" in row["definition"]
    store.close()


def test_decide_refuses_unknown_target(tmp_path):
    store = Store(tmp_path / "studio.db")
    import pytest
    with pytest.raises(ValueError):
        onto.decide(store, "concept", "nonexistent-id", "accepted")
    n = store.conn.execute(
        "SELECT COUNT(*) FROM review_event WHERE subject_id='nonexistent-id'").fetchone()[0]
    assert n == 0
    store.close()


def test_deprecated_hidden_from_active_views(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "a buyer")
    onto.decide(store, "concept", cid, "accepted")
    new_id = onto.revise_concept(store, cid, "Client", "the party that buys")
    active = [c["label"] for c in onto.concepts(store)]
    assert "Client" in active and "Customer" not in active
    everything = [c["label"] for c in onto.concepts(store, include_deprecated=True)]
    assert "Customer" in everything
    store.close()
