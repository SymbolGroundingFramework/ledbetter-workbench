"""The four kinds are ontology: declared classes, disjoint, subsuming concepts."""
from __future__ import annotations

import itertools

import rdflib
from rdflib.namespace import OWL, RDF, RDFS

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store

BASE = "https://ledbetter.local/ontology#"


def _export(tmp_path):
    store = Store(tmp_path / "studio.db")
    factory = onto.add_concept(store, "Factory", "a place where goods are made")
    onto.set_concept_kind(store, factory, "entity")
    shipment = onto.add_concept(store, "Shipment", "goods moved between places")
    onto.set_concept_kind(store, shipment, "event")
    for cid in (factory, shipment):
        onto.decide(store, "concept", cid, "accepted")
    run_export(store, tmp_path / "dist", formats=["owl"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "dist" / "ontology-candidate.ttl"), format="turtle")
    store.close()
    return graph


def test_kinds_are_declared_classes(tmp_path):
    graph = _export(tmp_path)
    names = {str(o).rsplit("#", 1)[-1] for o in graph.subjects(RDF.type, OWL.Class)}
    assert {"Entity", "Event", "Role", "Value"} <= names


def test_kinds_are_pairwise_disjoint(tmp_path):
    graph = _export(tmp_path)
    kinds = [rdflib.URIRef(BASE + name) for name in ("Entity", "Event", "Role", "Value")]
    for left, right in itertools.combinations(kinds, 2):
        assert (left, OWL.disjointWith, right) in graph
        assert (right, OWL.disjointWith, left) in graph


def test_concepts_are_subclasses_of_their_kind(tmp_path):
    graph = _export(tmp_path)
    pairs = {(str(s).rsplit("#", 1)[-1], str(o).rsplit("#", 1)[-1])
             for s, o in graph.subject_objects(RDFS.subClassOf)}
    assert ("Factory", "Entity") in pairs
    assert ("Shipment", "Event") in pairs
