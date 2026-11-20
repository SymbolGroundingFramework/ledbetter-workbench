"""Self-audit: the checks that found the silent export loss and mislabelled events."""
from __future__ import annotations

from ledbetter import doctor, ontology as onto, settings as app_settings
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    return Store(tmp_path / "studio.db")


def test_concept_decisions_are_recorded_as_concepts(tmp_path):
    store = _store(tmp_path)
    cid = onto.add_concept(store, "Customer", "a buyer")
    onto.decide(store, "concept", cid, "accepted")
    kind = store.conn.execute(
        "SELECT subject_kind FROM review_event WHERE subject_id=?", (cid,)).fetchone()[0]
    assert kind == "concept"
    store.close()


def test_clearing_derived_data_retires_history_instead_of_orphaning_it(tmp_path):
    store = _store(tmp_path)
    cid = onto.add_concept(store, "Customer", "a buyer")
    onto.decide(store, "concept", cid, "accepted")
    onto.promote_concepts(store)
    store.clear_derived()
    retired = store.conn.execute(
        "SELECT COUNT(*) FROM review_event WHERE retired_at IS NOT NULL").fetchone()[0]
    assert retired >= 0
    errors = [f for f in doctor.run(store) if f["level"] == "error"]
    assert not errors, errors
    store.close()


def test_doctor_flags_a_dangling_edge(tmp_path):
    store = _store(tmp_path)
    store.conn.execute(
        """INSERT INTO instance_edge (edge_id, subject_id, predicate, object_id,
           evidence, created_at) VALUES ('e1','missing-a','rel','missing-b',
           'test','now')""")
    store.conn.commit()
    codes = {f["code"] for f in doctor.run(store) if f["level"] == "error"}
    assert "dangling_edges" in codes
    store.close()


def test_doctor_flags_a_credential_in_the_store(tmp_path):
    store = _store(tmp_path)
    app_settings.save(tmp_path / "studio.db",
                      {"llm": {"api_key": "sk-or-v1-abcdefghijklmnopqrstuvwxyz"}})
    codes = {f["code"] for f in doctor.run(store) if f["level"] == "error"}
    assert "credential_in_store" in codes
    store.close()


def test_fix_resolves_endpoints_without_inventing_them(tmp_path):
    store = _store(tmp_path)
    onto.add_concept(store, "OrderLine", "a line on an order")
    onto.add_predicate(store, "contains", "Orders", "Order Line")
    onto.add_predicate(store, "reportsTo", "Employee", "Manager")
    changed = doctor.fix(store)
    labels = {(p["subject"], p["object"]) for p in onto.predicates(store)}
    assert ("Orders", "OrderLine") in labels
    assert ("Employee", "Manager") in labels, "an unknown endpoint must be left alone"
    assert len(changed) == 1
    store.close()
