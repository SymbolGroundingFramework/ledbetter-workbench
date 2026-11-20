"""P0 acceptance tests, straight from BUILD_PLAN.md §4."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from ledbetter.pipeline import run_discover, run_ingest, run_report
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


@pytest.fixture()
def ws(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    yield store, tmp_path
    store.close()


def test_ingest_registers_and_hashes(ws):
    store, _ = ws
    sources = store.sources()
    assert {s["kind"] for s in sources} == {"ddl", "document"}
    assert {s["display_name"] for s in sources} == {"acme_schema.sql", "definitions.md"}
    assert all(len(s["sha256"]) == 64 for s in sources)


def test_every_candidate_has_a_span(ws):
    store, _ = ws
    rows = store.candidates()
    assert rows
    assert all(r["evidence_count"] >= 1 for r in rows)
    for r in rows:
        span = store.conn.execute(
            """SELECT s.selector FROM candidate_evidence e
               JOIN artifact_span s USING (span_id) WHERE e.candidate_id=?""",
            (r["candidate_id"],),
        ).fetchone()
        assert span and span["selector"]


def test_class_property_relation_coverage(ws):
    store, _ = ws
    assert store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0] == 7
    classes = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='class'").fetchone()[0]
    assert classes == 6                       # every non-junction table, once
    properties = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='property'").fetchone()[0]
    assert properties == 25                   # every column of class-bearing tables
    relations = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='relation'").fetchone()[0]
    assert relations == 8                     # every foreign key


def test_category_is_reference(ws):
    store, _ = ws
    role = store.conn.execute(
        "SELECT role FROM source_table WHERE table_name='category'").fetchone()[0]
    assert role == "reference"


def test_junction_is_not_a_class(ws):
    store, _ = ws
    role = store.conn.execute(
        "SELECT role FROM source_table WHERE table_name='product_category'").fetchone()[0]
    assert role == "junction"
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='class' AND label='ProductCategory'"
    ).fetchone() is None


def test_status_columns_are_value_sets_not_classes(ws):
    store, _ = ws
    labels = [r[0] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='value_set'")]
    assert "Customer.status values" in labels
    assert "Orders.status values" in labels
    assert store.conn.execute(
        "SELECT 1 FROM type_candidate WHERE kind='class' AND label='Status'").fetchone() is None


def test_snapshot_copy_is_flagged_not_a_second_class(ws):
    store, _ = ws
    assert store.conn.execute(
        """SELECT 1 FROM type_candidate
           WHERE label LIKE '%cust_name%denormalized copy%'"""
    ).fetchone()
    assert store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='class' AND label='Customer'"
    ).fetchone()[0] == 1


def test_reports_are_written(ws):
    store, tmp = ws
    result = run_report(store, str(tmp / "out"))
    coverage = Path(result["coverage"]).read_text(encoding="utf-8")
    gaps = Path(result["gap_report"]).read_text(encoding="utf-8")
    assert "# Coverage" in coverage and "product_category" in coverage
    assert "# Gap report" in gaps


def test_unknown_file_is_a_gap_not_a_crash(tmp_path):
    corpus = tmp_path / "corpus"
    shutil.copytree(CORPUS, corpus)
    (corpus / "mystery.xyz").write_bytes(b"\x00\x01not a known format")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    assert store.conn.execute(
        "SELECT kind FROM source WHERE display_name='mystery.xyz'").fetchone()[0] == "unknown"
    run_discover(store, str(tmp_path / "out"))
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject='mystery.xyz'").fetchone()
    assert gap and "no P0/P1 extractor" in gap["reason"]
    store.close()


def test_packaged_schema_matches_root_copy():
    root = Path(__file__).resolve().parents[1]
    assert (root / "schema.sql").read_bytes() == (root / "src" / "ledbetter" / "schema.sql").read_bytes()
