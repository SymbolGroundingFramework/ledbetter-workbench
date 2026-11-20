"""The model's output must reach the registry, or it is decoration."""
from __future__ import annotations

from ledbetter import ontology as onto
from ledbetter.llm_extract import build_prompt
from ledbetter.model import Candidate
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    store.conn.execute(
        """INSERT INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, system, department, status, context)
           VALUES ('s1','document','u','glossary.md','h',1,'t','','','parsed','')""")
    store.conn.commit()
    return store


def test_model_relations_are_promoted(tmp_path):
    store = _store(tmp_path)
    store.add_candidate(Candidate(kind="class", label="Shipment", anchor="Shipment",
                                  line=1, quoted="q", extractor="llm"), "s1")
    store.add_candidate(Candidate(kind="class", label="Depot", anchor="Depot",
                                  line=1, quoted="q", extractor="llm"), "s1")
    store.add_candidate(Candidate(kind="relation", label="Shipment --movesTo--> Depot",
                                  anchor="Shipment", line=1, quoted="q",
                                  extractor="llm"), "s1")
    store.add_candidate(Candidate(kind="relation", label="Shipment --isA--> Event",
                                  anchor="Shipment", line=1, quoted="q",
                                  extractor="llm"), "s1")
    onto.promote_concepts(store)
    onto.promote_predicates(store)
    predicates = {(p["subject"], p["label"], p["object"]) for p in onto.predicates(store)}
    assert ("Shipment", "movesTo", "Depot") in predicates
    assert ("Shipment", "isA", "Event") in predicates, "taxonomy must be promotable"
    sources = {p["source"] for p in onto.predicates(store)}
    assert "llm:prose" in sources
    store.close()


def test_model_kind_hint_is_recorded_as_such(tmp_path):
    store = _store(tmp_path)
    store.add_candidate(Candidate(kind="class", label="Shipment", anchor="Shipment",
                                  line=1, quoted="q", extractor="llm",
                                  kind_hint="event"), "s1")
    store.add_candidate(Candidate(kind="class", label="Depot", anchor="Depot",
                                  line=1, quoted="q", extractor="llm",
                                  kind_hint="entity"), "s1")
    onto.promote_concepts(store)
    rows = {r["label"]: (r["kind"], r["kind_basis"]) for r in store.conn.execute(
        "SELECT label, kind, kind_basis FROM concept")}
    assert rows["Shipment"] == ("event", "model")
    assert rows["Depot"] == ("entity", "model")
    store.close()


def test_extraction_prompt_asks_for_hierarchy_and_kind():
    prompt = build_prompt("doc.md", "document", "A depot is a kind of facility.")
    assert "taxonomy" in prompt
    assert "mereology" in prompt
    assert "kind" in prompt
