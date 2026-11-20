"""Change screening: added, changed, and removed files between runs."""
from __future__ import annotations

import json
from pathlib import Path

from ledbetter.changes import previous_sources, screen, write
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "core.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    (root / "glossary.md").write_text(
        "# Glossary\n\n- **Customer**: A buyer of goods.\n", encoding="utf-8")
    return root


def test_first_run_has_no_baseline(tmp_path):
    store = Store(tmp_path / "studio.db")
    root = _corpus(tmp_path)
    run_ingest(store, str(root))
    manifest = run_discover(store, str(tmp_path / "out"))

    changes = manifest["changes"]
    assert changes["baseline"] is False
    assert changes["files_after"] == 2
    assert (tmp_path / "out" / "changes.json").is_file()
    assert (tmp_path / "out" / "change-report.md").is_file()
    store.close()


def test_second_run_reports_added_changed_removed(tmp_path):
    store = Store(tmp_path / "studio.db")
    root = _corpus(tmp_path)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    assert previous_sources(tmp_path / "out")

    (root / "shipment.sql").write_text(
        "CREATE TABLE shipment (shipment_id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    (root / "core.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
        encoding="utf-8")
    (root / "glossary.md").unlink()

    run_ingest(store, str(root))
    changes = run_discover(store, str(tmp_path / "out"))["changes"]

    assert changes["baseline"] is True
    assert changes["added"] == ["shipment.sql"]
    assert changes["changed"] == ["core.sql"]
    assert changes["removed"] == ["glossary.md"]
    assert changes["unchanged"] == 0
    report = (tmp_path / "out" / "change-report.md").read_text(encoding="utf-8")
    assert "**3 change(s)**" in report
    assert "`shipment.sql`" in report
    store.close()


def test_a_removed_file_stops_contributing_candidates(tmp_path):
    store = Store(tmp_path / "studio.db")
    root = _corpus(tmp_path)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    before = store.conn.execute("SELECT COUNT(*) FROM type_candidate").fetchone()[0]
    assert before > 0

    (root / "core.sql").unlink()
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))

    classes = [r["label"] for r in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='class'")]
    assert "Customer" not in classes, "a deleted file must not keep its classes"
    store.close()


def test_unchanged_run_reports_zero_changes(tmp_path):
    store = Store(tmp_path / "studio.db")
    root = _corpus(tmp_path)
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    run_ingest(store, str(root))
    changes = run_discover(store, str(tmp_path / "out"))["changes"]
    assert changes["added"] == [] and changes["changed"] == []
    assert changes["removed"] == []
    assert changes["unchanged"] == 2
    store.close()


def test_write_is_readable_without_a_store(tmp_path):
    data = {"baseline": True, "added": ["a.sql"], "removed": [], "changed": [],
            "unchanged": 4, "files_before": 4, "files_after": 5}
    path = write(tmp_path, data)
    assert path.is_file()
    assert json.loads((tmp_path / "changes.json").read_text(encoding="utf-8")) == data
