"""Offline semantic checks: no Stardog, GraphDB, Neo4j or Protégé required."""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Literal, Namespace, OWL, RDF, RDFS, SKOS
from rdflib.namespace import XSD

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store
from ledbetter.validate import run_validate

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"
EX = Namespace("https://ledbetter.local/ontology#")
LBV = Namespace("https://ledbetter.local/vocab#")


def _dist(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, str(tmp_path / "dist"))
    store.close()
    return tmp_path / "dist"


def _graph(path):
    g = Graph()
    g.parse(path, format="turtle")
    return g


def test_skos_scheme_integrity_and_unique_labels(tmp_path):
    dist = _dist(tmp_path)
    g = _graph(dist / "skos.ttl")
    concepts = set(g.subjects(RDF.type, SKOS.Concept))
    scheme = g.value(predicate=RDF.type, object=SKOS.ConceptScheme)
    assert scheme is not None
    assert len(concepts) == 6
    for concept in concepts:
        assert (concept, SKOS.inScheme, scheme) in g
        labels = list(g.objects(concept, SKOS.prefLabel))
        assert len(labels) == 1 and str(labels[0]).strip()
    assert len({str(g.value(c, SKOS.prefLabel)) for c in concepts}) == len(concepts)


def test_owl_object_properties_have_declared_domain_and_range(tmp_path):
    dist = _dist(tmp_path)
    g = _graph(dist / "ontology-candidate.ttl")
    classes = set(g.subjects(RDF.type, OWL.Class))
    properties = list(g.subjects(RDF.type, OWL.ObjectProperty))
    assert classes and properties
    for prop in properties:
        domain = g.value(prop, RDFS.domain)
        range_ = g.value(prop, RDFS.range)
        if domain is None and range_ is None:
            continue                      # endpoint unresolved by design
        assert domain in classes, f"{prop} domain not a declared class"
        assert range_ in classes, f"{prop} range not a declared class"
    assert any(g.value(p, RDFS.domain) for p in properties)
    for cls in classes:
        assert isinstance(g.value(cls, RDFS.label), Literal)


def test_sparql_answers_basic_competency_questions(tmp_path):
    dist = _dist(tmp_path)
    g = _graph(dist / "ontology-candidate.ttl")
    rows = list(g.query("""SELECT ?c WHERE { ?c a owl:Class ; rdfs:label ?l }"""))
    labels = {str(row[0]).rsplit("#", 1)[-1] for row in rows}
    # six domain classes plus the four foundational kind classes
    assert {"Entity", "Event", "Role", "Value"} <= labels
    assert len(rows) == 10, sorted(labels)
    named = {str(row[0]).split("#")[-1] for row in rows}
    assert {"Customer", "Orders", "Product"} <= named

    # A relationship question, executed by RDFLib's SPARQL engine.
    related = list(g.query("""
        SELECT ?domain ?range WHERE {
          ?p a owl:ObjectProperty ; rdfs:domain ?domain ; rdfs:range ?range .
        }"""))
    assert any(str(d).endswith("Orders") and str(r).endswith("Customer")
               for d, r in related)


def test_shacl_conforms_against_exported_graph(tmp_path):
    dist = _dist(tmp_path)
    result = run_validate(dist / "shapes.ttl", dist / "ontology-candidate.ttl", dist)
    assert result["conforms"] is True


def test_jsonld_is_parseable(tmp_path):
    dist = _dist(tmp_path)
    g = Graph()
    g.parse(dist / "jsonld.json", format="json-ld")
    assert len(g) > 0


def test_datatype_properties_have_xsd_ranges(tmp_path):
    dist = _dist(tmp_path)
    g = _graph(dist / "ontology-candidate.ttl")
    prop = next(g.subjects(RDFS.label, Literal("Customer.customer_id")), None)
    assert prop is not None
    assert (prop, RDFS.range, XSD.integer) in g
    ranges = set(g.objects(None, RDFS.range))
    assert XSD.integer in ranges and XSD.string in ranges


def test_annotation_vocabulary_is_declared(tmp_path):
    dist = _dist(tmp_path)
    g = _graph(dist / "ontology-candidate.ttl")
    for term in (LBV.standing, LBV.extractor, LBV.evidenceQuote,
                 LBV.evidenceSelector, LBV.predicate, LBV.endpointUnresolved):
        assert (term, RDF.type, OWL.AnnotationProperty) in g


def test_skos_declares_top_concepts(tmp_path):
    dist = _dist(tmp_path)
    g = _graph(dist / "skos.ttl")
    scheme = g.value(predicate=RDF.type, object=SKOS.ConceptScheme)
    tops = set(g.objects(scheme, SKOS.hasTopConcept))
    assert len(tops) == 6
    for concept in tops:
        assert (concept, SKOS.topConceptOf, scheme) in g
