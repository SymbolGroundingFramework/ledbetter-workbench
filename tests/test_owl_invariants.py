"""OWL invariants: every IRI used must be a term the module declares.

Three separate rounds of OWL bugs were all the same defect: an axiom pointing at
something that was not there (a lowercase subclass parent, a hasKey on a table
that never became a class, domain/range from prose names, individuals typed with
undeclared classes). This test states the invariant once, over a corpus that has
all the name-shape mismatches that produced them.
"""
from __future__ import annotations

import csv
from pathlib import Path

import rdflib
from rdflib.namespace import OWL, RDF, RDFS

from ledbetter import instances as inst
from ledbetter import logic, ontology as onto
from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

XSD = "http://www.w3.org/2001/XMLSchema#"
MODULES = ("ontology-candidate.ttl", "ontology-accepted.ttl")


def _corpus(tmp_path: Path) -> Path:
    corpus = tmp_path / "corpus"
    (corpus / "schema").mkdir(parents=True)
    # snake_case tables: their candidate labels become PascalCase
    (corpus / "schema" / "s.sql").write_text(
        "CREATE TABLE estimate_lines (\n"
        "  estimate_line_id INTEGER PRIMARY KEY,\n"
        "  estimate_id INTEGER NOT NULL REFERENCES estimates(estimate_id),\n"
        "  quantity NUMERIC CHECK (quantity > 0)\n"
        ");\n"
        "CREATE TABLE estimates (\n"
        "  estimate_id INTEGER PRIMARY KEY,\n"
        "  status_cd TEXT CHECK (status_cd IN ('open','closed'))\n"
        ");\n", encoding="utf-8")
    (corpus / "documents").mkdir()
    # prose names differ in case from the classes
    (corpus / "documents" / "glossary.md").write_text(
        "An estimate is a quotation for work.\n"
        "An estimate line is a kind of estimate.\n"
        "A contractor is not an employee.\n", encoding="utf-8")
    samples = corpus / "samples"
    samples.mkdir()
    with (samples / "estimates_sample.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["estimate_id", "status_cd"])
        writer.writerow(["1", "open"])
        writer.writerow(["2", "closed"])
    with (samples / "estimate_lines_sample.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["estimate_line_id", "estimate_id", "quantity"])
        writer.writerow(["10", "1", "3"])
        writer.writerow(["11", "2", "5"])
    return corpus


def _exported(tmp_path: Path) -> dict[str, rdflib.Graph]:
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    onto.promote_concepts(store)
    onto.promote_predicates(store)
    inst.populate(store, max_sources=8)
    inst.link_instances(store)
    run_export(store, tmp_path / "dist", formats=["owl"])
    graphs = {}
    for name in MODULES:
        graph = rdflib.Graph()
        graph.parse(str(tmp_path / "dist" / name), format="turtle")
        graphs[name] = graph
    assert not logic.inconsistencies(store), "the exported axioms must be consistent"
    store.close()
    return graphs


def _terms(graph: rdflib.Graph):
    return {
        "classes": set(graph.subjects(RDF.type, OWL.Class)),
        "objects": set(graph.subjects(RDF.type, OWL.ObjectProperty)),
        "data": set(graph.subjects(RDF.type, OWL.DatatypeProperty)),
        "individuals": set(graph.subjects(RDF.type, OWL.NamedIndividual)),
    }


def test_every_reference_resolves_in_both_modules(tmp_path):
    for name, graph in _exported(tmp_path).items():
        terms = _terms(graph)
        props = terms["objects"] | terms["data"]
        classes = terms["classes"]

        for child, parent in graph.subject_objects(RDFS.subClassOf):
            assert parent in classes or (parent, RDF.type, OWL.Restriction) in graph, \
                f"{name}: subClassOf target not declared: {parent}"

        for _, domain in graph.subject_objects(RDFS.domain):
            assert domain in classes, f"{name}: domain not a declared class: {domain}"

        for _, rng in graph.subject_objects(RDFS.range):
            assert rng in classes or str(rng).startswith(XSD), \
                f"{name}: range is neither a class nor a datatype: {rng}"

        for cls, head in graph.subject_objects(OWL.hasKey):
            assert cls in classes, f"{name}: hasKey on an undeclared class: {cls}"
            node, seen = head, 0
            while node != RDF.nil:
                item = graph.value(node, RDF.first)
                assert item in props, f"{name}: hasKey item not a property: {item}"
                node = graph.value(node, RDF.rest)
                seen += 1
                assert seen < 20, f"{name}: hasKey list does not terminate"

        for left, right in graph.subject_objects(OWL.disjointWith):
            assert left in classes and right in classes and left != right, \
                f"{name}: disjointWith must join two distinct declared classes"

        for node in graph.subjects(RDF.type, OWL.Restriction):
            assert graph.value(node, OWL.onProperty) in terms["objects"], \
                f"{name}: restriction on a non-object property"
            on_class = graph.value(node, OWL.onClass)
            if on_class is not None:
                assert on_class in classes, f"{name}: restriction on an undeclared class"

        for individual in terms["individuals"]:
            for kind in graph.objects(individual, RDF.type):
                if kind == OWL.NamedIndividual:
                    continue
                assert kind in classes, \
                    f"{name}: individual typed with an undeclared class: {kind}"

        for subject, predicate, obj in graph:
            if predicate in terms["objects"] and isinstance(subject, rdflib.URIRef) \
                    and isinstance(obj, rdflib.URIRef):
                assert not (subject in classes or obj in classes), \
                    f"{name}: a class is used as an individual in an assertion"


def test_identity_survives_in_the_accepted_module(tmp_path):
    graphs = _exported(tmp_path)
    for name, graph in graphs.items():
        assert list(graph.subject_objects(OWL.hasKey)), \
            f"{name}: primary-key identity should be exported when its class is"


def test_profile_is_claimed_only_with_permitted_constructs(tmp_path):
    graphs = _exported(tmp_path)
    for name, graph in graphs.items():
        claims = {str(o) for o in graph.objects(
            None, rdflib.URIRef("http://purl.org/dc/terms/conformsTo"))}
        assert any(claim.endswith("#OWL_2_RL") for claim in claims), \
            f"{name}: constructs should fit OWL 2 RL and the module should say so"
        # qualified cardinality is not in RL, and must not appear if we claim it
        assert not list(graph.subject_objects(rdflib.OWL.maxQualifiedCardinality))


def test_parthood_is_transitive_and_inverses_need_evidence(tmp_path):
    graphs = _exported(tmp_path)
    candidate = graphs["ontology-candidate.ttl"]
    transitive = list(candidate.subjects(
        rdflib.RDF.type, rdflib.OWL.TransitiveProperty))
    assert transitive, "a predicate labelled partOf should be declared transitive"
    # inverseOf is only asserted where both directions exist; never fabricated
    for left, right in candidate.subject_objects(rdflib.OWL.inverseOf):
        assert (right, rdflib.OWL.inverseOf, left) in candidate, \
            "inverseOf must be stated in both directions when one is"
