"""Registry behaviour that the pages depend on but no page test covered:
concept kinds, acceptance provenance, predicate naming, and corroboration."""
from __future__ import annotations

from datetime import datetime, timezone

from ledbetter import ontology as onto
from ledbetter.store import Store


def test_concept_kinds_are_classified_and_typed(tmp_path):
    store = Store(tmp_path / "studio.db")
    assert onto.concept_kind("Order") == "event"
    assert onto.concept_kind("Customer") == "role"
    assert onto.concept_kind("Status") == "value"
    assert onto.concept_kind("Warehouse") == "entity"
    onto.add_concept(store, "Invoice", "a request for payment")
    typed = onto.type_concepts(store)
    assert typed == 1
    row = store.conn.execute(
        "SELECT kind FROM concept WHERE label='Invoice'").fetchone()
    assert row["kind"] in ("event", "entity", "role", "value")
    # a second pass changes nothing
    assert onto.type_concepts(store) == 0
    store.close()


def test_acceptance_provenance_distinguishes_auto_from_human(tmp_path):
    store = Store(tmp_path / "studio.db")
    human = onto.add_concept(store, "Customer", "a buyer")
    auto = onto.add_concept(store, "Order", "a purchase")
    onto.decide(store, "concept", human, "accepted", actor="Dana")
    onto.decide(store, "concept", auto, "accepted", actor="auto:triage")
    assert onto.acceptance_provenance(store, human) == "human"
    assert onto.acceptance_provenance(store, auto) == "auto"
    unreviewed = onto.add_concept(store, "Ghost", "nothing decided")
    assert onto.acceptance_provenance(store, unreviewed) == "unreviewed"
    store.close()


def test_references_are_upgraded_to_named_verbs(tmp_path):
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n"
        "CREATE TABLE sales_order (\n"
        "  order_id INTEGER PRIMARY KEY,\n"
        "  customer_id INTEGER REFERENCES customer(customer_id)\n"
        ");\n", encoding="utf-8")
    from ledbetter.pipeline import run_discover, run_ingest
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    onto.promote_predicates(store)
    upgraded = onto.upgrade_predicate_names(store)
    labels = [p["label"] for p in onto.predicates(store)]
    assert "references" not in labels, labels
    assert upgraded >= 0          # 0 when the FK already produced a named verb
    store.close()


def test_corroboration_matches_a_stated_rule_to_enforcement(tmp_path):
    store = Store(tmp_path / "studio.db")
    from ledbetter import relrules
    # a stated rule (prose) and an enforced one (schema) about the same subject
    store.conn.execute(
        """INSERT INTO rule (rule_id, statement, kind, subject, expression,
           evidence, status, source, version, created_at)
           VALUES ('r1','An invoice must have a status.', 'required',
                   'invoice','','doc.md','accepted','llm:prose',1,?)""",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"),))
    store.conn.execute(
        """INSERT INTO rule (rule_id, statement, kind, subject, expression,
           evidence, status, source, version, created_at)
           VALUES ('r2','invoice.status must not be null', 'required',
                   'invoice','status NOT NULL','ddl.sql','accepted',
                   'inferred:structure',1,?)""",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"),))
    store.conn.commit()
    report = onto.corroboration(store)
    assert report["stated_rules"] == 1
    assert report["enforcement_rules"] == 1
    assert report["corroborated"] == 1
    assert "invoice" in report["corroborated_rules"][0]["shared_terms"] or \
        "status" in report["corroborated_rules"][0]["shared_terms"]
    store.close()
