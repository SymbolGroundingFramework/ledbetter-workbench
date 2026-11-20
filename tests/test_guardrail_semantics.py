"""Guardrail semantics: real paths, correct comparison direction, actual failures.

The earlier test only asserted that `sh:lessThan` appeared somewhere. That passes
even when the comparison is inverted, which it was: the path was the later field
and the comparison the earlier one, so every valid row failed and every invalid
row passed.
"""
from __future__ import annotations

import rdflib
from rdflib.namespace import SH

from ledbetter import guardrails, ontology as onto
from ledbetter.iris import prop_iri
from ledbetter.model import Candidate
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    store = Store(tmp_path / "studio.db")
    contract = onto.add_concept(store, "Contract", "an agreement")
    onto.decide(store, "concept", contract, "accepted")
    store.conn.execute(
        """INSERT OR IGNORE INTO source (source_id, kind, uri, display_name, sha256,
           byte_size, captured_at, status) VALUES ('s','other','u','x','h',1,'t','parsed')""")
    store.conn.commit()
    for label in ("Contract.start_dt", "Contract.end_dt"):
        store.add_candidate(Candidate(kind="property", label=label, anchor=label,
                                      line=1, extractor="ddl"), "s")
    return store


def _rule(store, statement: str) -> str:
    rid = onto.add_rule(store, statement, kind="temporal", subject="Contract")
    onto.decide(store, "rule", rid, "accepted")
    return rid


def _values(store, start: str, end: str) -> None:
    store.conn.execute("DELETE FROM column_purpose")
    for column, value in (("start_dt", start), ("end_dt", end)):
        store.conn.execute(
            """INSERT INTO column_purpose (table_name, column_name, purpose,
               model, prompt_version, created_at)
               VALUES ('Contract', ?, ?, '', '', '2026-01-01')""", (column, value))
    store.conn.commit()


def test_temporal_shape_compares_earlier_to_later(tmp_path):
    store = _store(tmp_path)
    _rule(store, "The end date must be later than the start date.")
    shapes, _ = guardrails.compile_all(store)
    prop = next(shapes.objects(None, SH.property))
    assert shapes.value(prop, SH.path) == prop_iri("Contract.start_dt")
    assert shapes.value(prop, SH.lessThan) == prop_iri("Contract.end_dt")
    store.close()


def test_temporal_validation_catches_an_inverted_pair(tmp_path):
    store = _store(tmp_path)
    _rule(store, "The end date must be later than the start date.")
    _values(store, start="2026-05-01", end="2026-04-01")   # end before start
    bad = guardrails.validate(store)
    assert bad["violated"] >= 1, bad

    _values(store, start="2026-04-01", end="2026-05-01")   # correct order
    good = guardrails.validate(store)
    assert good["violated"] == 0, good
    store.close()


def test_shapes_never_use_a_synthetic_path(tmp_path):
    store = _store(tmp_path)
    _rule(store, "The end date must be later than the start date.")
    shapes, _ = guardrails.compile_all(store)
    allowed = {prop_iri("Contract.start_dt"), prop_iri("Contract.end_dt"),
               prop_iri("Contract.name")}
    for path in shapes.objects(None, SH.path):
        assert path in allowed, f"shape path is not a declared property: {path}"
    store.close()


def test_a_rule_without_a_resolvable_property_is_not_compiled(tmp_path):
    store = _store(tmp_path)
    rid = onto.add_rule(store, "A contract must be sensible.", kind="invariant",
                        subject="Contract")
    onto.decide(store, "rule", rid, "accepted")
    shapes, meta = guardrails.compile_all(store)
    assert len(shapes) == 0
    assert meta[0]["expressible"] is False
    store.close()
