"""Same unit, same domain, different bounded context is not equivalence."""
from __future__ import annotations

from pathlib import Path

from ledbetter import scale
from ledbetter.concepts import build_concepts
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    for context, definition in (
            ("billing", "party responsible for invoice payment"),
            ("qualification", "contact who completed a purchase")):
        folder = root / "systems" / "alpha" / "departments" / "customer" /             "contexts" / context
        folder.mkdir(parents=True)
        (folder / "schema.sql").write_text(
            f"-- A customer is the {definition}.\n"
            "CREATE TABLE customer (id INTEGER);\n", encoding="utf-8")
    return root


def test_context_flows_from_folder_to_source_and_candidate(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    contexts = {row["context"] for row in store.conn.execute(
        "SELECT context FROM source")}
    assert contexts == {"billing", "qualification"}
    rows = list(store.conn.execute(
        "SELECT label, context FROM type_candidate WHERE kind='class'"))
    assert len(rows) == 2
    assert {row["context"] for row in rows} == {"billing", "qualification"}
    store.close()


def test_cross_context_pair_is_conditional_not_equivalent(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    pairs, _ = scale.blocks(scale.build_index(store))
    assert pairs
    assert all(pair.hint == "conditional" for pair in pairs)
    view = build_concepts(store)
    assert not [c for c in view["concepts"] if len(c["aliases"]) > 1]
    store.close()


def test_domain_page_shows_contexts(tmp_path):
    from fastapi.testclient import TestClient
    from ledbetter.web import create_app

    db = tmp_path / "studio.db"
    store = Store(db)
    run_ingest(store, str(_corpus(tmp_path)))
    run_discover(store, str(tmp_path / "out"))
    store.close()
    app = create_app(str(db), str(tmp_path / "dist"), demo=True)
    with TestClient(app) as client:
        page = client.get("/domains/customer")
        assert page.status_code == 200
        assert "billing" in page.text and "qualification" in page.text
