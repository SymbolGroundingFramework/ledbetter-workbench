"""External vocabulary / code-system anchoring (industry-neutral).

Every industry anchors meaning in standard code systems: medical (ICD-10, CPT),
finance (GL codes, ISO 20022), supply chain (HS, GS1), retail (UPC). This module
lets a user register any code system and anchor a column to it, so a column of
strings becomes a reference into a governed vocabulary.

The mechanism is industry-neutral; the code sets are user-supplied.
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


def _ensure(store: Store) -> None:
    store.conn.execute(
        """CREATE TABLE IF NOT EXISTS code_system (
               system_id TEXT PRIMARY KEY,
               name TEXT NOT NULL UNIQUE,
               version TEXT NOT NULL DEFAULT '',
               source TEXT NOT NULL DEFAULT '',
               created_at TEXT NOT NULL)""")
    store.conn.execute(
        """CREATE TABLE IF NOT EXISTS code_value (
               system_id TEXT NOT NULL,
               code TEXT NOT NULL,
               label TEXT NOT NULL DEFAULT '',
               PRIMARY KEY (system_id, code))""")
    store.conn.execute(
        """CREATE TABLE IF NOT EXISTS code_anchor (
               anchor_id TEXT PRIMARY KEY,
               system_id TEXT NOT NULL,
               table_name TEXT NOT NULL,
               column_name TEXT NOT NULL,
               created_at TEXT NOT NULL)""")
    store.conn.commit()


def register_system(store: Store, name: str, version: str = "",
                    source: str = "") -> str:
    _ensure(store)
    system_id = uid("code-system", name)
    store.conn.execute(
        "INSERT OR IGNORE INTO code_system (system_id, name, version, source, created_at)"
        " VALUES (?,?,?,?,?)",
        (system_id, name, version, source, _now()))
    store.conn.commit()
    return system_id


def load_values(store: Store, system_id: str, csv_path: str | Path,
                code_col: str = "code", label_col: str = "label") -> int:
    """Load code values from a CSV with code/label columns."""
    _ensure(store)
    created = 0
    with Path(csv_path).open(newline="", encoding="utf-8", errors="replace") as fh:
        for row in csv.DictReader(fh):
            code = (row.get(code_col) or "").strip()
            if not code:
                continue
            before = store.conn.total_changes
            store.conn.execute(
                "INSERT OR IGNORE INTO code_value (system_id, code, label)"
                " VALUES (?,?,?)",
                (system_id, code, (row.get(label_col) or "").strip()))
            if store.conn.total_changes > before:
                created += 1
    store.conn.commit()
    return created


def anchor_column(store: Store, system_id: str, table: str, column: str) -> str:
    """Declare that a column's values belong to a code system."""
    _ensure(store)
    anchor_id = uid("code-anchor", system_id, table, column)
    store.conn.execute(
        "INSERT OR IGNORE INTO code_anchor (anchor_id, system_id, table_name,"
        " column_name, created_at) VALUES (?,?,?,?,?)",
        (anchor_id, system_id, table, column, _now()))
    store.conn.commit()
    return anchor_id


def systems(store: Store) -> list[dict]:
    _ensure(store)
    out = []
    for row in store.conn.execute(
            """SELECT cs.system_id, cs.name, cs.version,
                      (SELECT COUNT(*) FROM code_value cv
                        WHERE cv.system_id = cs.system_id) AS value_count,
                      (SELECT COUNT(*) FROM code_anchor ca
                        WHERE ca.system_id = cs.system_id) AS anchor_count
               FROM code_system cs ORDER BY cs.name"""):
        out.append(dict(row))
    return out


def anchors(store: Store) -> list[dict]:
    _ensure(store)
    return [dict(r) for r in store.conn.execute(
        """SELECT ca.table_name, ca.column_name, cs.name AS system
           FROM code_anchor ca JOIN code_system cs USING (system_id)
           ORDER BY ca.table_name""")]


def lookup(store: Store, system_id: str, code: str) -> dict | None:
    _ensure(store)
    row = store.conn.execute(
        "SELECT code, label FROM code_value WHERE system_id=? AND code=?",
        (system_id, code)).fetchone()
    return dict(row) if row else None
