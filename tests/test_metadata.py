"""Metadata vocabularies: Dublin Core on every model, plus DCAT/VoID for the bundle."""
from __future__ import annotations

import rdflib

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store

DCTERMS = rdflib.Namespace("http://purl.org/dc/terms/")
VOID = rdflib.Namespace("http://rdfs.org/ns/void#")
DCAT = rdflib.Namespace("http://www.w3.org/ns/dcat#")


def _export(store: Store, tmp_path):
    run_export(store, tmp_path / "out")
    return tmp_path / "out"


def test_every_model_states_its_metadata(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "a party that buys")
    onto.decide(store, "concept", cid, "accepted")
    out = _export(store, tmp_path)
    for name in ("skos.ttl", "ontology-candidate.ttl", "rdfs.ttl",
                 "shapes.ttl"):
        graph = rdflib.Graph()
        graph.parse(str(out / name), format="turtle")
        titles = list(graph.objects(None, DCTERMS["title"]))
        assert titles, f"{name} must state dcterms:title"
        assert list(graph.objects(None, DCTERMS["license"])), \
            f"{name} must state a license"
        assert list(graph.objects(None, DCTERMS["conformsTo"])), \
            f"{name} must state what it conforms to"
    store.close()


def test_bundle_is_described_as_a_dataset(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "a party that buys")
    onto.decide(store, "concept", cid, "accepted")
    onto.add_predicate(store, "places", "Customer", "Order")
    out = _export(store, tmp_path)
    assert (out / "dataset.ttl").exists()

    graph = rdflib.Graph()
    graph.parse(str(out / "dataset.ttl"), format="turtle")
    datasets = list(graph.subjects(rdflib.RDF.type, DCAT.Dataset))
    assert datasets, "the bundle must be a dcat:Dataset"
    assert list(graph.subjects(rdflib.RDF.type, VOID.Dataset))
    assert list(graph.objects(None, VOID["classes"]))
    assert list(graph.objects(None, VOID["triples"]))
    distributions = list(graph.subject_objects(DCAT.distribution))
    assert distributions, "each artifact must be a dcat:Distribution"
    store.close()
