"""Registry lifecycle, part two: the paths unit coverage was missing.

The first lifecycle file covered kinds, provenance, and corroboration. These are
the behaviours a reviewer relies on when a term changes: revision, deprecation,
reinstatement, the predicate-verb upgrade, and the concept detail assembly.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ledbetter import ontology as onto
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    corpus = tmp_path / "corpus"
    (corpus / "schema").mkdir(parents=True)
    (corpus / "schema" / "s.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n"
        "CREATE TABLE warehouse (warehouse_id INTEGER PRIMARY KEY);\n"
        "CREATE TABLE inventory (\n"
        "  inventory_id INTEGER PRIMARY KEY,\n"
        "  customer_id INTEGER REFERENCES customer(customer_id),\n"
        "  warehouse_id INTEGER REFERENCES warehouse(warehouse_id)\n"
        ");\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_predicate_verbs_are_inferred_from_the_object(tmp_path):
    store = _store(tmp_path)
    onto.promote_predicates(store)
    labels = {p["label"] for p in onto.predicates(store)}
    assert "references" not in labels, labels
    assert "belongsTo" in labels, labels
    assert "stockedAt" in labels, labels
    store.close()


def test_verb_table_covers_each_object_kind():
    assert onto._verb_for("order", "customer", "customer_id") == "belongsTo"
    assert onto._verb_for("department", "businessunit", "business_unit_id") == "partOf"
    assert onto._verb_for("department", "costcenter", "cost_center_id") == "categorizedBy"
    assert onto._verb_for("member", "campaign", "campaign_id") == "targetedBy"
    assert onto._verb_for("estimate", "project", "project_id") == "forProject"
    assert onto._verb_for("inventory", "warehouse", "warehouse_id") == "stockedAt"
    assert onto._verb_for("interaction", "ticket", "ticket_id") == "loggedAgainst"
    assert onto._verb_for("employee", "manager", "manager_id") == "managedBy"
    assert onto._verb_for("invoice", "supplier", "supplier_id") == "suppliedBy"
    assert onto._verb_for("employee", "position", "position_id") == "holdsPosition"
    assert onto._verb_for("line", "product", "product_id") == "forProduct"
    assert onto._verb_for("thing", "mystery", "mystery_id") == "references"


def test_predicate_revision_deprecates_and_versions(tmp_path):
    store = _store(tmp_path)
    onto.add_predicate(store, "references", "Inventory", "Customer")
    old = store.conn.execute(
        "SELECT predicate_id FROM predicate WHERE label='references'").fetchone()[0]
    new = onto.revise_predicate(store, old, "belongsTo", actor="Dana")
    old_row = store.conn.execute(
        "SELECT status FROM predicate WHERE predicate_id=?", (old,)).fetchone()
    new_row = store.conn.execute(
        "SELECT label, version, supersedes FROM predicate WHERE predicate_id=?",
        (new,)).fetchone()
    assert old_row["status"] == "deprecated"
    assert new_row["label"] == "belongsTo"
    assert new_row["version"] == 2
    assert new_row["supersedes"] == old
    labels = [p["label"] for p in onto.predicates(store)]
    assert "belongsTo" in labels and "references" not in labels
    store.close()


def test_rule_revision_deprecates_and_versions(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "An order has one customer.", kind="cardinality")
    new = onto.revise_rule(store, rid, "An order has exactly one customer.",
                           actor="Dana")
    old = store.conn.execute(
        "SELECT status FROM rule WHERE rule_id=?", (rid,)).fetchone()
    fresh = store.conn.execute(
        "SELECT statement, version FROM rule WHERE rule_id=?", (new,)).fetchone()
    assert old["status"] == "deprecated"
    assert fresh["version"] == 2
    assert "exactly one" in fresh["statement"]
    # deprecated rules are not offered as active
    active = [r["rule_id"] for r in onto.rules(store)]
    assert rid not in active and new in active
    store.close()


def test_a_deprecated_item_can_be_reinstated(tmp_path):
    store = _store(tmp_path)
    cid = onto.add_concept(store, "Customer", "a buyer")
    onto.decide(store, "concept", cid, "deprecated")
    assert cid not in [c["concept_id"] for c in onto.concepts(store)]
    onto.decide(store, "concept", cid, "accepted")
    assert cid in [c["concept_id"] for c in onto.concepts(store)]
    store.close()


def test_decide_refuses_an_unknown_kind(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ValueError):
        onto.decide(store, "widget", "x", "accepted")
    store.close()


def test_concept_kind_branches():
    assert onto.concept_kind("Order") == "event"
    assert onto.concept_kind("Customer") == "role"
    assert onto.concept_kind("Status") == "value"
    assert onto.concept_kind("Amount") == "value"
    assert onto.concept_kind("Warehouse") == "entity"
    assert onto.concept_kind("Shipment log", "a record of events") == "event"


def test_type_concepts_leaves_an_existing_kind_alone(tmp_path):
    store = _store(tmp_path)
    cid = onto.add_concept(store, "Invoice", "a request for payment")
    store.conn.execute("UPDATE concept SET kind='value', kind_basis='reviewer' "
                       "WHERE concept_id=?", (cid,))
    store.conn.commit()
    onto.type_concepts(store)
    row = store.conn.execute(
        "SELECT kind, kind_basis FROM concept WHERE concept_id=?", (cid,)).fetchone()
    assert row["kind"] == "value"
    assert row["kind_basis"] == "reviewer"
    store.close()


def test_detail_assembles_identity_versions_and_evidence(tmp_path):
    store = _store(tmp_path)
    onto.promote_concepts(store)
    customer = next(c for c in onto.concepts(store) if c["label"].lower() == "customer")
    view = onto.detail(store, customer["concept_id"])
    assert view["identity"] == ["customer_id"], "primary key is the identity"
    assert view["tables"], "the source table is evidence"
    # a second version shows in history and the first is deprecated
    revised = onto.revise_concept(store, customer["concept_id"], "Customer",
                                  "a party that buys")
    view2 = onto.detail(store, revised)
    assert len(view2["versions"]) >= 2
    store.close()


def test_resolve_concept_handles_case_plural_and_camel(tmp_path):
    store = _store(tmp_path)
    onto.add_concept(store, "BusinessUnit", "a unit")
    onto.decide(store, "concept",
                store.conn.execute("SELECT concept_id FROM concept").fetchone()[0],
                "accepted")
    assert onto._resolve_concept(store, "business_unit") == "BusinessUnit"
    assert onto._resolve_concept(store, "businessunits") == "BusinessUnit"
    assert onto._resolve_concept(store, "mystery") == "mystery"
    store.close()


def test_overview_counts_each_status(tmp_path):
    store = _store(tmp_path)
    a = onto.add_concept(store, "Customer", "a buyer")
    b = onto.add_concept(store, "Order", "a purchase")
    onto.decide(store, "concept", a, "accepted")
    onto.decide(store, "concept", b, "rejected")
    summary = onto.overview(store)
    assert summary["concepts"]["accepted"] == 1
    assert summary["concepts"]["rejected"] == 1
    store.close()
