"""Identifier-variant matching: cust_nm / cust_name / customer_name / customername.

The matcher proposes pairs; it never merges.  Labels are canonicalized through
common abbreviations and compared both as strings and as token sets.  Context
(same table, FK-related tables, same source) raises a pair's score.
"""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from .store import Store

# Short forms common in enterprise schemas.  Values are the canonical word.
ABBREV = {
    "cust": "customer", "cstmr": "customer", "acct": "account",
    "nm": "name", "qty": "quantity", "amt": "amount", "num": "number",
    "no": "number", "desc": "description", "addr": "address",
    "tel": "telephone", "phn": "phone", "dob": "dateofbirth",
    "dept": "department", "org": "organization", "emp": "employee",
    "prod": "product", "inv": "invoice", "pmt": "payment",
    "dt": "date", "ts": "timestamp", "stat": "status",
    "typ": "type", "hrs": "hours", "pct": "percent",
    "job": "project", "value": "amount", "tot": "total", "ext": "extended",
}
VOCAB = set(ABBREV) | set(ABBREV.values()) | {
    "customer", "name", "identifier", "id", "date", "status", "type",
    "account", "invoice", "payment", "product", "employee", "address",
    "fct", "dim", "stg", "raw", "src", "tbl", "vw",
}
WAREHOUSE_PREFIXES = {"fct", "dim", "stg", "raw", "src", "tbl", "vw"}


def _segment(token: str) -> list[str]:
    """Split a glued token against known long words first, then abbreviations."""
    token = token.lower()
    if not token:
        return []
    for known in sorted(VOCAB, key=len, reverse=True):
        if token == known:
            return [known]
        if token.startswith(known) and len(token) > len(known):
            rest = _segment(token[len(known):])
            if rest:
                return [known] + rest
    return [token]


def _expand(token: str) -> list[str]:
    return [ABBREV.get(part, part) for part in _segment(token)]


def canonical(label: str) -> str:
    """Canonical comparison form; the table prefix is irrelevant for a column."""
    text = label.split(".", 1)[1] if "." in label else label
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    tokens = [t for t in re.split(r"[^A-Za-z0-9]+", text) if t]
    out: list[str] = []
    for token in tokens:
        out.extend(_expand(token))
    if out and out[0] in WAREHOUSE_PREFIXES:
        out = out[1:]                      # fct_shipment / dim_customer
    return " ".join(out)


def score(a: str, b: str) -> float:
    ca, cb = canonical(a), canonical(b)
    if not ca or not cb:
        return 0.0
    if ca == cb:
        return 1.0
    ta, tb = set(ca.split()), set(cb.split())
    jaccard = len(ta & tb) / len(ta | tb)
    char = SequenceMatcher(None, ca, cb).ratio()
    blended = 0.65 * jaccard + 0.35 * char
    if ta < tb or tb < ta:                 # broader/narrower, not a spelling variant
        blended = max(0.70, blended)
    return round(blended, 3)


def _table(label: str) -> str | None:
    return label.split(".", 1)[0] if "." in label else None


def _column(label: str) -> str:
    return label.split(".", 1)[1] if "." in label else label


def _fk_edges(store: Store) -> set[frozenset]:
    edges = set()
    for row in store.conn.execute(
            "SELECT label FROM type_candidate WHERE kind='relation'"):
        parts = re.match(r"^(.+?)\.([^.]+)\s*->\s*(.+)$", row["label"])
        if parts:
            edges.add(frozenset((parts.group(1), parts.group(3))))
    return edges


def similar_pairs(store: Store, threshold: float = 0.85, kind: str | None = None,
                  limit: int = 100) -> list[dict]:
    rows = [r for r in store.candidates()
            if r["kind"] in ("class", "property") and (not kind or r["kind"] == kind)]
    edges = _fk_edges(store)
    pairs = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a["kind"] != b["kind"]:
                continue
            base = score(a["label"], b["label"])
            if base < 0.55:
                continue
            bonus, context = 0.0, []
            if a["kind"] == "property":
                ta, tb = _table(a["label"]), _table(b["label"])
                # The same column name in two tables is a join key, not a
                # spelling variant of one concept.
                if _column(a["label"]).lower() == _column(b["label"]).lower() \
                        and ta != tb:
                    continue
                if ta and ta == tb:
                    bonus += 0.05
                    context.append("same-table")
                elif ta and tb:
                    context.append("different-table")
                if ta and tb and frozenset((ta, tb)) in edges:
                    bonus += 0.03
                    context.append("fk-related")
            pa = store.provenance_for(a["candidate_id"]) or {}
            pb = store.provenance_for(b["candidate_id"]) or {}
            if pa.get("source") and pa.get("source") == pb.get("source"):
                bonus += 0.02
                context.append("same-source")
            total = round(min(1.0, base + bonus), 3)
            if total < threshold:
                continue
            pairs.append({
                "kind": a["kind"], "a": a["label"], "b": b["label"],
                "score": total, "base": base,
                "canonical": canonical(a["label"]),
                "context": context,
                "assessment": ("same-canonical" if canonical(a["label"]) == canonical(b["label"])
                               else "related" if total < 0.9 else "probable-match"),
            })
    pairs.sort(key=lambda p: (-p["score"], p["a"], p["b"]))
    return pairs[:limit]


def write_report(pairs: list[dict], out_dir: str | Path, threshold: float) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "similarity.json").write_text(json.dumps(
        {"threshold": threshold, "pairs": pairs}, indent=2), encoding="utf-8")
    lines = [
        "# Identifier variants", "",
        f"Threshold {threshold}. These are proposals for review; nothing was merged.", "",
        "Canonicalization expands common abbreviations (`cust`→customer, `nm`→name) "
        "and context rewards same-table, FK-related, and same-source pairs.", "",
        "| Kind | A | B | Score | Canonical | Context | Assessment |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in pairs:
        lines.append(f"| {p['kind']} | {p['a']} | {p['b']} | {p['score']} | "
                     f"{p['canonical']} | {', '.join(p['context']) or '—'} | "
                     f"{p['assessment']} |")
    if not pairs:
        lines.append("| — | No pairs above threshold | | | | | |")
    path = out / "similarity.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
