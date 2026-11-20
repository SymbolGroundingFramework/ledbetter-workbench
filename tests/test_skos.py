"""SKOS: correct scheme semantics, mapping properties, and collections."""
from __future__ import annotations

from datetime import datetime, timezone

import rdflib

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store


def _graph(store: Store, tmp_path) -> rdflib.Graph:
    run_export(store, tmp_path / "out", formats=["skos"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "out" / "skos.ttl"), format="turtle")
    return graph


def _concept(store: Store, label: str, definition: str = "",
             domain: str = "") -> str:
    cid = onto.add_concept(store, label, definition, domain=domain)
    onto.decide(store, "concept", cid, "accepted")
    return cid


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


def test_only_roots_are_top_concepts(tmp_path):
    store = Store(tmp_path / "studio.db")
    _concept(store, "Employee", "a person employed")
    _concept(store, "Manager", "an employee who manages")
    _document(store, tmp_path, "A manager is a kind of employee.")
    graph = _graph(store, tmp_path)

    tops = {str(s).rsplit("#", 1)[-1]
            for s in graph.subjects(rdflib.SKOS.topConceptOf, None)}
    assert "Employee" in tops
    assert "Manager" not in tops, "a concept with a parent is not a top concept"
    assert list(graph.subject_objects(rdflib.SKOS.broader))
    assert list(graph.subject_objects(rdflib.SKOS.narrower))
    store.close()


def test_accepted_equivalence_is_exact_match(tmp_path):
    store = Store(tmp_path / "studio.db")
    _concept(store, "Ingredient", "a stocked item")
    _concept(store, "Part", "a stocked item, other name")
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, relation, confidence, method, status,
            why, created_at)
           VALUES ('p1','Ingredient','Part','sameConcept',0.99,'lexical',
                   'accepted','email',?)""",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"),))
    store.conn.commit()
    graph = _graph(store, tmp_path)
    matches = {(str(l).rsplit("#", 1)[-1], str(r).rsplit("#", 1)[-1])
               for l, r in graph.subject_objects(rdflib.SKOS.exactMatch)}
    assert ("Ingredient", "Part") in matches
    store.close()


def test_domains_become_collections(tmp_path):
    store = Store(tmp_path / "studio.db")
    _concept(store, "Invoice", "a request for payment", domain="finance")
    _concept(store, "Payment", "a settlement", domain="finance")
    graph = _graph(store, tmp_path)
    collections = list(graph.subjects(rdflib.RDF.type, rdflib.SKOS.Collection))
    assert collections, "each domain must become a collection"
    members = {str(m).rsplit("#", 1)[-1]
               for c in collections for m in graph.objects(c, rdflib.SKOS.member)}
    assert {"Invoice", "Payment"} <= members
    store.close()


def test_superseded_concept_is_not_top_and_has_a_history_note(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = _concept(store, "OldThing", "gone")
    onto.revise_concept(store, cid, "NewThing", "replacement")
    graph = _graph(store, tmp_path)
    tops = {str(s).rsplit("#", 1)[-1]
            for s in graph.subjects(rdflib.SKOS.topConceptOf, None)}
    assert "OldThing" not in tops
    notes = [str(o) for o in graph.objects(None, rdflib.SKOS.historyNote)]
    assert notes, "a superseded concept must carry a history note"
    store.close()
