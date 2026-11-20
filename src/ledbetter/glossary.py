"""Baseline glossary import/reconciliation (P1).

An enterprise already has a glossary.  The workbench reports matched,
conflicting, new, and missing terms; it never merges.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from .conflicts import detect, normalize, term_key
from .ingest import sha256
from .model import Definition
from .store import Store, now



def _pick(header: list[str], *cues: str) -> str | None:
    for name in header:
        low = name.lower()
        if any(cue in low for cue in cues):
            return name
    return None


def read_glossary(path: str | Path) -> list[dict]:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        try:
            import openpyxl
        except ImportError as exc:  # pragma: no cover - environment-specific
            raise RuntimeError("openpyxl is required to read XLSX glossaries") from exc
        sheet = openpyxl.load_workbook(p, read_only=True, data_only=True).active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []
        header = [str(h or "").strip() for h in rows[0]]
        return _rows_to_dicts(header, [[c for c in row] for row in rows[1:]])

    with p.open(encoding="utf-8-sig", errors="replace", newline="") as fh:
        sample = fh.read(4096)
        fh.seek(0)
        delimiter = "\t" if p.suffix.lower() == ".tsv" else (
            csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter if sample else ",")
        reader = csv.DictReader(fh, delimiter=delimiter)
        header = reader.fieldnames or []
        return _rows_to_dicts(header, list(reader))


def _rows_to_dicts(header: list[str], rows) -> list[dict]:
    term_col = _pick(header, "term", "name", "concept")
    def_col = _pick(header, "definition", "description", "gloss")
    owner_col = _pick(header, "owner", "steward", "holder")
    if not term_col:
        raise ValueError("glossary has no term/name column")
    out = []
    for row in rows:
        if isinstance(row, dict):
            term, definition = row.get(term_col, ""), row.get(def_col or "", "")
            owner = row.get(owner_col or "", "")
        else:
            idx = {name: i for i, name in enumerate(header)}
            term = row[idx[term_col]] if idx[term_col] < len(row) else ""
            definition = row[idx[def_col]] if def_col and idx[def_col] < len(row) else ""
            owner = row[idx[owner_col]] if owner_col and idx[owner_col] < len(row) else ""
        if term:
            out.append({"term": str(term).strip(),
                        "definition": str(definition or "").strip(),
                        "owner": str(owner or "").strip()})
    return out


def reconcile(store: Store, rows: list[dict]) -> dict:
    claims = store.definition_claims()
    by_term: dict[str, list] = {}
    for claim in claims:
        by_term.setdefault(term_key(claim["term"]), []).append(claim)

    # A glossary may define the same term twice.  That is a conflict in the
    # baseline itself, not a last-row-wins overwrite.
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(term_key(row["term"]), []).append(row)

    matched, conflicting, new = [], [], []
    for key, items in groups.items():
        variants = []
        seen_defs = set()
        for row in items:
            norm = normalize(row["definition"])
            if norm not in seen_defs:
                seen_defs.add(norm)
                variants.append(row)
        if len(variants) > 1:
            conflicting.append({
                "term": items[0]["term"], "definition": items[0]["definition"],
                "variants": variants,
                "register": [c["definition"] for c in by_term.get(key, [])],
                "holders": [c["holder"] for c in by_term.get(key, [])]})
            continue

        row = variants[0]
        existing = by_term.get(key)
        if not existing:
            new.append(row)
        elif any(normalize(c["definition"]) == normalize(row["definition"])
                 for c in existing):
            matched.append(row)
        else:
            conflicting.append({**row, "variants": [row],
                                "register": [c["definition"] for c in existing],
                                "holders": [c["holder"] for c in existing]})

    missing = []
    for key, items in by_term.items():
        if key not in groups:
            missing.append({"term": items[0]["term"], "holder": items[0]["holder"]})
    return {"matched": matched, "conflicting": conflicting,
            "new": new, "missing": missing}


def _glossary_source(store: Store, path: Path) -> str:
    uri = str(path.resolve())
    row = store.conn.execute(
        "SELECT source_id FROM source WHERE uri=? AND status<>'stale'",
        (uri,)).fetchone()
    if row:
        return row["source_id"]
    return store.add_source(
        kind="glossary", uri=uri, display_name=path.name,
        sha256=sha256(path), byte_size=path.stat().st_size, captured_at=now())


def import_rows(store: Store, rows: list[dict], path: str | Path) -> dict:
    """Import glossary definitions as claims with provenance; never merge.

    A matched definition is left alone.  A new or conflicting term becomes a
    definition claim held by the glossary owner, cited to the row it came from.
    Conflict detection then runs, so disagreement is visible, not overwritten.
    """
    p = Path(path)
    source_id = _glossary_source(store, p)
    by_term: dict[str, list] = {}
    for claim in store.definition_claims():
        by_term.setdefault(term_key(claim["term"]), []).append(claim)

    new_terms, conflicting, matched = [], [], []
    for i, row in enumerate(rows, start=1):
        term = (row.get("term") or "").strip()
        definition = (row.get("definition") or "").strip()
        if not term or len(definition) < 8:
            continue
        prior = by_term.get(term_key(term), [])
        if any(normalize(c["definition"]) == normalize(definition) for c in prior):
            matched.append(term)
            continue
        # Reuse the register's spelling when the term already exists, so a
        # glossary import does not manufacture a case-variant duplicate.
        canonical = prior[0]["term"] if prior else term
        rec = Definition(
            term=canonical, definition=definition,
            holder=(row.get("owner") or "glossary import").strip(),
            line=i, source_label=p.name, extractor="glossary",
            selector_kind="cell", selector=f"row {i + 1}")
        store.add_definition(rec, source_id, quoted=f"{term}: {definition}")
        if prior:
            conflicting.append(term)
        else:
            new_terms.append(term)
        by_term.setdefault(term_key(term), []).append(
            {"term": term, "definition": definition})

    created = detect(store)
    return {"source_id": source_id, "new": new_terms,
            "conflicting": conflicting, "matched": matched,
            "disagreements_created": created}


def report(result: dict, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Glossary reconciliation", "",
             f"Matched {len(result['matched'])} · conflicting {len(result['conflicting'])} · "
             f"new {len(result['new'])} · missing {len(result['missing'])}", ""]
    lines += ["## Matched", ""]
    lines += [f"- **{r['term']}**" for r in result["matched"]] or ["None."]
    lines += ["", "## Conflicting", ""]
    for r in result["conflicting"]:
        variants = r.get("variants") or []
        if len(variants) > 1:
            lines.append(f"- **{r['term']}** — glossary defines it "
                         f"{len(variants)} ways:")
            for variant in variants:
                lines.append(f"  - glossary ({variant.get('owner') or 'unowned'}): "
                             f"{variant['definition']}")
        else:
            lines.append(f"- **{r['term']}** — glossary: {r['definition']}")
        for definition, holder in zip(r["register"], r["holders"]):
            lines.append(f"  - register ({holder}): {definition}")
    if not result["conflicting"]:
        lines.append("None.")
    lines += ["", "## New in glossary (not in register)", ""]
    lines += [f"- **{r['term']}** — {r['definition']}" for r in result["new"]] or ["None."]
    lines += ["", "## Missing from glossary (in register only)", ""]
    lines += [f"- **{r['term']}** — {r['holder']}" for r in result["missing"]] or ["None."]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p
