"""A run says why it stopped, what it covered, and what would restart it."""
from __future__ import annotations

from pathlib import Path

from ledbetter.jobs import create_job, run_job
from ledbetter.store import Store


def test_completion_report_states_outcome_and_open_work(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "policy.md").write_text(
        "## Active customer\n\nActive customer means a purchase this year.\n",
        encoding="utf-8")
    db = tmp_path / "studio.db"
    Store(db).close()

    job = create_job(db, str(corpus), str(tmp_path / "out"), mode="quick")
    run_job(db, job["job_id"])

    report = (tmp_path / "out" / "completion.md").read_text(encoding="utf-8")
    assert "Outcome:" in report
    assert "Sources" in report
    assert "Still open" in report
    assert "What would restart the run" in report
    assert "Complete means every in-scope source" in report
