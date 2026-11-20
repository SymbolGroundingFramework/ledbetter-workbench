"""Instances (ABox): the individuals an ontology is about.

Types come from concepts; instances come from observed data — sample CSVs and
tablular sources. An instance is never a definition; it is one observed member of
a concept, with a link back to the row it came from.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime, timezone
from pathlib import Path

from .store import Store, uid


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "x"


def _ensure_tables(store: Store) -> None:
    # Tables are created at store init; this is a harmless safety call.
    store.conn.execute(
        """CREATE TABLE IF NOT EXISTS instance (
               instance_id TEXT PRIMARY KEY,
               concept TEXT NOT NULL,
               label TEXT NOT NULL,
               source TEXT NOT NULL DEFAULT '',
               row_ref TEXT NOT NULL DEFAULT '',
               created_at TEXT NOT NULL)""")
    store.conn.commit()


_ID_KEYS = ("id", "cust_id", "customer_id", "order_id", "employee_id", "emp_id",
            "invoice_id", "product_id", "supplier_id")
_LABEL_KEYS = ("name", "cust_nm", "customer_name", "client_name", "label",
               "title", "cust_name")


def _concept_for(filename: str) -> str:
    base = Path(filename).stem.lower()
    for suffix in ("_sample", "_export", "_data"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    return base


def _label_of(row: dict) -> str:
    lowered = {k.lower(): v for k, v in row.items()}
    for key in _LABEL_KEYS:
        if lowered.get(key):
            return lowered[key]
    for key in _ID_KEYS:
        if lowered.get(key):
            return f"{lowered[key]}"
    return next(iter(row.values()), "")


def populate_from_csv(store: Store, source_row: dict, max_rows: int = 200) -> int:
    """Turn a CSV source into instances of a concept named for the file."""
    _ensure_tables(store)
    uri = source_row["uri"]
    concept = _concept_for(source_row["display_name"])
    created = 0
    try:
        with Path(uri).open(newline="", encoding="utf-8", errors="replace") as fh:
            reader = csv.DictReader(fh)
            for index, row in enumerate(reader):
                if index >= max_rows:
                    break
                label = _label_of(row)
                if not label:
                    continue
                instance_id = uid("instance", concept, source_row["display_name"],
                                  str(index))
                before = store.conn.total_changes
                store.conn.execute(
                    """INSERT OR IGNORE INTO instance
                       (instance_id, concept, label, source, row_ref, created_at)
                       VALUES (?,?,?,?,?,?)""",
                    (instance_id, concept, label, source_row["display_name"],
                     str(index), _now()))
                if store.conn.total_changes > before:
                    created += 1
    except (OSError, csv.Error):
        return created
    store.conn.commit()
    return created


def populate(store: Store, max_sources: int = 12) -> dict:
    """Populate instances from every CSV sample source. Returns stats."""
    rows = store.conn.execute(
        """SELECT source_id, display_name, uri FROM source
           WHERE display_name LIKE '%.csv'
             AND (display_name LIKE '%sample%' OR display_name LIKE '%export%'
                  OR display_name LIKE '%data%')
           ORDER BY display_name LIMIT ?""", (max_sources,)).fetchall()
    total = 0
    files = 0
    for row in rows:
        n = populate_from_csv(store, dict(row))
        if n:
            files += 1
            total += n
    return {"files": files, "instances": total}


def instances(store: Store, concept: str = "",
              limit: int | None = 500) -> list[dict]:
    """Instances, newest ordering by concept and label.

    `limit=None` returns the whole ABox: an export must never silently truncate
    the graph to the first page the UI shows.
    """
    sql = "SELECT * FROM instance"
    params: list = []
    if concept:
        sql += " WHERE concept=?"
        params.append(concept)
    sql += " ORDER BY concept, label"
    if limit is not None:
        sql += " LIMIT ?"
        params.append(int(limit))
    return [dict(r) for r in store.conn.execute(sql, params)]


def concepts_with_counts(store: Store) -> list[dict]:
    return [dict(r) for r in store.conn.execute(
        """SELECT concept, COUNT(*) AS n FROM instance
           GROUP BY concept ORDER BY concept""")]


def count(store: Store) -> int:
    return store.conn.execute("SELECT COUNT(*) FROM instance").fetchone()[0]


_ID_SUFFIXES = ("_id", "_key", "_num", "_no")


def _base_key(column: str) -> str:
    low = column.lower()
    for suffix in _ID_SUFFIXES:
        if low.endswith(suffix):
            return low[: -len(suffix)]
    return low


def link_instances(store: Store, max_edges: int = 5000) -> dict:
    """Link populated instances to the instances their id columns reference.

    Only rows that actually exist as instances can be endpoints: recomputing an
    id from a file name is not proof that the instance was materialized. Edges
    are derived data, so they are rebuilt rather than appended to.
    """
    import csv
    _ensure_tables(store)
    store.conn.execute("DELETE FROM instance_edge")
    store.conn.commit()

    existing: dict[tuple[str, str], str] = {}
    concept_of: dict[str, str] = {}
    for row in store.conn.execute(
            "SELECT instance_id, concept, source, row_ref FROM instance"):
        existing[(row["source"], str(row["row_ref"]))] = row["instance_id"]
        concept_of[row["instance_id"]] = row["concept"]

    sources = store.conn.execute(
        """SELECT display_name, uri FROM source
           WHERE display_name LIKE '%.csv' ORDER BY display_name""").fetchall()

    # primary key value -> instance id, per concept, for materialized rows only
    pk_maps: dict[str, dict[str, str]] = {}
    for src in sources:
        concept = _concept_for(src["display_name"])
        try:
            with Path(src["uri"]).open(newline="", encoding="utf-8",
                                       errors="replace") as fh:
                for index, row in enumerate(csv.DictReader(fh)):
                    instance_id = existing.get((src["display_name"], str(index)))
                    if instance_id is None:
                        continue
                    lowered = {k.lower(): v for k, v in row.items()}
                    # The key column is not always named after the concept:
                    # samples/customer_sample.csv uses cust_id.
                    pk_column = f"{concept}_id"
                    if pk_column not in lowered:
                        pk_column = "id" if "id" in lowered else next(
                            (name for name in lowered if name.endswith("_id")),
                            next(iter(lowered), ""))
                    pk = lowered.get(pk_column)
                    if pk:
                        pk_maps.setdefault(concept, {})[str(pk)] = instance_id
                        alias = _base_key(pk_column)
                        if alias and alias != concept:
                            pk_maps.setdefault(alias, {})[str(pk)] = instance_id
        except (OSError, csv.Error):
            continue

    created = 0
    for src in sources:
        if created >= max_edges:
            break
        concept = _concept_for(src["display_name"])
        try:
            with Path(src["uri"]).open(newline="", encoding="utf-8",
                                       errors="replace") as fh:
                for index, row in enumerate(csv.DictReader(fh)):
                    subject = existing.get((src["display_name"], str(index)))
                    if subject is None:
                        continue
                    for field, value in row.items():
                        key = _base_key(field.lower())
                        if key == concept:
                            continue
                        target = pk_maps.get(key, {}).get(str(value))
                        if target is None or target == subject:
                            continue
                        before = store.conn.total_changes
                        store.conn.execute(
                            """INSERT OR IGNORE INTO instance_edge
                               (edge_id, subject_id, predicate, object_id,
                                evidence, created_at)
                               VALUES (?,?,?,?,?,?)""",
                            (uid("edge", subject, key, target), subject, key,
                             target,
                             f"{src['display_name']}:{field}={value}", _now()))
                        if store.conn.total_changes > before:
                            created += 1
                            if created >= max_edges:
                                break
                    if created >= max_edges:
                        break
        except (OSError, csv.Error):
            continue
    store.conn.commit()
    return {"edges": created, "instances": len(existing)}

def edges(store: Store, limit: int = 500) -> list[dict]:
    return [dict(r) for r in store.conn.execute(
        """SELECT e.subject_id, e.predicate, e.object_id, e.evidence,
                  si.label AS subject_label, oi.label AS object_label,
                  si.concept AS subject_concept, oi.concept AS object_concept
           FROM instance_edge e
           JOIN instance si ON si.instance_id = e.subject_id
           JOIN instance oi ON oi.instance_id = e.object_id
           ORDER BY e.predicate, si.label LIMIT ?""", (limit,))]


def edge_count(store: Store) -> int:
    return store.conn.execute("SELECT COUNT(*) FROM instance_edge").fetchone()[0]
