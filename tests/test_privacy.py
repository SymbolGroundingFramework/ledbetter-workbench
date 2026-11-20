"""PII scan and export redaction."""
from __future__ import annotations

from pathlib import Path

from ledbetter.cli import main
from ledbetter.exporters import run_export
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.privacy import redact, scan_corpus, write_report
from ledbetter.store import Store

DOC = """# Notes

## Customer

- **Definition:** A buyer; contact ops@example.com or 555-123-4567 for exceptions.  
  Holder: Ops · 2025-01-01
"""


def _corpus(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "notes.md").write_text(DOC, encoding="utf-8")
    return corpus


def test_redact_patterns():
    assert redact("mail a@b.com") == "mail [EMAIL]"
    assert redact("call 555-123-4567") == "call [PHONE]"
    assert redact(None) is None


def test_scan_and_report(tmp_path):
    corpus = _corpus(tmp_path)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    result = scan_corpus(store)
    assert result["totals"]["email"] == 1
    assert result["totals"]["phone"] == 1
    path = write_report(result, tmp_path / "out")
    text = path.read_text(encoding="utf-8")
    assert "a***@b.com" not in text            # only masked samples
    assert "o***@example.com" in text
    assert "555-123-4567" not in text
    store.close()

    code = main(["--db", str(tmp_path / "studio.db"), "privacy",
                 "--out", str(tmp_path / "out")])
    assert code == 0


def test_export_redaction_is_declared(tmp_path):
    corpus = _corpus(tmp_path)
    (corpus / "schema.sql").write_text(
        "-- customer: A buyer; contact ops@example.com or 555-123-4567.\n"
        "CREATE TABLE customer (\n"
        "    customer_id INTEGER PRIMARY KEY\n"
        ");\n", encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    run_export(store, str(tmp_path / "dist"), ["skos"], redact=True)
    text = (tmp_path / "dist" / "skos.ttl").read_text(encoding="utf-8")
    assert "[EMAIL]" in text and "[PHONE]" in text
    assert "ops@example.com" not in text
    loss = (tmp_path / "dist" / "loss-report.md").read_text(encoding="utf-8")
    assert "PII redaction" in loss
    assert "no longer verbatim" in loss

    run_export(store, str(tmp_path / "raw"), ["skos"], redact=False)
    raw = (tmp_path / "raw" / "skos.ttl").read_text(encoding="utf-8")
    assert "ops@example.com" in raw
    store.close()
