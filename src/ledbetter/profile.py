"""Tabular data profiling for SQLite sources.

Reads a SQLite database read-only, records per-column null/distinct/min/max and
sample values, derives candidate keys and low-cardinality value sets, and writes
a Markdown/JSON profile. Profile-derived candidates are proposals with a
`table.column` locator and a sample-value quote.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .extract import pascal
from .ingest import sha256
from .model import Candidate
from .store import Store, now


def _quote(values) -> str:
    return ", ".join(str(v) for v in values[:8])


def profile_database(store: Store, db_path: str | Path, out_dir: str | Path,
                     max_values: int = 12) -> dict:
    path = Path(db_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    source_id = store.add_source(
        kind="database", uri=str(path), display_name=f"{path.name} (data profile)",
        sha256=sha256(path), byte_size=path.stat().st_size, captured_at=now())
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    rows = []
    for table in tables:
        count = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
        cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        for col in cols:
            name = col["name"]
            q = f'"{name}"'
            nulls = conn.execute(
                f'SELECT COUNT(*) FROM "{table}" WHERE {q} IS NULL').fetchone()[0]
            distinct = conn.execute(
                f'SELECT COUNT(DISTINCT {q}) FROM "{table}"').fetchone()[0]
            try:
                lo, hi = conn.execute(
                    f'SELECT MIN({q}), MAX({q}) FROM "{table}"').fetchone()
            except sqlite3.Error:
                lo = hi = None
            samples = [r[0] for r in conn.execute(
                f'SELECT {q} FROM "{table}" WHERE {q} IS NOT NULL '
                f'GROUP BY {q} ORDER BY COUNT(*) DESC LIMIT 5')]
            values = []
            if 0 < distinct <= max_values:
                values = [r[0] for r in conn.execute(
                    f'SELECT DISTINCT {q} FROM "{table}" WHERE {q} IS NOT NULL '
                    f'ORDER BY {q} LIMIT ?', (max_values,))]
            candidate_key = bool(count and distinct == count and nulls == 0)
            store.add_profile(
                source_id, table, name, count, nulls, distinct,
                str(lo) if lo is not None else None,
                str(hi) if hi is not None else None,
                json.dumps(samples, default=str),
                candidate_key,
                json.dumps(values, default=str) if values else None)
            rows.append({
                "table": table, "column": name, "rows": count, "nulls": nulls,
                "distinct": distinct, "min": lo, "max": hi,
                "samples": samples, "candidate_key": candidate_key,
                "values": values,
            })
    conn.close()

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "profile.json").write_text(json.dumps(rows, indent=2, default=str),
                                      encoding="utf-8")
    lines = ["# Data profile", "",
             f"Source: `{path.name}` · {len(tables)} tables · {len(rows)} columns", "",
             "| Table | Rows | Columns | Candidate keys |",
             "|---|---:|---:|---|"]
    for table in tables:
        tr = [r for r in rows if r["table"] == table]
        keys = [r["column"] for r in tr if r["candidate_key"]]
        lines.append(f"| {table} | {tr[0]['rows'] if tr else 0} | {len(tr)} | "
                     f"{', '.join(keys) or '—'} |")
    (out / "profile.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"source_id": source_id, "tables": len(tables), "columns": len(rows),
            "rows": sum(r["rows"] for r in rows if r["column"] == rows[0]["column"])
            if rows else 0, "profile": rows}


def add_profile_candidates(store: Store, source_id: str) -> dict:
    """Turn profile findings into constraint/value-set candidates."""
    existing = {r["label"] for r in store.candidates()}
    added = {"keys": 0, "value_sets": 0}
    for row in store.profiles():
        if row["source_id"] != source_id:
            continue
        cls = pascal(row["table_name"])
        if row["candidate_key"]:
            label = f"{cls} data key ({row['column_name']})"
            if label not in existing:
                cand = Candidate(
                    kind="constraint", label=label,
                    anchor=f"{row['table_name']}.{row['column_name']}", line=0,
                    selector_kind="table_column",
                    selector=f"{row['table_name']}.{row['column_name']}",
                    quoted=(f"{row['table_name']}.{row['column_name']}: "
                            f"{row['distinct_count']} distinct / {row['row_count']} rows"),
                    definition="Distinct and non-null in the profiled rows.",
                    extractor="profile", evidence_kind="structural")
                store.add_candidate(cand, source_id)
                existing.add(label)
                added["keys"] += 1
        if row["value_set"]:
            values = json.loads(row["value_set"])
            label = f"{cls}.{row['column_name']} values"
            if label not in existing:
                cand = Candidate(
                    kind="value_set", label=label,
                    anchor=f"{row['table_name']}.{row['column_name']}", line=0,
                    selector_kind="table_column",
                    selector=f"{row['table_name']}.{row['column_name']}",
                    quoted=_quote(values),
                    definition="Observed values: " + _quote(values),
                    extractor="profile", evidence_kind="structural")
                store.add_candidate(cand, source_id)
                existing.add(label)
                added["value_sets"] += 1
    return added
