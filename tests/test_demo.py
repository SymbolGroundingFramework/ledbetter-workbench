"""Bundled demo corpus: small, safe, and runnable from a fresh workspace."""
from __future__ import annotations

import json

from ledbetter.demo import seed, source_dir
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.start import prepare_demo
from ledbetter.store import Store


def test_demo_corpus_is_bundled_and_analyzable(tmp_path):
    assert (source_dir() / "schema" / "core.sql").is_file()
    corpus = seed(tmp_path / "demo_corpus")
    assert (corpus / "documents" / "ontology.md").is_file()
    store = Store(tmp_path / "demo.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute("SELECT COUNT(*) FROM source_table").fetchone()[0] == 3
    assert store.conn.execute("SELECT COUNT(*) FROM disagreement").fetchone()[0] >= 1
    store.close()


def test_prepare_demo_fills_export_and_kg_pages(tmp_path):
    """A first run must not open Export or KG on an empty page."""
    db, out, dist, corpus = prepare_demo(tmp_path)
    assert (dist / "export-manifest.json").is_file()
    assert (dist / "skos.ttl").is_file()
    assert (dist / "kg" / "mapping.yaml").is_file()
    manifest = json.loads((dist / "export-manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]

    # Second start on the same workspace adds nothing and still leaves them there.
    db2, out2, dist2, corpus2 = prepare_demo(tmp_path)
    assert (dist2 / "export-manifest.json").is_file()
    assert (dist2 / "kg" / "mapping.yaml").is_file()
    store = Store(db2)
    try:
        assert store.conn.execute("SELECT COUNT(*) FROM source").fetchone()[0] >= 7
    finally:
        store.close()
