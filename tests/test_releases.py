"""Releases are frozen, hashed, and comparable."""
from __future__ import annotations

from pathlib import Path

from ledbetter import releases
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _store(tmp_path) -> Store:
    root = tmp_path / "corpus"
    for unit in ("alpha", "beta"):
        folder = root / "systems" / unit / "departments" / "hr"
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            "CREATE TABLE employee (id INTEGER);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_snapshot_has_manifest_and_hashes(tmp_path):
    store = _store(tmp_path)
    first = releases.create(store, tmp_path / "dist", label="baseline")
    assert (tmp_path / "dist" / "releases" / first["snapshot_id"] / "snapshot.json").is_file()
    assert first["files"]
    assert all(len(digest) == 64 for digest in first["files"].values())
    store.close()


def test_two_snapshots_diff_in_register_terms(tmp_path):
    store = _store(tmp_path)
    first = releases.create(store, tmp_path / "dist", label="first")
    store.conn.execute(
        """INSERT INTO type_candidate
           (candidate_id, kind, label, normalized_label, system, department,
            standing, extractor, confidence, created_at, updated_at)
           VALUES ('extra','class','Invoice','invoice','alpha','finance',
                   'candidate','test',0.5,'2026-11-12','2026-11-12')""")
    store.conn.commit()
    second = releases.create(store, tmp_path / "dist", label="second")
    comparison = releases.diff(first, second)
    assert comparison["counts"]["skos"]["before"] is not None
    assert releases.snapshots(tmp_path / "dist")[0]["snapshot_id"] == second["snapshot_id"]
    store.close()


def test_diff_reports_classes_and_links_not_only_counts(tmp_path):
    store = _store(tmp_path)
    first = releases.create(store, tmp_path / "dist", label="before")
    store.conn.execute(
        """INSERT INTO type_candidate
           (candidate_id, kind, label, normalized_label, system, department,
            standing, extractor, confidence, created_at, updated_at)
           VALUES ('new-class','class','Invoice','invoice','alpha','finance',
                   'candidate','test',0.5,'2026-11-12','2026-11-12')""")
    store.conn.execute(
        """INSERT INTO system_link
           (link_id, system_a, system_b, department_a, department_b,
            label_a, label_b, relation, confidence, status, method, created_at)
           VALUES ('link-1','alpha','beta','hr','hr','Employee','Staff',
                   'definitionConflict',0.9,'proposed','test','2026-11-12')""")
    store.conn.commit()
    second = releases.create(store, tmp_path / "dist", label="after")
    comparison = releases.diff(first, second)
    assert [item["label"] for item in comparison["classes_added"]] == ["Invoice"]
    assert comparison["links_added"][0]["relation"] == "definitionConflict"
    store.close()


def test_diff_reports_status_changes(tmp_path):
    store = _store(tmp_path)
    first = releases.create(store, tmp_path / "dist", label="proposed")
    link = store.conn.execute("SELECT link_id FROM system_link LIMIT 1").fetchone()[0]
    store.conn.execute("UPDATE system_link SET status='accepted' WHERE link_id=?",
                       (link,))
    store.conn.commit()
    second = releases.create(store, tmp_path / "dist", label="accepted")
    comparison = releases.diff(first, second)
    assert comparison["status_changed"]
    assert comparison["status_changed"][0]["to"] == "accepted"
    store.close()
