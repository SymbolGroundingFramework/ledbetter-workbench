"""Edge and corner cases the happy-path suites do not cover."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ledbetter.cli import main
from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest, run_report
from ledbetter.provenance import audit
from ledbetter.review import bulk_decide, decide_candidate, resolve, undo_event
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


@pytest.fixture()
def sample(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    yield store, tmp_path
    store.close()


def test_empty_corpus_flows_end_to_end(tmp_path):
    store = Store(tmp_path / "studio.db")
    manifest = run_discover(store, str(tmp_path / "out"))
    run_report(store, str(tmp_path / "out"))
    run_export(store, str(tmp_path / "dist"))
    assert manifest["counts"]["candidates"] == 0
    assert audit(store)["ok"]
    assert (tmp_path / "out" / "coverage.md").exists()
    assert (tmp_path / "dist" / "loss-report.md").stat().st_size > 100
    store.close()


def test_malformed_sql_is_a_gap_not_a_crash(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "broken.sql").write_text("CREATE TABLE ( ;;", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute(
        "SELECT 1 FROM gap_item WHERE subject='broken.sql'").fetchone()
    store.close()


def test_empty_sql_is_a_gap(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "empty.sql").write_text("-- nothing here\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject='empty.sql'").fetchone()
    assert gap and "no tables" in gap["reason"]
    store.close()


def test_binary_and_unknown_files_become_gaps(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "blob.bin").write_bytes(b"\x00\x01\x02\xff\xfe")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    kind = store.conn.execute(
        "SELECT kind FROM source WHERE display_name='blob.bin'").fetchone()[0]
    assert kind == "unknown"
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute(
        "SELECT 1 FROM gap_item WHERE subject='blob.bin'").fetchone()
    store.close()


def test_deleted_file_is_reported(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    target = corpus / "gone.sql"
    target.write_text("CREATE TABLE t (id INTEGER PRIMARY KEY);", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    target.unlink()
    run_discover(store, str(tmp_path / "out"))
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject='gone.sql'").fetchone()
    assert gap and "no longer exists" in gap["reason"]
    assert store.conn.execute(
        "SELECT status FROM source WHERE display_name='gone.sql'").fetchone()[0] == "failed"
    store.close()


def test_bad_dbt_yaml_is_a_gap(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "schema.yml").write_text("models: [oops\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute(
        "SELECT 1 FROM gap_item WHERE subject='schema.yml'").fetchone()
    store.close()


def test_bad_glossary_header_exits_cleanly(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("foo,bar\n1,2\n", encoding="utf-8")
    code = main(["--db", str(tmp_path / "s.db"), "glossary", str(bad),
                 "--out", str(tmp_path / "out")])
    assert code == 1


def test_invalid_register_json_exits_cleanly(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    code = main(["diff", str(bad), str(bad), "--out", str(tmp_path / "out")])
    assert code == 1


def test_ruling_error_paths(sample):
    store, _ = sample
    did = store.disagreements()[0]["disagreement_id"]
    with pytest.raises(ValueError):
        resolve(store, "missing-id", "a_governs", "A")
    with pytest.raises(ValueError):
        resolve(store, did, "bogus", "A")
    with pytest.raises(ValueError):
        resolve(store, did, "split", "A")               # no terms
    with pytest.raises(ValueError):
        resolve(store, did, "split", "A", term_a="x", term_b="x")
    with pytest.raises(ValueError):
        resolve(store, did, "scope_partition", "A")     # no scopes
    resolve(store, did, "a_governs", "A")
    with pytest.raises(ValueError):
        resolve(store, did, "b_governs", "B")           # already adjudicated


def test_candidate_and_undo_error_paths(sample):
    store, _ = sample
    with pytest.raises(ValueError):
        decide_candidate(store, "missing", "accept", "A")
    with pytest.raises(ValueError):
        decide_candidate(store, store.candidates()[0]["candidate_id"], "explode", "A")
    with pytest.raises(ValueError):
        undo_event(store, "missing", "A")
    assert bulk_decide(store, [], "accept", "A")["count"] == 0


def test_empty_database_web_pages(tmp_path):
    from ledbetter.web import create_app

    client = TestClient(create_app(str(tmp_path / "empty.db"), str(tmp_path / "dist")))
    for path in ("/", "/sources", "/candidates", "/domains", "/similarity",
                 "/conflicts", "/review", "/alignment", "/export", "/brief"):
        assert client.get(path).status_code == 200, path
    assert client.get("/candidates/missing").status_code == 404
    assert client.get("/conflicts/missing").status_code == 404


def test_malformed_register_structure_exits_cleanly(tmp_path):
    bad = tmp_path / "list.json"
    bad.write_text("[]", encoding="utf-8")
    code = main(["diff", str(bad), str(bad), "--out", str(tmp_path / "out")])
    assert code == 1


def test_ingest_missing_folder_exits_cleanly(tmp_path):
    code = main(["--db", str(tmp_path / "s.db"), "ingest",
                 str(tmp_path / "does-not-exist")])
    assert code == 1


def test_bulk_decide_is_all_or_nothing(sample):
    store, _ = sample
    valid = store.candidates()[0]["candidate_id"]
    before = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE standing='accepted'").fetchone()[0]
    with pytest.raises(ValueError):
        bulk_decide(store, [valid, "missing-id"], "accept", "A")
    after = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE standing='accepted'").fetchone()[0]
    assert after == before


def test_login_next_cannot_redirect_off_host(tmp_path):
    from ledbetter.auth import add_user
    from ledbetter.web import create_app

    db = tmp_path / "studio.db"
    store = Store(db)
    add_user(store, "admin", "admin", "password123")
    store.close()
    client = TestClient(create_app(str(db), str(tmp_path / "dist")))
    response = client.post("/login", data={"name": "admin",
                                           "password": "password123",
                                           "next": "https://evil.example/"},
                           follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_utf8_bom_ddl_is_parsed(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    sql = "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n"
    (corpus / "bom.sql").write_bytes(b"\xef\xbb\xbf" + sql.encode("utf-8"))
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='class' AND label='Customer'"
    ).fetchone()
    assert store.conn.execute(
        "SELECT 1 FROM gap_item WHERE reason LIKE '%no supported SQL dialect%'"
    ).fetchone() is None
    store.close()


def test_duplicate_table_names_keep_both_sources(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "crm.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name VARCHAR(20));\n",
        encoding="utf-8")
    (corpus / "billing.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, balance DECIMAL(10,2));\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    classes = store.conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='class' AND label='Customer'"
    ).fetchall()
    assert len(classes) == 1
    sources = store.conn.execute(
        """SELECT COUNT(DISTINCT s.source_id) FROM candidate_evidence e
           JOIN artifact_span s USING (span_id) WHERE e.candidate_id=?""",
        (classes[0]["candidate_id"],)).fetchone()[0]
    assert sources == 2

    props = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='property' AND label='Customer.name'"
    ).fetchone()[0]
    assert props == 1
    store.close()
