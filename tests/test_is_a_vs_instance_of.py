"""is-a is class⊑class; instance-of is individual rdf:type. They are not the same."""
from __future__ import annotations

import rdflib
from rdflib.namespace import OWL, RDF, RDFS, SKOS

from ledbetter import doctor, ontology as onto, taxonomy
from ledbetter.exporters import run_export
from ledbetter.store import Store


def test_prose_classifies_subsumption_and_instantiation():
    links, _ = taxonomy.from_prose(
        "A feline is a mammal. Mount Everest is a mountain. "
        "A subsidiary is a kind of business unit.")
    kinds = {(l["child"], l["kind"]) for l in links}
    assert ("feline", "is_a") in kinds
    assert ("subsidiary", "is_a") in kinds
    assert ("Mount Everest", "instance_of") in kinds, kinds


def _store_with_prose(tmp_path):
    corpus = tmp_path / "corpus"
    (corpus / "docs").mkdir(parents=True)
    doc = corpus / "docs" / "geo.md"
    doc.write_text("Mount Everest is a mountain. A feline is a mammal.",
                   encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    store.conn.execute(
        """INSERT INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, system, department, status, context)
           VALUES ('s1','document',?,'geo.md','h',1,'2026-01-01','','','parsed','')""",
        (str(doc),))
    store.conn.commit()
    for label in ("Mammal", "Feline", "Mountain"):
        onto.decide(store, "concept", onto.add_concept(store, label, f"a {label.lower()}"),
                    "accepted")
    return store


def test_build_creates_an_individual_not_a_subclass(tmp_path):
    store = _store_with_prose(tmp_path)
    built = taxonomy.build(store)
    assert ("Mount Everest" not in {l["child"] for l in built["links"]})
    assert built["instance_of"] == [{"name": "Mount Everest", "type": "Mountain"}]
    row = store.conn.execute(
        "SELECT concept, label FROM instance WHERE label='Mount Everest'").fetchone()
    assert row["concept"] == "Mountain"
    store.close()


def test_owl_has_a_typed_individual_and_no_subclass_of_it(tmp_path):
    store = _store_with_prose(tmp_path)
    taxonomy.build(store)
    run_export(store, tmp_path / "dist", formats=["owl", "skos"])
    graph = rdflib.Graph()
    graph.parse(str(tmp_path / "dist" / "ontology-candidate.ttl"), format="turtle")
    individuals = list(graph.subjects(RDF.type, OWL.NamedIndividual))
    everest = [i for i in individuals if "Everest" in str(i)]
    assert everest, "the individual must appear in the ABox"
    assert (everest[0], RDF.type, rdflib.URIRef(
        "https://ledbetter.local/ontology#Mountain")) in graph
    subclasses = {(str(a), str(b)) for a, b in graph.subject_objects(RDFS.subClassOf)}
    assert not any("Everest" in a for a, _ in subclasses), "never subClassOf"
    skos = rdflib.Graph()
    skos.parse(str(tmp_path / "dist" / "skos.ttl"), format="turtle")
    assert not any("Everest" in str(a) for a, _ in skos.subject_objects(SKOS.broader))
    store.close()


def test_doctor_flags_an_individual_with_an_unknown_type(tmp_path):
    store = Store(tmp_path / "studio.db")
    store.conn.execute(
        """INSERT INTO instance (instance_id, concept, label, source, row_ref, created_at)
           VALUES ('i1','Nowhere','Thing','test','0','2026-01-01')""")
    store.conn.commit()
    codes = {f["code"] for f in doctor.run(store)}
    assert "individuals_untyped" in codes
    store.close()
