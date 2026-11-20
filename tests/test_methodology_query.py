"""A competency question is answerable when a query returns, not when words match."""
from __future__ import annotations

from ledbetter import methodology
from ledbetter import ontology as onto
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    corpus = tmp_path / "corpus"
    (corpus / "schema").mkdir(parents=True)
    (corpus / "schema" / "s.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    onto.promote_concepts(store)
    store.conn.execute(
        """INSERT INTO instance (instance_id, concept, label, source, row_ref,
           created_at) VALUES ('i1','customer','Acme','t','0','now')""")
    store.conn.commit()
    return store


def test_question_is_answered_with_a_query_and_a_count(tmp_path):
    store = _store(tmp_path)
    qid = methodology.add_question(store, "How many customers are there?")
    result = methodology.answer_with_query(store, qid)
    assert result["status"] == "answered"
    assert result["count"] == 1
    assert "SELECT (COUNT(*) AS ?n)" in result["query"]
    row = store.conn.execute(
        "SELECT answer_status, query_text, answer_count FROM competency_question"
        " WHERE question_id=?", (qid,)).fetchone()
    assert row["answer_status"] == "answered"
    assert row["answer_count"] == 1
    assert row["query_text"].startswith("SELECT")
    store.close()


def test_unresolvable_question_is_a_gap_with_the_missing_terms(tmp_path):
    store = _store(tmp_path)
    qid = methodology.add_question(store, "How many hyperspace lanes exist?")
    result = methodology.answer_with_query(store, qid)
    assert result["status"] == "gapped"
    assert result["query"] == ""
    assert "hyperspace" in result["missing_terms"]
    store.close()


def test_unknown_question_is_refused(tmp_path):
    store = _store(tmp_path)
    import pytest
    with pytest.raises(ValueError):
        methodology.answer_with_query(store, "nope")
    store.close()
