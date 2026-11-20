"""Regression tests for bugs found while capturing screenshots."""
from __future__ import annotations

from pathlib import Path

from ledbetter.alignment import coverage, ensure_profile, mappings, set_mapping
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"

DDL = """-- booking: A reservation of capacity.
CREATE TABLE booking (
    booking_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
);
"""

CODE = '''class Booking:
    """A booking is a request that reserves capacity."""
'''


def test_rediscover_preserves_alignment(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))

    pid = ensure_profile(store, "bfo-cco-subset", "2.0")
    cid = store.conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='class' AND label='Customer'"
    ).fetchone()[0]
    set_mapping(store, cid, pid, "http://example.org/Entity", "close",
                "D. Okafor", status="asserted")

    manifest = run_discover(store, str(tmp_path / "out"))
    rows = mappings(store, pid)
    assert manifest["mappings_restored"] == 1
    assert len(rows) == 1
    assert rows[0]["target_iri"] == "http://example.org/Entity"
    assert rows[0]["status"] == "asserted"
    assert coverage(store, pid)["mapped"] == 1
    store.close()


def test_ddl_and_code_class_merge_into_one_candidate(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "booking.sql").write_text(DDL, encoding="utf-8")
    (corpus / "booking.py").write_text(CODE, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    rows = store.conn.execute(
        "SELECT * FROM type_candidate WHERE kind='class' AND label='Booking'"
    ).fetchall()
    assert len(rows) == 1
    evidence = store.conn.execute(
        "SELECT COUNT(*) FROM candidate_evidence WHERE candidate_id=?",
        (rows[0]["candidate_id"],)).fetchone()[0]
    assert evidence >= 2                     # DDL + code spans
    assert rows[0]["role_code"] == "entity"  # DDL classification preserved
    store.close()
