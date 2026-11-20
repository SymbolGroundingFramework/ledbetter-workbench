"""The happy path, end to end, through the HTTP surface a reviewer uses.

Other tests exercise functions. This one drives the app the way a person does:
drop files in a folder, press Analyze, watch the job finish, read the pages,
decide a relationship, export, and download the artifact.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from starlette.testclient import TestClient

from ledbetter import settings as app_settings
from ledbetter.auth import add_user
from ledbetter.store import Store
from ledbetter.web import create_app

CORPUS = {
    "schema/orders.sql": """
        CREATE TABLE customer (
          customer_id INTEGER PRIMARY KEY,
          customer_name TEXT NOT NULL,
          status_cd TEXT CHECK (status_cd IN ('active', 'churned'))
        );
        CREATE TABLE sales_order (
          order_id INTEGER PRIMARY KEY,
          customer_id INTEGER NOT NULL REFERENCES customer(customer_id),
          amount NUMERIC CHECK (amount > 0)
        );
    """,
    "documents/glossary.md": """
        A customer is a party that buys goods or services.
        A sales order is a request to buy, placed by one customer.
        A churned customer is not an active customer.
    """,
    "tickets/ORD-101.json": json.dumps({
        "key": "ORD-101",
        "summary": "An order must not be paid before it is confirmed",
        "description": "Decision: a sales order cannot be paid before confirmation.",
        "status": "Done",
    }),
}


def _write_corpus(root: Path) -> Path:
    for relative, text in CORPUS.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 120) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/jobs/{job_id}/status")
        data = response.json()
        if data.get("status") in ("completed", "done", "failed", "cancelled",
                                  "interrupted"):
            return data
        time.sleep(0.5)
    raise AssertionError(f"job {job_id} did not finish: {data}")


def test_reviewer_happy_path(tmp_path):
    corpus = _write_corpus(tmp_path / "corpus")
    db = tmp_path / "studio.db"
    out = tmp_path / "out"
    dist = tmp_path / "dist"
    # deterministic run: no model calls in a test
    app_settings.save(db, {"llm_enabled": False, "out_dir": str(out),
                           "dist_dir": str(dist), "corpus_dir": str(corpus)})
    store = Store(db)
    add_user(store, "reviewer", "admin", "secret-pass")
    store.close()

    app = create_app(str(db), str(dist), str(out))
    client = TestClient(app, raise_server_exceptions=False)
    client.post("/login", data={"name": "reviewer", "password": "secret-pass"})

    # 1. run analysis exactly as the page does
    response = client.post("/analysis/start-default",
                           data={"mode": "quick"}, follow_redirects=False)
    assert response.status_code == 303
    store = Store(db)
    row = store.conn.execute(
        "SELECT job_id FROM analysis_job ORDER BY rowid DESC LIMIT 1").fetchone()
    store.close()
    assert row is not None, "starting analysis must create a job"
    status = _wait_for_job(client, row[0])
    assert status["status"] == "completed", status

    # 2. promote what the analysis inferred, exactly as the Ontology page does
    #    (promotion is a reviewer action, not part of the run)
    assert client.post("/ontology/promote", follow_redirects=False).status_code == 303

    # 3. the register now has what the pages read
    store = Store(db)
    tables = store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0]
    predicates = store.conn.execute("SELECT COUNT(*) FROM predicate").fetchone()[0]
    concepts = store.conn.execute("SELECT COUNT(*) FROM concept").fetchone()[0]
    store.close()
    assert tables >= 2, "both tables should be parsed"
    assert predicates >= 1, "the foreign key should become a candidate relationship"
    assert concepts >= 1, "concepts should be proposed"

    # 4. every page a reviewer visits renders
    for path in ("/sources", "/matches", "/ontology", "/relationships",
                 "/taxonomy", "/lint", "/guardrails", "/instances",
                 "/methodology", "/export"):
        page = client.get(path)
        assert page.status_code == 200, f"{path} -> {page.status_code}"

    # 5. decide a relationship through the bulk action
    store = Store(db)
    ids = [r["predicate_id"] for r in store.conn.execute(
        "SELECT predicate_id FROM predicate WHERE status='proposed'")]
    store.close()
    assert ids, "a proposed predicate is needed to exercise review"
    client.post("/ontology/bulk",
                data={"kind": "predicate", "status": "accepted", "ids": ids},
                follow_redirects=False)
    store = Store(db)
    accepted = store.conn.execute(
        "SELECT COUNT(*) FROM predicate WHERE status='accepted'").fetchone()[0]
    events = store.conn.execute(
        "SELECT COUNT(*) FROM review_event WHERE action='accept'").fetchone()[0]
    store.close()
    assert accepted >= 1
    assert events >= 1, "a decision must leave a review event"

    # 6. export, then fetch an artifact over HTTP
    assert client.post("/export", data={}, follow_redirects=False).status_code in (200, 303)
    assert (dist / "skos.ttl").exists(), "export must write SKOS"
    assert (dist / "shapes.ttl").exists(), "export must write SHACL"
    assert (dist / "dataset.ttl").exists(), "export must describe the bundle"
    artifact = client.get("/export/file/skos.ttl")
    assert artifact.status_code == 200
    assert "skos:Concept" in artifact.text
