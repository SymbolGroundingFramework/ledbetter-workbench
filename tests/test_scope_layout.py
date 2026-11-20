"""Folder hints and scope manifests: where a file came from, not what it means."""
from __future__ import annotations

from pathlib import Path

from ledbetter.pipeline import run_ingest
from ledbetter.store import Store


def _corpus(tmp_path: Path) -> Path:
    root = tmp_path / "dropzone"
    scope = root / "systems" / "northline" / "departments" / "finance"
    scope.mkdir(parents=True)
    (scope / "schema.sql").write_text("CREATE TABLE t (x TEXT);\n", encoding="utf-8")
    return root


def test_path_convention_sets_scope_without_a_manifest(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(_corpus(tmp_path)))
    row = store.sources()[0]
    assert row["system"] == "northline"
    assert row["department"] == "finance"
    store.close()


def test_manifest_overrides_the_path_convention(tmp_path):
    root = _corpus(tmp_path)
    (root / "systems" / "northline" / "departments" / "finance" / "scope.yaml").write_text(
        "system: Northline Commercial\ndepartment: Revenue Operations\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    row = store.sources()[0]
    assert row["system"] == "Northline Commercial"
    assert row["department"] == "Revenue Operations"
    store.close()


def test_manifests_are_metadata_not_corpus_files(tmp_path):
    root = _corpus(tmp_path)
    (root / "systems" / "northline" / "departments" / "finance" / "scope.yaml").write_text(
        "kind: department\nname: Finance\nsystem: northline\ndepartment: finance\n",
        encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    names = {row["display_name"] for row in store.sources()}
    assert not any(name.lower().endswith(("scope.yaml", "corpus.yaml")) for name in names)
    store.close()
