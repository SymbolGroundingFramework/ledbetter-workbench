"""Two versions conflict: six rulings, nothing deleted."""
from __future__ import annotations

from pathlib import Path

import pytest

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.review import resolve
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


@pytest.fixture()
def ws(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    yield store
    store.close()


def _first(store):
    return store.disagreements()[0]


def test_a_governs_keeps_both_claims(ws):
    d = _first(ws)
    a = ws.claim(d["claim_a"])
    b = ws.claim(d["claim_b"])
    result = resolve(ws, d["disagreement_id"][:8], "a_governs", "D. Okafor",
                     note="finance definition is in force")
    assert result["status"] == "adjudicated"
    assert ws.disagreement(d["disagreement_id"])["status"] == "adjudicated"

    rows = {r["claim_id"]: r for r in ws.definition_claims()}
    assert rows[a["claim_id"]]["standing"] == "accepted"
    assert rows[b["claim_id"]]["standing"] == "superseded"
    assert rows[b["claim_id"]]["valid_until"] is not None
    assert len(rows) >= 3                      # nothing deleted

    event = ws.conn.execute("SELECT * FROM review_event").fetchone()
    assert event["actor"] == "D. Okafor"
    assert event["action"] == "adjudicate"
    assert event["note"]


def test_supersede_uses_the_later_version(ws):
    d = _first(ws)
    a, b = ws.claim(d["claim_a"]), ws.claim(d["claim_b"])
    earlier, later = (a, b) if (a["asserted_at"] or "") <= (b["asserted_at"] or "") else (b, a)
    resolve(ws, d["disagreement_id"], "supersede", "R. Patel")

    rows = {r["claim_id"]: r for r in ws.definition_claims()}
    assert rows[earlier["claim_id"]]["standing"] == "superseded"
    assert rows[earlier["claim_id"]]["valid_until"] == later["asserted_at"]
    assert rows[later["claim_id"]]["standing"] == "accepted"
    assert rows[later["claim_id"]]["supersedes"] == earlier["claim_id"]


def test_scope_partition_creates_declared_domains(ws):
    d = _first(ws)
    resolve(ws, d["disagreement_id"], "scope_partition", "R. Patel",
            scope_a="Finance", scope_b="Sales")
    domains = {r["name"]: r for r in ws.conn.execute("SELECT * FROM domain")}
    assert set(domains) == {"Finance", "Sales"}
    assert all(r["status"] == "declared" for r in domains.values())

    rows = {r["claim_id"]: r for r in ws.definition_claims()}
    for claim_id in (d["claim_a"], d["claim_b"]):
        assert rows[claim_id]["standing"] == "accepted"
        assert rows[claim_id]["scope"] == "domain"
        assert rows[claim_id]["domain_id"] in {r["domain_id"] for r in domains.values()}
    assert ws.disagreement(d["disagreement_id"])["status"] == "kept"


def test_defer_leaves_claims_untouched(ws):
    d = _first(ws)
    before = {r["claim_id"]: r["standing"] for r in ws.definition_claims()}
    resolve(ws, d["disagreement_id"], "defer", "R. Patel", note="needs CFO")
    after = {r["claim_id"]: r["standing"] for r in ws.definition_claims()}
    assert before == after
    assert ws.disagreement(d["disagreement_id"])["status"] == "deferred"
    assert ws.conn.execute("SELECT action FROM review_event").fetchone()[0] == "defer"


def test_split_requires_distinct_terms(ws):
    d = _first(ws)
    with pytest.raises(ValueError):
        resolve(ws, d["disagreement_id"], "split", "R. Patel",
                term_a="active customer", term_b="active customer")
    resolve(ws, d["disagreement_id"], "split", "R. Patel",
            term_a="active invoiced customer", term_b="active booking account")
    terms = {r["term"] for r in ws.definition_claims()}
    assert {"active invoiced customer", "active booking account"} <= terms
