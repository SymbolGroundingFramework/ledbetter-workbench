"""Public/private dictionary grounding."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ledbetter.lexicon import ground, report
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DOC = """# Customer notes

## Customer

- **Definition:** A person who pays for goods or services.
  Holder: Sales · 2025-01-01
"""


def _store(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "customer.md").write_text(DOC, encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def _fake_synapedia(path):
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE synapedia_entry (
        entry_id INTEGER PRIMARY KEY, lemma TEXT, pos_ud TEXT, gloss TEXT,
        microgloss TEXT, canonical_id TEXT, source_type TEXT, ref_count INTEGER)""")
    con.execute("INSERT INTO synapedia_entry VALUES (1,'customer','NOUN',"
                "'someone who pays for goods or services','who_pays',"
                "'en.customer.who_pays.noun.wordnet','wordnet',100)")
    con.commit()
    con.close()


def test_private_entry_when_no_public_dictionary(tmp_path):
    store = _store(tmp_path)
    stats = ground(store, None, "atlas")
    assert stats["private"] >= 1
    link = store.conn.execute(
        "SELECT * FROM term_link WHERE term='Customer'").fetchone()
    assert link["namespace"] == "atlas"
    entry = store.conn.execute(
        "SELECT * FROM lexicon_entry WHERE entry_id=?", (link["entry_id"],)).fetchone()
    assert entry["is_public"] == 0
    assert entry["canonical_id"].startswith("en.customer.")
    assert entry["canonical_id"].endswith(".noun.atlas")
    store.close()


def test_public_entry_snapshots_canonical_id(tmp_path):
    store = _store(tmp_path)
    syn = tmp_path / "syn.db"
    _fake_synapedia(syn)
    stats = ground(store, syn, "atlas")
    assert stats["public"] >= 1
    link = store.conn.execute(
        "SELECT * FROM term_link WHERE term='Customer'").fetchone()
    assert link["namespace"] == "wordnet"
    entry = store.conn.execute(
        "SELECT * FROM lexicon_entry WHERE entry_id=?", (link["entry_id"],)).fetchone()
    assert entry["canonical_id"] == "en.customer.who_pays.noun.wordnet"
    assert entry["is_public"] == 1
    store.close()


def test_ghost_when_no_definition(tmp_path):
    store = Store(tmp_path / "studio.db")
    store.conn.execute(
        """INSERT INTO type_candidate
           (candidate_id,kind,label,normalized_label,standing,extractor,created_at,updated_at)
           VALUES ('c1','class','MysteryTerm','mysteryterm','candidate','test',datetime('now'),datetime('now'))""")
    store.conn.commit()
    stats = ground(store, None, "atlas")
    assert stats["ghost"] >= 1
    assert store.conn.execute(
        "SELECT status FROM term_link WHERE term='MysteryTerm'").fetchone()[0] == "ghost"
    store.close()


def test_report_written(tmp_path):
    store = _store(tmp_path)
    ground(store, None, "atlas")
    result = report(store, tmp_path / "out")
    assert result["terms"] >= 1
    assert (tmp_path / "out" / "lexicon.md").is_file()
    store.close()
