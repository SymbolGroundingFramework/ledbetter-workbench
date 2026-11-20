"""Baseline glossary import: claims with provenance, conflicts kept."""
from __future__ import annotations

from pathlib import Path

from ledbetter.glossary import import_rows, read_glossary, reconcile
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.provenance import audit
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"

CSV = """term,definition,owner
Customer,"A party with a commercial agreement with Harborline.",Data Architecture
Active customer,"any account with a signed contract, regardless of order activity",Platform Architecture
Dwell time,"The time between terminal gate-in and gate-out.",Operations
"""

CONFLICT = """term,definition,owner
Active customer,"an account with at least one invoice posted in the trailing 12 months",Finance
"""


def _store(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_import_creates_claims_with_cell_provenance(tmp_path):
    store = _store(tmp_path)
    path = tmp_path / "baseline.csv"
    path.write_text(CSV, encoding="utf-8")
    rows = read_glossary(path)

    result = import_rows(store, rows, path)
    assert set(result["new"]) == {"Customer", "Dwell time"}
    assert result["conflicting"] == []
    assert result["matched"] == ["Active customer"]

    claims = {c["term"]: c for c in store.definition_claims()}
    assert "Customer" in claims and "Dwell time" in claims
    prov = store.provenance_for(claims["Customer"]["candidate_id"])
    assert prov["selector_kind"] == "cell"
    assert prov["selector"].startswith("row ")
    assert "Harborline" in prov["quote"]
    assert audit(store)["ok"]

    # A second import is idempotent: identical definitions are matched.
    again = import_rows(store, rows, path)
    assert again["new"] == [] and again["conflicting"] == []
    store.close()


def test_import_keeps_conflict_visible(tmp_path):
    store = _store(tmp_path)
    path = tmp_path / "conflict.csv"
    path.write_text(CONFLICT, encoding="utf-8")
    result = import_rows(store, read_glossary(path), path)
    assert result["conflicting"] == ["Active customer"]
    assert result["disagreements_created"] >= 1

    rec = reconcile(store, read_glossary(path))
    assert len(rec["matched"]) == 1          # the imported claim is now the match
    # Nothing was merged: the register now holds both definitions.
    defs = {c["definition"] for c in store.definition_claims()
            if c["term"].lower() == "active customer"}
    assert len(defs) >= 2
    store.close()
