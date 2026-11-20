"""OWL export: the axioms a reasoner actually uses."""
from __future__ import annotations

from datetime import datetime, timezone

import rdflib

from ledbetter import ontology as onto
from ledbetter.exporters import run_export
from ledbetter.store import Store


def _export(store: Store, tmp_path) -> rdflib.Graph:
    run_export(store, tmp_path / "out", formats=["owl"])
    text = (tmp_path / "out" / "ontology-candidate.ttl").read_text(encoding="utf-8")
    graph = rdflib.Graph()
    graph.parse(data=text, format="turtle")
    return graph


def _accepted_pair(store: Store, left: str, right: str) -> None:
    a = onto.add_concept(store, left, f"the {left.lower()}")
    b = onto.add_concept(store, right, f"the {right.lower()}")
    onto.decide(store, "concept", a, "accepted")
    onto.decide(store, "concept", b, "accepted")
    store.conn.execute(
        """INSERT INTO reconcile_proposal
           (proposal_id, term_a, term_b, relation, confidence, method, status,
            why, created_at)
           VALUES (?,?,?,'sameConcept',0.98,'lexical','accepted','test',?)""",
        (f"p-{left}-{right}", left, right,
         datetime.now(timezone.utc).isoformat(timespec="seconds")))
    store.conn.commit()


def test_governed_concepts_export_with_definitions(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Ingredient", "a stocked item")
    onto.decide(store, "concept", cid, "accepted")
    graph = _export(store, tmp_path)
    owl = rdflib.OWL
    classes = list(graph.subjects(rdflib.RDF.type, owl.Class))
    assert classes, "the governed concept must be an owl:Class"
    assert any("stocked item" in str(o)
               for o in graph.objects(None, rdflib.RDFS.comment))
    store.close()


def test_accepted_equivalence_becomes_equivalent_class(tmp_path):
    store = Store(tmp_path / "studio.db")
    _accepted_pair(store, "Ingredient", "Part")
    graph = _export(store, tmp_path)
    assert list(graph.subject_objects(rdflib.OWL.equivalentClass)), \
        "an accepted same-concept decision must be owl:equivalentClass"
    store.close()


def test_single_valued_rule_becomes_functional_property(tmp_path):
    store = Store(tmp_path / "studio.db")
    onto.add_predicate(store, "hasPrimaryWarehouse", "Ingredient", "Warehouse")
    rule = onto.add_rule(
        store, "An ingredient has exactly one hasPrimaryWarehouse.",
        kind="cardinality")
    onto.decide(store, "rule", rule, "accepted")
    graph = _export(store, tmp_path)
    functional = list(graph.subjects(rdflib.RDF.type, rdflib.OWL.FunctionalProperty))
    assert functional, "a single-valued rule must make the predicate functional"
    store.close()


def test_deprecated_concept_is_exported_and_marked(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "OldThing", "gone")
    onto.decide(store, "concept", cid, "accepted")
    onto.revise_concept(store, cid, "NewThing", "replacement")
    graph = _export(store, tmp_path)
    deprecated = list(graph.subjects(rdflib.RDF.type, rdflib.OWL.DeprecatedClass))
    assert deprecated, "a superseded concept must be marked owl:DeprecatedClass"
    assert any(str(o) in ("True", "true")
               for o in graph.objects(None, rdflib.OWL.deprecated))
    store.close()


def test_foreign_key_nullability_becomes_cardinality(tmp_path):
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n"
        "CREATE TABLE sales_order (\n"
        "  order_id INTEGER PRIMARY KEY,\n"
        "  customer_id INTEGER NOT NULL REFERENCES customer(customer_id),\n"
        "  referrer_id INTEGER REFERENCES customer(customer_id)\n"
        ");\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    onto.promote_concepts(store)
    onto.promote_predicates(store)
    graph = _export(store, tmp_path)

    restrictions = list(graph.subjects(rdflib.RDF.type, rdflib.OWL.Restriction))
    assert len(restrictions) >= 2, "each foreign key should produce a restriction"
    maxima = [str(o) for r in restrictions
              for o in graph.objects(r, rdflib.OWL.maxCardinality)]
    assert maxima and all(m == "1" for m in maxima)
    minima = [str(o) for r in restrictions
              for o in graph.objects(r, rdflib.OWL.minCardinality)]
    assert minima, "a NOT NULL foreign key must require one value"
    store.close()


def test_keys_and_unique_columns_are_inverse_functional(tmp_path):
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(
        "CREATE TABLE customer (\n"
        "  customer_id INTEGER PRIMARY KEY,\n"
        "  email TEXT UNIQUE\n"
        ");\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    graph = _export(store, tmp_path)
    identity = list(graph.subjects(rdflib.RDF.type,
                                  rdflib.OWL.InverseFunctionalProperty))
    assert len(identity) >= 2, "primary key and unique column both identify a row"
    store.close()


def test_every_column_is_functional(tmp_path):
    corpus = tmp_path / "schema"
    corpus.mkdir()
    (corpus / "schema.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    from ledbetter.pipeline import run_discover, run_ingest
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    graph = _export(store, tmp_path)
    assert list(graph.subjects(rdflib.RDF.type, rdflib.OWL.FunctionalProperty))
    store.close()
