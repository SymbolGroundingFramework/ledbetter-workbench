"""RDFS export: hierarchy, typed properties, and an ontology link."""
from __future__ import annotations

import rdflib

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store


def _graph(store: Store, tmp_path) -> rdflib.Graph:
    run_export(store, tmp_path / "out", formats=["rdfs"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "out" / "rdfs.ttl"), format="turtle")
    return graph


def test_governed_concepts_and_hierarchy_export(tmp_path):
    store = Store(tmp_path / "studio.db")
    parent = onto.add_concept(store, "Employee", "a person employed")
    child = onto.add_concept(store, "Manager", "an employee who manages")
    onto.decide(store, "concept", parent, "accepted")
    onto.decide(store, "concept", child, "accepted")
    onto.add_predicate(store, "worksFor", "Employee", "Organization")
    onto.add_concept(store, "Organization", "a body of people")

    graph = _graph(store, tmp_path)
    classes = set(graph.subjects(rdflib.RDF.type, rdflib.RDFS.Class))
    assert classes, "governed concepts must export as rdfs:Class"
    labelled = {str(o) for o in graph.objects(None, rdflib.RDFS.label)}
    assert "Manager" in labelled

    domain_range = list(graph.subject_objects(rdflib.RDFS.domain))
    assert domain_range, "a governed predicate must carry rdfs:domain"
    defined_by = list(graph.subject_objects(rdflib.RDFS.isDefinedBy))
    assert defined_by, "terms must state the model that defines them"
    store.close()


def test_prose_hierarchy_reaches_rdfs_subclass(tmp_path):
    """The full chain: a sentence, the taxonomy layer, and rdfs:subClassOf."""
    store = Store(tmp_path / "studio.db")
    parent = onto.add_concept(store, "Employee", "a person employed")
    child = onto.add_concept(store, "Manager", "an employee who manages")
    onto.decide(store, "concept", parent, "accepted")
    onto.decide(store, "concept", child, "accepted")

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "glossary.md").write_text(
        "A manager is a kind of employee.", encoding="utf-8")
    store.conn.execute(
        """INSERT INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, system, department, status, context)
           VALUES ('s1','document',?, 'glossary.md','hash',40,
                   '2026-11-19T00:00:00Z','','','parsed','')""",
        (str(corpus / "glossary.md"),))
    store.conn.commit()

    graph = _graph(store, tmp_path)
    pairs = {(str(s).rsplit("#", 1)[-1], str(o).rsplit("#", 1)[-1])
             for s, o in graph.subject_objects(rdflib.RDFS.subClassOf)}
    assert ("Manager", "Employee") in pairs or ("manager", "employee") in pairs
    store.close()
