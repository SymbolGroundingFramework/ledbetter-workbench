"""UMS seam: emit a descriptor + candidates the SGF tabular lane can consume.

This is the handshake, owned entirely by Ledbetter. With UMS, the existing
t01..t05 loader reads these files. Without UMS, they are plain export files and
the workbench is fully useful alone. No code in UMS, no UMS code here.

Contract follows TABULAR_PIPELINE_SPEC §5.2: source/connection/snapshot/tables
with grain, participants (role/from/target), predicate (human-stated verb),
entity_class from the declared five, lineage.row_key. No credentials, ever.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

from . import instances as inst
from .ontology import predicates as accepted_predicates
from .store import Store

ROLES = ("AGENT", "PATIENT", "THEME", "EXPERIENCER", "RECIPIENT", "BENEFICIARY",
         "TIME", "LOCATION", "SOURCE", "DESTINATION", "MANNER", "INSTRUMENT",
         "CAUSE", "REASON", "ATTRIBUTE")
ENTITY_CLASSES = ("parties", "accounts", "agreements", "events", "statuses")

_AGENT_HINT = ("customer", "client", "employee", "emp", "user", "owner", "agent",
               "supplier", "vendor", "person", "by")
_PATIENT_HINT = ("product", "item", "part", "asset", "document", "ticket")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_") or "x"


def _entity_class(role: str) -> str:
    return {"entity": "parties", "event": "events"}.get(role, "events")


def _participant_role(column: str) -> str:
    low = column.lower()
    for hint in _AGENT_HINT:
        if hint in low:
            return "AGENT"
    for hint in _PATIENT_HINT:
        if hint in low:
            return "PATIENT"
    return "THEME"


def _is_measure(column: str) -> bool:
    low = column.lower()
    return any(k in low for k in ("qty", "quantity", "amount", "price", "cost",
                                  "total", "hours", "rate", "count"))


def _attribute_predicate(column: str) -> str:
    low = column.lower()
    if low.endswith(("_dt", "_date")) or low in ("created", "updated"):
        return "recorded_at"
    if "status" in low or low.endswith("_cd"):
        return "has_status"
    if "name" in low or low.endswith("_nm"):
        return "named"
    if low.startswith(("is_", "has_")) or low.endswith("_settled"):
        return "has_flag"
    if _is_measure(column):
        return "measures"
    if "email" in low or "contact" in low:
        return "reachable_at"
    return "describes"


def _predicate_for(store: Store, table: str) -> str:
    for p in accepted_predicates(store, "accepted"):
        if p["subject"].lower() == table.lower():
            return p["label"]
    return "references"


def _csv_header_for(uri: str, table_name: str) -> list[str]:
    """The header of a sibling CSV named for the table, if one exists."""
    path = Path(uri).parent / f"{table_name}.csv"
    if not path.exists():
        return []
    try:
        with path.open(newline="", encoding="utf-8", errors="replace") as fh:
            return next(csv.reader(fh), [])
    except (OSError, csv.Error, StopIteration):
        return []


def describe_source(store: Store, source_id: str, system: str = "") -> dict:
    """Build a UMS descriptor for one DDL source's tables.

    Column order follows the CSV header when a sibling CSV exists (the loader's
    exact-match guard), else the DDL declaration order.
    """
    import json
    from .relrules import _tables as rel_tables
    all_tables = rel_tables(store)
    # Table names present in THIS descriptor (for resolvable references).
    descriptor_tables = {r["table_name"].lower() for r in store.conn.execute(
        "SELECT table_name FROM source_table WHERE source_id=?", (source_id,))}
    tables = []
    for row in store.conn.execute(
            """SELECT st.table_name, st.system, st.department, st.column_count,
                      st.pk_json, st.comment, s.uri
               FROM source_table st JOIN source s USING (source_id)
               WHERE st.source_id=?""", (source_id,)):
        pk = json.loads(row["pk_json"] or "[]")
        structure = all_tables.get(row["table_name"]) or {"columns": []}
        ddl_columns = [c["name"] for c in structure["columns"]]
        grain = [c for c in ddl_columns if c in pk] or list(pk) or \
            [f"{row['table_name']}_id"]

        csv_header = _csv_header_for(row["uri"], row["table_name"])
        ordered = csv_header or ddl_columns

        fk_by_col = {c["name"]: c for c in structure["columns"]
                     if c.get("fk_table")}
        has_fk = bool(fk_by_col)
        participants = []
        for col in ordered:
            if col in grain:
                continue
            fk = fk_by_col.get(col)
            if fk:
                target_table = all_tables.get(fk["fk_table"], {"columns": []})
                target_is_event = any(c.get("fk_table")
                                      for c in target_table["columns"])
                participants.append({
                    "role": "AGENT" if target_is_event else _participant_role(col),
                    "from": col,
                    "target": "synapse" if target_is_event else "entity",
                })
            elif (col.lower().endswith("_id") and has_fk
                    and col.lower()[:-3] in descriptor_tables):
                # An undeclared reference resolvable within this descriptor.
                participants.append({
                    "role": _participant_role(col),
                    "from": col,
                    "target": "entity",
                })
            elif has_fk and _is_measure(col):
                # A measure of an event's assertion is ATTRIBUTE -> literal. On an
                # entity table a numeric column is just an attribute of the thing.
                participants.append({"role": "ATTRIBUTE", "from": col,
                                     "target": "literal"})

        participant_cols = {p["from"] for p in participants}
        attributes = [{"name": c, "predicate": _attribute_predicate(c)}
                      for c in ordered
                      if c not in grain and c not in participant_cols
                      and not (has_fk and _is_measure(c))]

        tables.append({
            "name": row["table_name"],
            "role": "event" if has_fk else "entity",
            "entity_class": _entity_class("event" if has_fk else "entity"),
            "predicate": _predicate_for(store, row["table_name"]),
            "grain": grain,
            "participants": participants,
            "attributes": attributes,
            "timestamp": None,
            "lineage": {"row_key": grain},
            "description": (row["comment"] or "").strip(),
        })
    return {
        "source": {"id": _slug(system or f"source_{source_id[:8]}"),
                   "kind": "oltp", "owner": system or "unknown",
                   "contact": "ledbetter-export"},
        "connection": {"driver": "csv", "dsn": "./"},
        "snapshot": {"strategy": "full"},
        "tables": tables,
    }


def write_descriptor(store: Store, source_id: str, out: Path,
                     system: str = "") -> Path:
    out.mkdir(parents=True, exist_ok=True)
    descriptor = describe_source(store, source_id, system)
    path = out / f"{descriptor['source']['id']}.yaml"
    path.write_text(yaml.safe_dump(descriptor, sort_keys=False), encoding="utf-8")
    return path


def write_candidates(store: Store, out: Path) -> Path:
    """Emit instance rows as UMS-style candidates (JSONL), one per instance."""
    out.mkdir(parents=True, exist_ok=True)
    path = out / "candidates.jsonl"
    import json
    lines = []
    for i in inst.instances(store):
        lines.append(json.dumps({
            "kind": "entity",
            "entity_class": "parties",
            "canonical_id": f"private.ledbetter.{_slug(i['concept'])}.{_slug(i['label'])}",
            "canonical_label": i["label"],
            "source_lane": "tabular",
            "source_record": {"file": i["source"], "row": i["row_ref"]},
            "provenance": {"exported_by": "ledbetter", "exported_at": _now()},
        }))
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
