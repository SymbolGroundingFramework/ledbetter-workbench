"""Corner cases across the alignment surfaces: empty corpus, odd queries."""
from __future__ import annotations

from pathlib import Path

from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.search import search
from ledbetter.store import Store


def test_empty_corpus_does_not_crash_any_stage(tmp_path):
    corpus = tmp_path / "empty"
    corpus.mkdir()
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    manifest = run_export(store, tmp_path / "dist", formats=["skos"])
    assert manifest["counts"].get("domain_bundles") is None
    assert not (tmp_path / "dist" / "domains").exists() or         not any((tmp_path / "dist" / "domains").iterdir())
    store.close()


def test_search_tolerates_wildcards_and_punctuation(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "a.sql").write_text("CREATE TABLE customer (id INTEGER);\n",
                                  encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    for query in ("%", "_", "customer' OR 1=1 --", "  "):
        result = search(store, query)
        assert "groups" in result
    store.close()


def test_manifest_context_overrides_the_folder(tmp_path):
    root = tmp_path / "corpus"
    folder = root / "systems" / "alpha" / "departments" / "customer" / \
        "contexts" / "folder-name"
    folder.mkdir(parents=True)
    (folder / "scope.yaml").write_text(
        "kind: department\nname: Customer\ncontext: billing\n", encoding="utf-8")
    (folder / "schema.sql").write_text(
        "CREATE TABLE customer (id INTEGER);\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    row = store.conn.execute("SELECT context FROM source").fetchone()
    assert row["context"] == "billing"
    store.close()
