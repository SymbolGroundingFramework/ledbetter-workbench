"""DOCX, PDF, and protobuf: read what is there, name what is not."""
from __future__ import annotations

import zipfile

from ledbetter.pipeline import run_discover, run_ingest
from ledbetter.store import Store

DOCX_XML = (
    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:body><w:p><w:r><w:t>Customer: the party that buys goods.</w:t></w:r></w:p>'
    '</w:body></w:document>')


def test_docx_glossary_becomes_a_claim(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    with zipfile.ZipFile(corpus / "glossary.docx", "w") as archive:
        archive.writestr("word/document.xml", DOCX_XML)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    assert store.conn.execute(
        "SELECT status FROM source WHERE display_name LIKE '%docx%'").fetchone()[0] == "parsed"
    terms = {row[0] for row in store.conn.execute(
        "SELECT term FROM definition_claim")}
    assert "Customer" in terms
    store.close()


def test_pdf_without_text_layer_is_a_named_gap(tmp_path):
    from pypdf import PdfWriter

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with (corpus / "blank.pdf").open("wb") as handle:
        writer.write(handle)
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    gaps = [row[0] for row in store.conn.execute("SELECT reason FROM gap_item")]
    assert any("no text layer" in reason for reason in gaps)
    store.close()


def test_protobuf_message_is_a_class(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "customer.proto").write_text(
        'message Customer {\n  string email = 1;\n}\n', encoding="utf-8")
    store = Store(tmp_path / "studio.db")
    run_ingest(store, str(corpus))
    run_discover(store, str(tmp_path / "out"))
    labels = {row[0] for row in store.conn.execute(
        "SELECT label FROM type_candidate WHERE kind='class'")}
    assert "Customer" in labels
    store.close()
