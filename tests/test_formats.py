"""Non-standard inputs: sniffing, HTML, containers, mixed folders."""
from __future__ import annotations

import zipfile
from pathlib import Path

from ledbetter.ingest import detect_kind
from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

TEXT_DOC = """# Notes

## Customer

- **Definition:** A party with a signed contract.  
  Holder: Data Architecture · 2025-01-01
"""

HTML_DOC = """<!doctype html>
<html><body>
<h2>Customer</h2>
<ul><li><strong>Definition:</strong> A party with a signed contract.<br>
Holder: Data Architecture · 2025-01-01</li></ul>
</body></html>
"""


def _run(tmp_path, files: dict[str, bytes]):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    for name, data in files.items():
        (corpus / name).write_bytes(data)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    return store


def test_unknown_text_extension_is_sniffed_as_document(tmp_path):
    store = _run(tmp_path, {"notes.notes": TEXT_DOC.encode("utf-8")})
    kind = store.conn.execute(
        "SELECT kind FROM source WHERE display_name='notes.notes'").fetchone()[0]
    assert kind == "document"
    assert store.conn.execute("SELECT COUNT(*) FROM definition_claim").fetchone()[0] == 1
    store.close()


def test_binary_unknown_is_a_gap(tmp_path):
    store = _run(tmp_path, {"blob.blob": b"\x00\x01\x02\xff\xfe"})
    kind = store.conn.execute(
        "SELECT kind FROM source WHERE display_name='blob.blob'").fetchone()[0]
    assert kind == "unknown"
    assert store.conn.execute(
        "SELECT 1 FROM gap_item WHERE subject='blob.blob'").fetchone()
    store.close()


def test_broken_pdf_and_empty_docx_are_explicit_gaps(tmp_path):
    docx = tmp_path / "fake.docx"
    with zipfile.ZipFile(docx, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w:document/>")
    store = _run(tmp_path, {
        "report.pdf": b"%PDF-1.4\nnot really",
        "fake.docx": docx.read_bytes(),
    })
    reasons = {r[0] for r in store.conn.execute(
        "SELECT reason FROM gap_item WHERE subject IN ('report.pdf','fake.docx')")}
    assert any("PDF" in r for r in reasons)
    assert any("DOCX contains no readable text" in r for r in reasons)
    store.close()


def test_html_document_is_converted_and_extracted(tmp_path):
    store = _run(tmp_path, {"customer.html": HTML_DOC.encode("utf-8")})
    claim = store.conn.execute("SELECT term, definition FROM definition_claim").fetchone()
    assert claim["term"].lower() == "customer"
    assert "signed contract" in claim["definition"]
    store.close()


def test_mixed_folder_does_not_crash(tmp_path):
    store = _run(tmp_path, {
        "a.sql": b"CREATE TABLE customer (id INTEGER PRIMARY KEY);\n",
        "b.md": TEXT_DOC.encode("utf-8"),
        "c.json": b'{"note": "not parsed"}',
        "d.bin": b"\x00\x01\x02",
        "e.html": HTML_DOC.encode("utf-8"),
        "f.unknown": b"plain text but not a definition",
    })
    classes = store.conn.execute(
        "SELECT COUNT(*) FROM type_candidate WHERE kind='class'").fetchone()[0]
    claims = store.conn.execute(
        "SELECT COUNT(*) FROM definition_claim").fetchone()[0]
    assert classes >= 1 and claims >= 2
    store.close()


def test_detect_kind_contract(tmp_path):
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    assert detect_kind(pdf) == "document"
    text = tmp_path / "x.weird"
    text.write_text("hello, this is text", encoding="utf-8")
    assert detect_kind(text) == "document"
    binary = tmp_path / "x.bin2"
    binary.write_bytes(b"\x00\x01")
    assert detect_kind(binary) == "unknown"
