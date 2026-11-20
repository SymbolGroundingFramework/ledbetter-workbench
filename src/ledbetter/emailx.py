"""Deterministic email extraction: definitional sentences, holder, date.

Reads .eml and .mbox exports only.  No network, no LLM, no credential.
"""
from __future__ import annotations

import email
import mailbox
import re
from email import policy
from email.utils import parsedate_to_datetime
from pathlib import Path

from .model import Definition

DEFINITION = re.compile(
    r"(?P<term>[A-Z][A-Za-z0-9 _\-]{2,40}?)\s+"
    r"(?:means|refers to|is defined as)\s+"
    r"(?P<definition>[^.\n]{8,300})",
    re.I,
)


def iter_email_definitions(path: str | Path):
    """Yield definitions message-by-message; never reads a whole mailbox."""
    p = Path(path)
    if p.suffix.lower() == ".mbox":
        box = mailbox.mbox(str(p))
        try:
            for index, message in enumerate(box):
                yield from _from_message(message, f"{p.name}#{index}")
        finally:
            box.close()
        return
    message = email.message_from_bytes(p.read_bytes(), policy=policy.default)
    yield from _from_message(message, p.name)


def parse_email_file(path: str | Path) -> list[Definition]:
    return list(iter_email_definitions(path))


def _from_mbox(path: Path) -> list[Definition]:
    records: list[Definition] = []
    box = mailbox.mbox(str(path))
    try:
        for index, message in enumerate(box):
            records.extend(_from_message(message, f"{path.name}#{index}"))
    finally:
        box.close()
    return records


def _from_message(message, source_label: str) -> list[Definition]:
    body = _plain_body(message)
    if not body:
        return []
    body = "\n".join(line for line in body.splitlines()
                     if not line.lstrip().startswith(">"))
    holder = _holder(message.get("From", ""))
    asserted = _date(message.get("Date"))
    message_id = message.get("Message-ID") or source_label
    records = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", body):
        match = DEFINITION.search(sentence)
        if not match:
            continue
        records.append(Definition(
            term=match.group("term").strip(),
            definition=match.group("definition").strip().rstrip("."),
            holder=holder,
            line=0,
            asserted_at=asserted,
            source_label=source_label,
            extractor="email",
            selector_kind="email_message",
            selector=str(message_id).strip("<>"),
        ))
    return records


def _plain_body(message) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                text = _part_text(part)
                if text:
                    return text
        return ""
    if message.get_content_maintype() == "text":
        return _part_text(message)
    return ""


def _part_text(part) -> str:
    try:
        text = part.get_content()
        if text:
            return text
    except Exception:
        pass
    payload = part.get_payload(decode=True)
    if isinstance(payload, bytes):
        return payload.decode(part.get_content_charset() or "utf-8", "replace")
    payload = part.get_payload()
    return payload if isinstance(payload, str) else ""


def _holder(raw: str) -> str:
    raw = str(raw or "").strip()
    return raw.split("<")[0].strip().strip('"') or "unattributed"


def _date(raw: str | None) -> str | None:
    if not raw:
        return None
    try:
        return parsedate_to_datetime(raw).date().isoformat()
    except Exception:
        return None
