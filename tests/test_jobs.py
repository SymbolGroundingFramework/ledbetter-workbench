"""Jobs: quick vs deep, and per-file progress inside discovery."""
from __future__ import annotations

import json

from ledbetter.jobs import create_job, get_job, run_job
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _corpus(tmp_path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "core.sql").write_text(
        "CREATE TABLE customer (customer_id INTEGER PRIMARY KEY, name TEXT);\n",
        encoding="utf-8")
    (root / "glossary.md").write_text(
        "# Glossary\n\n- **Customer**: A person who buys goods.\n", encoding="utf-8")
    return root


def _workspace(tmp_path):
    store = Store(tmp_path / "studio.db")
    store.close()
    return tmp_path / "studio.db", tmp_path / "out", tmp_path / "dist"


def test_quick_mode_stops_after_the_register(tmp_path):
    db, out, dist = _workspace(tmp_path)
    job = create_job(db, str(_corpus(tmp_path)), str(out), mode="quick",
                     dist_dir=str(dist))
    run_job(db, job["job_id"])
    state = get_job(db, job["job_id"])
    assert state["status"] == "completed", state.get("error")
    assert state["stage"] == "report"
    assert not (dist / "export-manifest.json").exists()


def test_deep_mode_finishes_the_package(tmp_path):
    db, out, dist = _workspace(tmp_path)
    job = create_job(db, str(_corpus(tmp_path)), str(out), mode="deep",
                     dist_dir=str(dist))
    run_job(db, job["job_id"])
    state = get_job(db, job["job_id"])
    assert state["status"] == "completed", state.get("error")
    assert state["stage"] == "validate"
    for name in ("skos.ttl", "shapes.ttl", "export-manifest.json",
                 "conformance.json", "conformance-report.md"):
        assert (dist / name).is_file(), name
    assert (dist / "kg" / "mapping.yaml").is_file()
    result = json.loads((dist / "conformance.json").read_text(encoding="utf-8"))
    assert result["conforms"] is True


def test_progress_names_every_file(tmp_path):
    store = Store(tmp_path / "studio.db")
    root = _corpus(tmp_path)
    run_ingest(store, str(root))
    seen: list[tuple[int, int, str]] = []
    run_discover(store, str(tmp_path / "out"),
                 progress=lambda done, total, name: seen.append((done, total, name)))
    assert len(seen) == 2
    assert all(total == 2 for _, total, _ in seen)
    assert seen[-1][0] == 2
    assert {name for _, _, name in seen} == {"core.sql", "glossary.md"}
    store.close()


def test_progress_callback_cannot_break_discovery(tmp_path):
    store = Store(tmp_path / "studio.db")
    root = _corpus(tmp_path)
    run_ingest(store, str(root))

    def explode(done, total, name):
        raise RuntimeError("progress bug")

    run_discover(store, str(tmp_path / "out"), progress=explode)
    assert store.conn.execute("SELECT COUNT(*) FROM type_candidate").fetchone()[0] > 0
    store.close()


def test_cancel_between_stages(tmp_path):
    db, out, dist = _workspace(tmp_path)
    job = create_job(db, str(_corpus(tmp_path)), str(out), mode="deep",
                     dist_dir=str(dist))
    store = Store(db)
    store.conn.execute("UPDATE analysis_job SET cancel_requested=1 WHERE job_id=?",
                       (job["job_id"],))
    store.conn.commit()
    store.close()
    run_job(db, job["job_id"])
    state = get_job(db, job["job_id"])
    assert state["status"] == "canceled"
