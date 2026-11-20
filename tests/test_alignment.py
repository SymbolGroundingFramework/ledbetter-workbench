"""Alignment Pack: profile registration, mapping status, declared loss."""
from __future__ import annotations

from pathlib import Path

import yaml

from ledbetter.alignment import (coverage, ensure_profile, export_pack,
                                 mappings, set_mapping)
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


def test_profile_is_idempotent_and_mapping_updates(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))

    p1 = ensure_profile(store, "bfo-cco-subset", "2.0", "http://example.org/bfo")
    p2 = ensure_profile(store, "bfo-cco-subset", "2.0")
    assert p1 == p2

    cid = store.conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='class' LIMIT 1"
    ).fetchone()[0]
    set_mapping(store, cid, p1, "http://example.org/Entity", "close",
                "D. Okafor", status="asserted")
    set_mapping(store, cid, p1, "http://example.org/Agent", "exact",
                "D. Okafor", status="asserted")
    rows = mappings(store, p1)
    assert len(rows) == 1
    assert rows[0]["target_iri"] == "http://example.org/Agent"

    cov = coverage(store, p1)
    assert cov["classes"] == 6
    assert cov["mapped"] == 1
    assert cov["asserted"] == 1
    assert len(cov["unmapped"]) == 5

    path = tmp_path / "pack.yaml"
    result = export_pack(store, p1, path)
    assert result["mappings"] == 1
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert data["profile"]["name"] == "bfo-cco-subset"
    assert data["unresolved"]
    assert data["declared_loss"]
    store.close()


def test_mapping_rejects_unknown_match_type(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    pid = ensure_profile(store, "p", "1")
    cid = store.conn.execute(
        "SELECT candidate_id FROM type_candidate WHERE kind='class' LIMIT 1"
    ).fetchone()[0]
    try:
        set_mapping(store, cid, pid, "http://example.org/X", "same-as", "A")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    store.close()
