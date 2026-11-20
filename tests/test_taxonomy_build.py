"""Taxonomy is asserted only between known kinds, and code inheritance is real."""
from __future__ import annotations

from ledbetter import ontology as onto, taxonomy
from ledbetter.store import Store


def test_code_inheritance_forms():
    assert [("C", "B")] == [(l["child"], l["parent"])
                            for l in taxonomy.from_code("class C(B): pass")]
    assert [] == taxonomy.from_code("class C:\n    field: int")
    assert [("D", "B")] == [(l["child"], l["parent"])
                            for l in taxonomy.from_code("class D extends B {}")]


def test_copular_and_identifier_parents_are_rejected():
    links, _ = taxonomy.from_prose(
        "Customer is a cust_id. Northwind is a fictional company.")
    assert links == []


def test_build_asserts_only_known_kinds(tmp_path):
    store = Store(tmp_path / "studio.db")
    employee = onto.add_concept(store, "Employee", "a person employed")
    manager = onto.add_concept(store, "Manager", "an employee who manages")
    onto.decide(store, "concept", employee, "accepted")
    onto.decide(store, "concept", manager, "accepted")

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "glossary.md").write_text(
        "A manager is a kind of employee. A Ghost is a kind of Phantom.",
        encoding="utf-8")
    store.conn.execute(
        """INSERT INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, system, department, status, context)
           VALUES ('s1','document',?, 'glossary.md','hash',100,
                   '2026-11-19T00:00:00Z','','','parsed','')""",
        (str(corpus / "glossary.md"),))
    store.conn.commit()

    data = taxonomy.build(store)
    asserted = [(l["child"].lower(), l["parent"].lower()) for l in data["links"]]
    assert ("manager", "employee") in asserted
    unresolved = [(u["child"], u["parent"]) for u in data["unresolved"]]
    assert any(c == "Ghost" for c, _ in unresolved)
    store.close()
