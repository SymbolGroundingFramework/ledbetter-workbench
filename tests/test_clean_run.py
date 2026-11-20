"""Starting clean: the register empties, the workspace does not disappear."""
from __future__ import annotations

from ledbetter.auth import add_user
from ledbetter.jobs import create_job
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _workspace(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(tmp_path / "corpus"))
    run_discover(store, str(tmp_path / "out"))
    return store


def _corpus(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "schema.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
        encoding="utf-8")
    return root


def test_clear_corpus_empties_the_register_but_keeps_users_and_jobs(tmp_path):
    _corpus(tmp_path)
    store = _workspace(tmp_path)
    add_user(store, "alice", "reviewer", "secret123")
    create_job(tmp_path / "studio.db", str(tmp_path / "corpus"),
               str(tmp_path / "out"))
    assert store.conn.execute("SELECT COUNT(*) FROM source").fetchone()[0] == 1
    assert store.conn.execute("SELECT COUNT(*) FROM type_candidate").fetchone()[0] > 0

    store.clear_corpus()

    for table in ("source", "type_candidate", "source_table", "artifact_span",
                  "candidate_evidence", "gap_item", "domain", "disagreement"):
        assert store.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    assert store.conn.execute("SELECT COUNT(*) FROM app_user").fetchone()[0] == 1
    assert store.conn.execute("SELECT COUNT(*) FROM analysis_job").fetchone()[0] == 1
    store.close()


def test_clear_corpus_is_reusable_and_discovers_again(tmp_path):
    _corpus(tmp_path)
    store = _workspace(tmp_path)
    store.clear_corpus()
    run_ingest(store, str(tmp_path / "corpus"))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute("SELECT COUNT(*) FROM source").fetchone()[0] == 1
    assert store.conn.execute("SELECT COUNT(*) FROM type_candidate").fetchone()[0] > 0
    store.close()
