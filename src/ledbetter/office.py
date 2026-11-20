"""Office text: DOCX and PDF, without adding a new dependency for DOCX.

DOCX is a zip of XML; reading word/document.xml is enough for definitions and
policies. PDF uses pypdf when available; a scan without a text layer is reported
as a gap, never guessed.
"""
from __future__ import annotations

import io
import re
import zipfile
from html import unescape
from pathlib import Path

_TAG = re.compile(r"<[^>]+>")


def docx_text(path: str | Path) -> tuple[str, str]:
    """Return (text, error). Paragraph boundaries become newlines."""
    try:
        with zipfile.ZipFile(path) as archive:
            raw = archive.read("word/document.xml").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        return "", f"DOCX not readable: {type(exc).__name__}"
    raw = raw.replace("</w:p>", "\n").replace("<w:br/>", "\n")
    text = unescape(_TAG.sub("", raw))
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    if not cleaned.strip():
        return "", "DOCX contains no readable text"
    return cleaned, ""


def pdf_text(path: str | Path) -> tuple[str, str]:
    """Return (text, error). No OCR: a scan is a named gap."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return "", "PDF support requires pypdf"
    try:
        reader = PdfReader(io.BytesIO(Path(path).read_bytes()))
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:  # noqa: BLE001 - a broken PDF is a gap
        return "", f"PDF not readable: {type(exc).__name__}"
    text = "\n".join(pages).strip()
    if not text:
        return "", "PDF has no text layer (scanned); OCR is not implemented"
    return text, ""
