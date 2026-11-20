"""Methodology: competency questions and the Ontology 101 stages."""
from __future__ import annotations

from ledbetter import methodology, ontology as onto
from ledbetter.store import Store


def test_add_and_check_covered_question(tmp_path):
    store = Store(tmp_path / "studio.db")
    onto.add_concept(store, "Customer", "a buyer")
    onto.add_concept(store, "Invoice", "a request for payment")
    qid = methodology.add_question(store, "Which invoices belong to a customer?")
    result = methodology.check_question(store, qid)
    assert result["status"] == "answered"
    assert "invoices" in result["matched_terms"]
    store.close()


def test_uncovered_question_is_a_gap(tmp_path):
    store = Store(tmp_path / "studio.db")
    onto.add_concept(store, "Customer", "a buyer")
    qid = methodology.add_question(store, "Which shipments were delayed?")
    result = methodology.check_question(store, qid)
    assert result["status"] == "gapped"
    assert "shipments" in result["missing_concepts"]
    store.close()


def test_empty_question_rejected(tmp_path):
    store = Store(tmp_path / "studio.db")
    import pytest
    with pytest.raises(ValueError):
        methodology.add_question(store, "   ")
    store.close()


def test_stages_compute(tmp_path):
    store = Store(tmp_path / "studio.db")
    onto.add_concept(store, "Customer", "a buyer")
    stages = {s["key"]: s for s in methodology.stages(store)}
    assert stages["terms"]["value"] == 1
    assert stages["questions"]["status"] == "empty"
    assert stages["population"]["value"] == 0
    store.close()
