"""Provenance audit: no candidate without a source, a locator, and a quote.

This is the operational form of the white-paper rule: plausibility is cheap;
evidence is not.  A model proposal is only a candidate when the sentence that
justified it can be produced.

Presence alone is a weak gate — a quote could be invented and still be present.
So the audit also checks that the quote occurs in the source it cites, with the
normalizations the parsers actually apply: collapsed whitespace, unfolded
quoted-printable email bodies, and HTML rendered to Markdown.
"""
from __future__ import annotations

import re
from pathlib import Path

from .store import Store

_WS = re.compile(r"\s+")
_SOFT_BREAK = re.compile(r"=\r?\n")


def _normalize(text: str) -> str:
    return _WS.sub(" ", text).strip()


def _unfold(text: str) -> str:
    """Undo quoted-printable soft line breaks, which the email parser also does."""
    return _SOFT_BREAK.sub("", text)


class SourceTexts:
    """Source text, read once per URI and normalized the way parsers see it."""

    def __init__(self, store=None) -> None:
        self._cache: dict[str, dict] = {}
        self._store = store

    def _captured(self, uri: str):
        """The captured revision, not whatever is at that path today."""
        if self._store is None:
            return None
        try:
            row = self._store.conn.execute(
                """SELECT sha256 FROM source WHERE uri=?
                   ORDER BY captured_at DESC, rowid DESC LIMIT 1""",
                (uri,)).fetchone()
        except Exception:  # noqa: BLE001 - a store without the table is not a gate
            return None
        digest = (row["sha256"] if row else "") or ""
        if not digest:
            return None
        candidate = Path(self._store.path).parent / "evidence" / "raw" / digest
        return candidate if candidate.is_file() else None

    def get(self, uri: str, kind: str) -> dict:
        if uri in self._cache:
            return self._cache[uri]
        entry = {"raw": "", "norm": "", "unfolded": "", "converted": ""}
        path = self._captured(uri) or Path(uri)
        try:
            raw = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        except OSError:
            raw = ""
        entry["raw"] = raw
        entry["norm"] = _normalize(raw)
        entry["unfolded"] = _normalize(_unfold(raw))
        if kind == "email":
            entry["unfolded"] = entry["unfolded"] or entry["norm"]
        if path.suffix.lower() in (".html", ".htm"):
            try:
                from .htmltext import html_to_markdown
                entry["converted"] = _normalize(html_to_markdown(raw))
            except Exception:  # noqa: BLE001 - a failed conversion is not a claim
                entry["converted"] = ""
        self._cache[uri] = entry
        return entry

    def verify(self, uri: str, kind: str, quote: str) -> str:
        """exact | normalized | unfolded | converted | unverified"""
        text = self.get(uri, kind)
        quote = quote.strip()
        if not quote:
            return "unverified"
        if quote in text["raw"]:
            return "exact"
        normalized = _normalize(quote)
        if normalized and normalized in text["norm"]:
            return "normalized"
        if normalized and normalized in text["unfolded"]:
            return "unfolded"
        if normalized and text["converted"] and normalized in text["converted"]:
            return "converted"
        return "unverified"


def audit(store: Store, check_quotes: bool = True) -> dict:
    rows = store.candidates()
    missing: list[dict] = []
    unverified: list[dict] = []
    verified = 0
    texts = SourceTexts(store)
    for row in rows:
        prov = store.provenance_for(row["candidate_id"])
        if not prov:
            missing.append({"candidate": row["label"], "kind": row["kind"],
                            "reason": "no evidence span"})
            continue
        if not (prov.get("selector") or "").strip():
            missing.append({"candidate": row["label"], "kind": row["kind"],
                            "reason": "span has no locator"})
            continue
        quote = (prov.get("quote") or "").strip()
        if not quote:
            missing.append({"candidate": row["label"], "kind": row["kind"],
                            "reason": "span has no quoted text"})
            continue
        if not check_quotes:
            verified += 1
            continue
        if not Path(prov["uri"]).is_file():
            # A registered file that is gone cannot verify anything.
            unverified.append({"candidate": row["label"], "kind": row["kind"],
                               "source": prov.get("source"),
                               "reason": "source file is missing"})
            continue
        how = texts.verify(prov["uri"], prov.get("kind") or "", quote)
        if how == "unverified":
            unverified.append({"candidate": row["label"], "kind": row["kind"],
                               "source": prov.get("source"),
                               "reason": "quote not found in source"})
        else:
            verified += 1
    return {
        "ok": not missing,
        "candidates": len(rows),
        "with_span": len(rows) - len(missing),
        "missing": missing,
        "quote_verified": verified,
        "quote_unverified": unverified,
    }
