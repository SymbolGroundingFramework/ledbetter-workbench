"""Guardrails: accepted rules compile to SHACL and validate instance data."""
from __future__ import annotations

from rdflib.namespace import RDF, SH

from ledbetter import guardrails, ontology as onto
from ledbetter.model import Candidate
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    # a shape only compiles for a class the ontology declares
    for label in ("Status", "Customer", "Order", "Shipment", "Invoice",
                  "Employee", "Contract"):
        onto.decide(store, "concept", onto.add_concept(store, label, f"a {label.lower()}"),
                    "accepted")
    store.conn.execute(
        """INSERT OR IGNORE INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, status) VALUES ('s','other','u','x','h',1,'t','parsed')""")
    store.conn.commit()
    # real columns and a real predicate: shapes must point at declared properties
    for label in ("Status.value", "Customer.email", "Contract.start_dt",
                  "Contract.end_dt"):
        store.add_candidate(Candidate(kind="property", label=label, anchor=label,
                                      line=1, extractor="ddl"), "s")
    onto.add_predicate(store, "reportsTo", "Employee", "Manager")
    return store


def test_allowed_values_rule_compiles_to_shacl(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "A status must be one of: new, paid, shipped.",
                        kind="allowed values", subject="Status")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    assert len(shapes) > 0
    assert meta[0]["expressible"] is True
    text = shapes.serialize(format="turtle")
    assert "sh:in" in text and "new" in text
    store.close()


def test_required_rule_compiles_min_count(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "Every Customer must have a email.",
                        kind="required", subject="Customer")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    text = shapes.serialize(format="turtle")
    assert "minCount" in text
    store.close()


def test_prose_only_rule_is_not_expressible(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(
        store, "A manager may not report to themselves, directly or indirectly.",
        kind="conditional", subject="Manager")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    assert meta[0]["expressible"] is False
    store.close()


def test_validate_runs_and_records(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "A status must be one of: new, paid, shipped.",
                        kind="allowed values", subject="Status")
    onto.decide(store, "rule", rid, "accepted")
    result = guardrails.validate(store)
    assert result["validated"] >= 1
    n = store.conn.execute("SELECT COUNT(*) FROM conformance_result").fetchone()[0]
    assert n >= 1
    store.close()


def test_no_accepted_rules_is_an_honest_note(tmp_path):
    store = _store(tmp_path)
    result = guardrails.validate(store)
    assert result["validated"] == 0
    assert "no machine-expressible" in result["note"]
    store.close()


def test_cardinality_rule_compiles_min_and_max(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "Every employee reports to exactly one manager.",
                        kind="cardinality", subject="Employee")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    text = shapes.serialize(format="turtle")
    assert "minCount" in text and "maxCount" in text
    assert meta[0]["expressible"] is True
    store.close()


def test_temporal_rule_compiles_to_less_than(tmp_path):
    """SHACL core can compare two properties, so a two-field temporal rule is
    expressible; only one that names no comparable pair remains a gap."""
    store = _store(tmp_path)
    rid = onto.add_rule(
        store, "The end date must be later than the start date.",
        kind="temporal", subject="Contract")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    assert meta[0]["expressible"] is True
    assert list(shapes.subject_objects(SH.lessThan)), "use sh:lessThan"
    store.close()


def test_temporal_rule_without_a_pair_stays_a_gap(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "Dates must be sensible.", kind="temporal",
                        subject="Contract")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    assert meta[0]["expressible"] is False
    store.close()
