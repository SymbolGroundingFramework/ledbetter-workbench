"""Axioms are not rules: separate registry, separate export, separate review."""
from __future__ import annotations

import rdflib
from rdflib.namespace import OWL, RDF, RDFS

from ledbetter import axioms as ax, ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    return store


def _concept(store, label):
    cid = onto.add_concept(store, label, f"a {label.lower()}")
    onto.decide(store, "concept", cid, "accepted")
    return cid


def test_axiom_registry_and_review(tmp_path):
    store = _store(tmp_path)
    _concept(store, "Party"); _concept(store, "Customer")
    aid = ax.add_axiom(store, "subsumption", "Customer", "Party",
                       statement="Customer is a kind of Party", evidence="doc")
    assert ax.axioms(store)[0]["status"] == "proposed"
    ax.decide(store, aid, "accepted", actor="Dana")
    assert ax.axioms(store, "accepted")[0]["axiom_id"] == aid
    event = store.conn.execute(
        "SELECT actor FROM review_event WHERE subject_id=? ORDER BY rowid DESC",
        (aid,)).fetchone()
    assert event["actor"] == "Dana"
    store.close()


def test_only_accepted_axioms_are_exported(tmp_path):
    store = _store(tmp_path)
    _concept(store, "Party"); _concept(store, "Customer"); _concept(store, "Employee")
    accepted = ax.add_axiom(store, "subsumption", "Customer", "Party",
                            statement="Customer is a kind of Party")
    rejected = ax.add_axiom(store, "disjointness", "Customer", "Employee",
                            statement="No customer is an employee")
    ax.decide(store, accepted, "accepted")
    ax.decide(store, rejected, "rejected")
    run_export(store, tmp_path / "dist", formats=["owl"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "dist" / "ontology-candidate.ttl"), format="turtle")
    pairs = {(str(s).rsplit("#", 1)[-1], str(o).rsplit("#", 1)[-1])
             for s, o in graph.subject_objects(RDFS.subClassOf)}
    assert ("Customer", "Party") in pairs
    assert not any("Employee" in pair for pair in pairs
                   if pair[0] == "Customer" and pair[1] == "Employee")
    store.close()


def test_dangling_axioms_are_not_written(tmp_path):
    store = _store(tmp_path)
    _concept(store, "Customer")
    aid = ax.add_axiom(store, "subsumption", "Customer", "Imaginary",
                       statement="Customer is a kind of Imaginary")
    ax.decide(store, aid, "accepted")
    run_export(store, tmp_path / "dist", formats=["owl"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "dist" / "ontology-candidate.ttl"), format="turtle")
    classes = set(graph.subjects(RDF.type, OWL.Class))
    for _, parent in graph.subject_objects(RDFS.subClassOf):
        assert parent in classes or (parent, RDF.type, OWL.Restriction) in graph, \
            "an axiom must not point outside the module"
    store.close()


def test_rule_targets_separate_axioms_from_shapes():
    assert onto.rule_target("cardinality") == "axiom"
    assert onto.rule_target("exclusivity") == "axiom"
    assert onto.rule_target("allowed values") == "shape"
    assert onto.rule_target("temporal") == "shape"
    assert onto.rule_target("derivation") == "derivation"
    assert onto.rule_target("conditional") == "shape"
