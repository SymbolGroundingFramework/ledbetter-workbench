"""The returning reviewer: decisions must survive a restart and a re-analysis.

The happy-path test covers a first session. This covers the second one: the app
is reopened against the same store, the reviewer's work is still there, and
re-running the analysis does not quietly undo it.
"""
from __future__ import annotations

from pathlib import Path

from starlette.testclient import TestClient

from ledbetter import settings as app_settings
from ledbetter import workspaces as ws
from ledbetter.auth import add_user
from ledbetter.store import Store
from ledbetter.web import create_app
from tests.test_journey import _wait_for_job, _write_corpus


def _session(db: Path, dist: Path, out: Path) -> TestClient:
    app = create_app(str(db), str(dist), str(out))
    client = TestClient(app, raise_server_exceptions=False)
    client.post("/login", data={"name": "reviewer", "password": "secret-pass"})
    return client


def _analyse(client: TestClient, db: Path) -> None:
    client.post("/analysis/start-default", data={"mode": "quick"},
                follow_redirects=False)
    store = Store(db)
    job_id = store.conn.execute(
        "SELECT job_id FROM analysis_job ORDER BY rowid DESC LIMIT 1").fetchone()[0]
    store.close()
    status = _wait_for_job(client, job_id)
    assert status["status"] == "completed", status


def test_reviewer_work_survives_restart_and_reanalysis(tmp_path):
    corpus = _write_corpus(tmp_path / "corpus")
    db = tmp_path / "studio.db"
    out, dist = tmp_path / "out", tmp_path / "dist"
    app_settings.save(db, {"llm_enabled": False, "out_dir": str(out),
                           "dist_dir": str(dist), "corpus_dir": str(corpus)})
    store = Store(db)
    add_user(store, "reviewer", "admin", "secret-pass")
    store.close()

    # ---- first session -------------------------------------------------
    first = _session(db, dist, out)
    _analyse(first, db)
    first.post("/ontology/promote", follow_redirects=False)

    store = Store(db)
    concept_id = store.conn.execute(
        "SELECT concept_id FROM concept ORDER BY label LIMIT 1").fetchone()[0]
    predicate_ids = [r["predicate_id"] for r in store.conn.execute(
        "SELECT predicate_id FROM predicate")]
    store.close()

    first.post("/ontology/bulk", data={"kind": "concept", "status": "accepted",
                                       "ids": [concept_id]},
               follow_redirects=False)
    if predicate_ids:
        first.post("/ontology/bulk",
                   data={"kind": "predicate", "status": "accepted",
                         "ids": predicate_ids}, follow_redirects=False)

    # ---- the app is closed and reopened on the same store --------------
    store = Store(db)
    accepted_before = store.conn.execute(
        "SELECT COUNT(*) FROM predicate WHERE status='accepted'").fetchone()[0]
    concept_before = store.conn.execute(
        "SELECT status FROM concept WHERE concept_id=?", (concept_id,)).fetchone()[0]
    store.close()

    second = _session(db, dist, out)
    page = second.get("/ontology")
    assert page.status_code == 200
    assert concept_before == "accepted", "a decision must survive a restart"

    store = Store(db)
    accepted_after = store.conn.execute(
        "SELECT COUNT(*) FROM predicate WHERE status='accepted'").fetchone()[0]
    store.close()
    assert accepted_after == accepted_before, "restart must not change decisions"

    # the relationships page reflects the accepted work after a restart
    accepted_page = second.get("/relationships?status=accepted")
    assert accepted_page.status_code == 200

    # ---- re-running the analysis must not silently undo decisions ------
    _analyse(second, db)
    store = Store(db)
    accepted_after_rerun = store.conn.execute(
        "SELECT COUNT(*) FROM predicate WHERE status='accepted'").fetchone()[0]
    concept_after = store.conn.execute(
        "SELECT status FROM concept WHERE concept_id=?", (concept_id,)).fetchone()[0]
    store.close()
    assert concept_after == "accepted", "re-analysis must not reset a concept decision"
    assert accepted_after_rerun == accepted_after, (
        "re-analysis must not reset accepted predicates: "
        f"{accepted_after} -> {accepted_after_rerun}")

    # ---- retire a concept, then export --------------------------------
    second.post(f"/ontology/concept/{concept_id}/decide",
                data={"status": "deprecated"}, follow_redirects=False)
    store = Store(db)
    assert store.conn.execute(
        "SELECT status FROM concept WHERE concept_id=?",
        (concept_id,)).fetchone()[0] == "deprecated"
    store.close()

    second.post("/export", data={}, follow_redirects=False)
    skos = (dist / "skos.ttl").read_text(encoding="utf-8")
    assert "historyNote" in skos, "the export must record the superseded term"
