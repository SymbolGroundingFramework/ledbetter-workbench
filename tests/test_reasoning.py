"""Query and reasoning over the ontology graph."""
from __future__ import annotations

from ledbetter import instances as inst, ontology as onto, reasoning
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    onto.add_concept(store, "Customer", "a buyer", domain="crm")
    onto.add_concept(store, "Order", "a purchase", domain="crm")
    onto.add_predicate(store, "places", "Customer", "Order")
    csv = tmp_path / "customer_sample.csv"
    csv.write_text("cust_id,cust_nm\n1,Acme Corp\n", encoding="utf-8")
    store.conn.execute(
        """INSERT INTO source (source_id,kind,uri,display_name,sha256,byte_size,
                              captured_at,status)
           VALUES ('s1','other',?,'samples/customer_sample.csv','x',10,'t','parsed')""",
        (str(csv),))
    store.conn.commit()
    inst.populate(store)
    return store


def test_query_finds_concepts(tmp_path):
    store = _store(tmp_path)
    result = reasoning.run_query(
        store, "SELECT ?label WHERE { ?c a skos:Concept ; rdfs:label ?label . }")
    labels = [row[0] for row in result["rows"]]
    assert "Customer" in labels and "Order" in labels
    store.close()


def test_query_finds_predicates_and_instances(tmp_path):
    store = _store(tmp_path)
    result = reasoning.run_query(
        store, "SELECT ?s ?o WHERE { ?s ?p ?o . "
               "FILTER(STRSTARTS(STR(?p), 'https://ledbetter.local/ontology#rel_')) }")
    assert result["rows"]
    insts = reasoning.run_query(
        store, "SELECT ?label WHERE { ?i a <https://ledbetter.local/ontology#Customer> ; rdfs:label ?label . }")
    assert any("Acme" in row[0] for row in insts["rows"])
    store.close()


def test_update_query_is_rejected(tmp_path):
    store = _store(tmp_path)
    result = reasoning.run_query(store, "DELETE WHERE { ?s ?p ?o }")
    assert result["error"]
    store.close()


def test_competency_questions_answer(tmp_path):
    store = _store(tmp_path)
    answers = reasoning.answer_competency(store)
    assert all(a["answered"] for a in answers)
    store.close()


def test_derived_facts_are_labeled(tmp_path):
    store = _store(tmp_path)
    facts = reasoning.derived_facts(store)
    assert any(f["derived"] for f in facts)
    assert any(f["kind"] == "RDFS domain inference" for f in facts)
    store.close()
