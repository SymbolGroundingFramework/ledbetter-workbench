"""Formal checks: identity criteria, and contradictions found by closure."""
from __future__ import annotations

import rdflib

from ledbetter import logic, ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store


def _document(store: Store, tmp_path, text: str) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir(exist_ok=True)
    path = corpus / "glossary.md"
    path.write_text(text, encoding="utf-8")
    store.conn.execute(
        """INSERT INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, system, department, status, context)
           VALUES ('s1','document',?, 'glossary.md','hash',40,
                   '2026-11-19T00:00:00Z','','','parsed','')""",
        (str(path),))
    store.conn.commit()


def test_identity_criteria_export_as_owl_haskey(tmp_path):
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(
        "CREATE TABLE customer (\n"
        "  customer_id INTEGER PRIMARY KEY,\n"
        "  customer_name TEXT\n"
        ");\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, tmp_path / "export", formats=["owl"])

    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "export" / "ontology-candidate.ttl"), format="turtle")
    keys = list(graph.subject_objects(rdflib.OWL.hasKey))
    assert keys, "a declared primary key must become owl:hasKey"
    head = keys[0][1]
    properties = [str(p).rsplit("#", 1)[-1] for p in graph.items(head)]
    assert any("customer_id" in p for p in properties)
    store.close()


def test_contradiction_between_subclass_and_disjointness_is_found(tmp_path):
    store = Store(tmp_path / "studio.db")
    parent = onto.add_concept(store, "Employee", "a person employed")
    child = onto.add_concept(store, "Manager", "an employee who manages")
    onto.decide(store, "concept", parent, "accepted")
    onto.decide(store, "concept", child, "accepted")
    # a sentence that makes Manager a kind of Employee
    _document(store, tmp_path, "A manager is a kind of employee.")
    # and a rule that says the two are mutually exclusive: a contradiction
    rule = onto.add_rule(store, "Manager and Employee are mutually exclusive.",
                         kind="exclusivity")
    onto.decide(store, "rule", rule, "accepted")

    findings = logic.inconsistencies(store)
    assert findings, "subclass plus disjointness must make a class unsatisfiable"
    assert any(f["kind"] == "unsatisfiable" for f in findings)
    store.close()


def test_consistent_ontology_has_no_logical_findings(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "a party that buys")
    onto.decide(store, "concept", cid, "accepted")
    assert [f for f in logic.inconsistencies(store) if f["kind"] == "unsatisfiable"] == []
    store.close()
