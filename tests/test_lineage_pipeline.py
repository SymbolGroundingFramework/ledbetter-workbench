"""SQL lineage is extracted during discovery, stored, and shown."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _corpus(tmp_path: Path) -> Path:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "a.sql").write_text(
        "CREATE TABLE analytics.customer AS SELECT * FROM raw.crm_customer;\n",
        encoding="utf-8")
    (corpus / "b.sql").write_text(
        "INSERT INTO billing.customer (id) SELECT id FROM crm.account;\n",
        encoding="utf-8")
    return corpus


def test_discovery_stores_lineage_edges(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))

    edges = [tuple(row) for row in store.conn.execute(
        "SELECT target_table, source_table, kind FROM data_lineage ORDER BY target_table")]
    assert ("analytics.customer", "raw.crm_customer", "ctas") in edges
    assert ("billing.customer", "crm.account", "insert") in edges

    run_discover(store, str(tmp_path / "out"))
    again = store.conn.execute("SELECT COUNT(*) FROM data_lineage").fetchone()[0]
    assert again == len(edges), "re-discovery must not duplicate edges"
    store.close()


def test_lineage_page_renders_edges(tmp_path):
    from fastapi.testclient import TestClient
    from ledbetter.web import create_app

    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    store.close()

    app = create_app(str(db), str(tmp_path / "dist"))
    with TestClient(app) as client:
        page = client.get("/lineage")
    assert page.status_code == 200
    assert "analytics.customer" in page.text
    assert "raw.crm_customer" in page.text


def test_column_level_edges_are_stored(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "load.sql").write_text(
        "INSERT INTO billing.customer (customer_id, email_address) "
        "SELECT c.id, c.email FROM crm.customer c;\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    rows = {(r["source_table"], r["source_column"], r["target_table"],
             r["target_column"]) for r in store.conn.execute(
        "SELECT * FROM data_lineage_column")}
    assert ("crm.customer", "email", "billing.customer", "email_address") in rows
    assert ("crm.customer", "id", "billing.customer", "customer_id") in rows
    store.close()
