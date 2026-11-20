"""Decisions and rationale from tickets and emails.

A Jira ticket says "we decided X". An email says "the reason we did Y is…".
These are typed claims with evidence — the rationale behind the ontology, not
just its content. Extracted deterministically from decision markers.
"""
from __future__ import annotations

import re

from .store import Store, uid

_DECISION = re.compile(
    r"(?:we decided|decision:|decided that|it was decided|the decision is)"
    r"[:\s]+(.{10,300}?)(?:\.|$)", re.I)
_RATIONALE = re.compile(
    r"(?:the reason|because|the rationale|so that|in order to)"
    r"[:\s]+(.{10,300}?)(?:\.|$)", re.I)


def extract(text: str, filename: str) -> list[dict]:
    """Decision and rationale claims from a ticket or email body."""
    out = []
    for m in _DECISION.finditer(text):
        out.append({"kind": "decision", "text": m.group(1).strip()[:240],
                    "file": filename})
    for m in _RATIONALE.finditer(text):
        out.append({"kind": "rationale", "text": m.group(1).strip()[:240],
                    "file": filename})
    return out


def store_claims(store: Store, text: str, filename: str) -> int:
    """Store decision/rationale claims as conditional rule candidates."""
    created = 0
    for claim in extract(text, filename):
        before = store.conn.total_changes
        store.conn.execute(
            """INSERT OR IGNORE INTO rule
               (rule_id, statement, kind, subject, expression, evidence, status,
                source, version, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (uid("rule", filename, claim["text"][:40]),
             claim["text"], claim["kind"], "", "",
             filename, "proposed", f"{claim['kind']}:prose", 1,
             _now()))
        if store.conn.total_changes > before:
            created += 1
    store.conn.commit()
    return created


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
