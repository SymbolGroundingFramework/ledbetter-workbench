"""PII scan and redaction.

Scanning reports what is present without printing it. Redaction is applied to
exported text fields only; the original stays in `studio.db`, and the loss
report says that quotes are no longer verbatim.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .store import Store, now

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE = re.compile(
    r"(?<!\d)(?:\+?1[\s.\-]?)?(?:\(\d{3}\)|\d{3})[\s.\-]\d{3}[\s.\-]\d{4}(?!\d)")


def scan_text(text: str) -> dict:
    emails = sorted(set(EMAIL.findall(text or "")))
    phones = sorted(set(PHONE.findall(text or "")))
    return {"email": len(emails), "phone": len(phones),
            "samples": [_mask(e) for e in emails[:3]]}


def _mask(value: str) -> str:
    if "@" in value:
        local, _, domain = value.partition("@")
        return (local[:1] or "?") + "***@" + domain
    return value[:2] + "***" + value[-2:]


def redact(text: str | None) -> str | None:
    if not text:
        return text
    return PHONE.sub("[PHONE]", EMAIL.sub("[EMAIL]", text))


def scan_corpus(store: Store) -> dict:
    rows = []
    totals = {"email": 0, "phone": 0}
    for source in store.sources():
        if source["status"] == "stale":
            continue
        path = Path(source["uri"])
        if not path.exists():
            continue
        try:
            found = {"email": 0, "phone": 0, "samples": []}
            with path.open("r", encoding="utf-8-sig", errors="replace") as fh:
                while True:
                    chunk = fh.read(1 << 20)
                    if not chunk:
                        break
                    part = scan_text(chunk)
                    found["email"] += part["email"]
                    found["phone"] += part["phone"]
                    for sample in part["samples"]:
                        if sample not in found["samples"] and len(found["samples"]) < 3:
                            found["samples"].append(sample)
        except OSError as exc:
            rows.append({"source": source["display_name"], "kind": source["kind"],
                         "email": 0, "phone": 0, "samples": [],
                         "error": str(exc)})
            continue
        rows.append({"source": source["display_name"], "kind": source["kind"],
                     "email": found["email"], "phone": found["phone"],
                     "samples": found["samples"]})
        totals["email"] += found["email"]
        totals["phone"] += found["phone"]
    return {"scanned_at": now(), "sources": rows, "totals": totals}


def write_report(result: dict, out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "pii-report.json").write_text(json.dumps(result, indent=2),
                                         encoding="utf-8")
    lines = [
        "# PII scan",
        "",
        f"Scanned {len(result['sources'])} source(s). "
        f"Email addresses: {result['totals']['email']} · "
        f"phone numbers: {result['totals']['phone']}.",
        "",
        "Only masked samples are printed. The source files are unchanged.",
        "",
        "| Source | Kind | Email | Phone | Examples |",
        "|---|---|---|---|---|",
    ]
    for row in result["sources"]:
        samples = ", ".join(row["samples"]) if row["samples"] else ""
        lines.append(f"| {row['source']} | {row['kind']} | {row['email']} | "
                     f"{row['phone']} | {samples} |")
    lines += ["", "Redaction applies to exported text fields only; the full text "
              "remains in `studio.db` and the loss report says quotes are no "
              "longer verbatim.", ""]
    path = out / "pii-report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
