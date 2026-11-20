"""P1 acceptance tests: definitions, conflicts, stewards, glossary."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from ledbetter.glossary import read_glossary, reconcile
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


@pytest.fixture()
def ws(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    yield store, tmp_path
    store.close()


def test_sample_yields_three_definitions(ws):
    store, _ = ws
    claims = store.definition_claims()
    assert len(claims) == 3
    assert {c["term"] for c in claims} == {"active customer"}
    assert {c["holder"] for c in claims} == {
        "D. Okafor", "M. Chen", "Platform Architecture"}
    assert all(c["asserted_at"] for c in claims)


def test_conflicts_keep_both_holders_and_dates(ws):
    store, _ = ws
    rows = store.disagreements()
    assert len(rows) >= 1
    first = rows[0]
    assert first["term"] == "active customer"
    assert first["holder_a"] and first["holder_b"]
    assert first["at_a"] and first["at_b"]
    assert first["status"] == "open"


def test_stewards_are_mined_not_assigned(ws):
    store, _ = ws
    people = {s["person"] for s in store.stewards()}
    assert people == {"D. Okafor", "M. Chen", "Platform Architecture"}
    assert all(s["status"] == "candidate" for s in store.stewards())


def test_glossary_reconciles_matched_conflicting_new_missing(ws):
    store, tmp = ws
    path = tmp / "glossary.csv"
    path.write_text(
        "term,definition,owner\n"
        "active customer,any account with a signed contract regardless of order activity,Platform Architecture\n"
        "net revenue,Total revenue less returns,Finance\n",
        encoding="utf-8",
    )
    result = reconcile(store, read_glossary(path))
    assert len(result["matched"]) == 1          # punctuation/case-insensitive match
    assert len(result["conflicting"]) == 0      # it matched one claim; no new disagreement
    assert {r["term"] for r in result["new"]} == {"net revenue"}
    assert result["missing"] == []              # the register term is present

    only_new = tmp / "only_new.csv"
    only_new.write_text("term,definition\nnet revenue,Total revenue less returns\n",
                        encoding="utf-8")
    result = reconcile(store, read_glossary(only_new))
    assert {r["term"] for r in result["missing"]} == {"active customer"}


def test_email_definitions_are_extracted(tmp_path):
    corpus = tmp_path / "corpus"
    shutil.copytree(CORPUS, corpus)
    (corpus / "thread.eml").write_bytes(
        b"From: M. Chen <m.chen@example.com>\r\n"
        b"Date: Wed, 11 Jun 2025 10:00:00 -0500\r\n"
        b"Message-ID: <abc123@example.com>\r\n"
        b"Subject: definition\r\n"
        b"Content-Type: text/plain\r\n\r\n"
        b"Active customer means anyone who has logged in within 90 days.\r\n"
    )
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    claims = store.definition_claims()
    assert any(c["holder"] == "M. Chen" and c["asserted_at"] == "2025-06-11"
               for c in claims)
    email_claims = store.conn.execute(
        """SELECT COUNT(*) FROM definition_claim c
           JOIN type_candidate t USING (candidate_id) WHERE t.extractor='email'"""
    ).fetchone()[0]
    assert email_claims == 1
    store.close()
