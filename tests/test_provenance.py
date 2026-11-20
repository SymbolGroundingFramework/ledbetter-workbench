"""The white-paper gate: no candidate without source, locator, and quote."""
from __future__ import annotations

from pathlib import Path

import yaml

from ledbetter.model import Candidate
from ledbetter.pipeline import run_discover, run_ingest, run_report
from ledbetter.provenance import audit
from ledbetter.store import Store

CORPUS = Path(__file__).resolve().parents[1] / "corpus" / "sample"


def test_every_candidate_cites_a_real_quote(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))

    result = audit(store)
    assert result["ok"], result["missing"]
    assert result["candidates"] > 0

    register = yaml.safe_load((tmp_path / "out" / "register.yaml").read_text(encoding="utf-8"))
    for row in register["candidates"]:
        assert row["source"] and row["selector"] and row["quote"]
        text = Path(store.conn.execute(
            "SELECT uri FROM source WHERE display_name=?", (row["source"],)
        ).fetchone()[0]).read_text(encoding="utf-8", errors="replace")
        assert row["quote"] in text, f"quote not found in {row['source']}: {row['label']}"
    store.close()


def test_audit_fails_when_evidence_is_removed(tmp_path):
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(CORPUS))
    run_discover(store, str(tmp_path / "out"))

    candidate = store.candidates()[0]["candidate_id"]
    store.conn.execute("DELETE FROM candidate_evidence WHERE candidate_id=?", (candidate,))
    store.conn.commit()

    result = audit(store)
    assert not result["ok"]
    assert result["missing"]

    run_report(store, str(tmp_path / "out"))
    coverage = (tmp_path / "out" / "coverage.md").read_text(encoding="utf-8")
    assert "Provenance — FAIL" in coverage
    store.close()


def _corpus(tmp_path, files: dict[str, str]) -> Path:
    root = tmp_path / "corpus"
    root.mkdir()
    for name, body in files.items():
        (root / name).write_text(body, encoding="utf-8")
    return root


def test_same_table_name_in_two_sources_quotes_its_own_file(tmp_path):
    """A table name is not an identity: two sources may both define `customer`."""
    root = _corpus(tmp_path, {
        "alpha.sql": "-- Alpha schema.\nCREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n",
        "beta.sql": "-- Beta schema.\nCREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n",
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))

    result = audit(store)
    assert result["missing"] == []
    assert result["quote_unverified"] == [], result["quote_unverified"]
    assert result["quote_verified"] == result["candidates"]

    # Every span quotes a line that is in its own file.
    for row in store.conn.execute(
            """SELECT src.uri, s.quoted_text FROM artifact_span s
               JOIN source src ON src.source_id = s.source_id"""):
        body = Path(row["uri"]).read_text(encoding="utf-8", errors="replace")
        quote = (row["quoted_text"] or "").strip()
        if quote:
            assert quote in body, f"{quote!r} not in {row['uri']}"
    store.close()


def test_an_invented_quote_is_reported(tmp_path):
    root = _corpus(tmp_path, {
        "alpha.sql": "-- Alpha schema.\nCREATE TABLE customer (customer_id INTEGER PRIMARY KEY);\n",
    })
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))
    source_id = store.conn.execute("SELECT source_id FROM source").fetchone()[0]

    store.add_candidate(Candidate(
        kind="class", label="Invented", anchor="invented", line=1,
        selector_kind="line_range", selector="1",
        quoted="a sentence that never appeared in the file"), source_id)

    result = audit(store)
    assert [item["candidate"] for item in result["quote_unverified"]] == ["Invented"]
    assert result["quote_verified"] == result["candidates"] - 1
    store.close()


def test_quoted_printable_soft_break_still_verifies(tmp_path):
    body = ("From: Sales <sales@example.com>\n"
            "Subject: definition\n\n"
            "A customer with at least one order in the=\n last twelve months.\n")
    root = _corpus(tmp_path, {"note.eml": body})
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(root))
    run_discover(store, str(tmp_path / "out"))

    result = audit(store)
    assert result["quote_unverified"] == [], result["quote_unverified"]
    store.close()


def test_evidence_survives_the_original_being_edited(tmp_path):
    from ledbetter.pipeline import run_discover, run_ingest
    from ledbetter.provenance import audit
    from ledbetter.store import Store

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    page = corpus / "policy.md"
    page.write_text("## Active customer\n\nActive customer means a purchase this year.\n",
                    encoding="utf-8")

    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert audit(store)["quote_verified"] > 0

    captured = list((tmp_path / "evidence" / "raw").glob("*"))
    assert captured, "the captured revision should be stored"
    assert captured[0].read_text(encoding="utf-8").startswith("## Active customer")

    page.write_text("## Active customer\n\nThe page was rewritten later.\n",
                    encoding="utf-8")
    second = audit(store)
    assert second["quote_verified"] > 0
    assert not second["quote_unverified"]
    store.close()
