"""Foundational kinds: proposed by heuristic, decided by a reviewer, on record."""
from __future__ import annotations

import pytest

from ledbetter import ontology as onto
from ledbetter.store import Store


def test_heuristic_sets_a_basis(tmp_path):
    store = Store(tmp_path / "studio.db")
    onto.add_concept(store, "Invoice", "a request for payment")
    onto.type_concepts(store)
    row = store.conn.execute(
        "SELECT kind, kind_basis FROM concept WHERE label='Invoice'").fetchone()
    assert row["kind"]
    assert row["kind_basis"] == "label heuristic"
    store.close()


def test_reviewer_overrides_and_the_basis_changes(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Invoice", "a request for payment")
    onto.type_concepts(store)
    onto.set_concept_kind(store, cid, "value", actor="Dana")
    row = store.conn.execute(
        "SELECT kind, kind_basis FROM concept WHERE concept_id=?", (cid,)).fetchone()
    assert row["kind"] == "value"
    assert row["kind_basis"] == "reviewer"
    event = store.conn.execute(
        "SELECT actor, note FROM review_event WHERE subject_id=? ORDER BY rowid DESC",
        (cid,)).fetchone()
    assert event["actor"] == "Dana"
    assert "kind" in (event["note"] or "")
    store.close()


def test_invalid_kind_and_unknown_concept_are_refused(tmp_path):
    store = Store(tmp_path / "studio.db")
    cid = onto.add_concept(store, "Invoice", "x")
    with pytest.raises(ValueError):
        onto.set_concept_kind(store, cid, "gadget")
    with pytest.raises(ValueError):
        onto.set_concept_kind(store, "nope", "entity")
    store.close()
