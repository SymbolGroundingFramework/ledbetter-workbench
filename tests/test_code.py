"""Deterministic Python code extraction."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.provenance import audit
from ledbetter.store import Store

CODE = '''"""Booking service."""
from enum import Enum


class BookingStatus(str, Enum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"


class Booking:
    """A booking is a customer request that reserves capacity."""

    def confirm(self):
        return True
'''


def test_python_classes_and_enums_become_candidates(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "booking.py").write_text(CODE, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))

    rows = {r["label"]: r for r in store.conn.execute(
        "SELECT * FROM type_candidate WHERE extractor='code'")}
    assert {"Booking", "BookingStatus", "BookingStatus values"} <= set(rows)
    assert rows["Booking"]["definition"] == "A booking is a customer request that reserves capacity."
    assert rows["BookingStatus values"]["definition"] == "Allowed values: draft, confirmed"
    assert audit(store)["ok"]
    assert not store.conn.execute(
        "SELECT 1 FROM gap_item WHERE reason LIKE '%kind ''code''%'").fetchone()
    store.close()


def test_syntax_error_is_a_gap(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "broken.py").write_text("def broken(:\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    gap = store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject='broken.py'").fetchone()
    assert gap and "Python parse failed" in gap["reason"]
    store.close()
