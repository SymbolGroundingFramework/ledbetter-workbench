"""Ontology lint: the automated anti-pattern QA."""
from __future__ import annotations

from ledbetter import lint, ontology as onto
from ledbetter.store import Store


def test_tautology_detected(tmp_path):
    store = Store(tmp_path / "studio.db")
    onto.add_concept(store, "Poodle", "anything with the appearance of a poodle")
    findings = lint.lint(store)
    assert any(f["kind"] == "tautology" and f["subject"] == "Poodle"
               for f in findings)
    store.close()


def test_undefined_accepted_detected(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "")
    onto.decide(store, "concept", cid, "accepted")
    findings = lint.lint(store)
    assert any(f["kind"] == "undefined" for f in findings)
    store.close()


def test_clean_ontology_has_no_high_findings(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Customer", "a party that buys")
    onto.decide(store, "concept", cid, "accepted")
    onto.add_predicate(store, "places", "Customer", "Order")
    findings = lint.lint(store)
    assert not [f for f in findings if f["severity"] == "high"]
    store.close()
