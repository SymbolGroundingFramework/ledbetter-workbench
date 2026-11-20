"""Relationships and rules, in two layers that must not be conflated.

Layer 2 — structural evidence: foreign keys, checks, enums, keys, nullability.
  These are storage constraints. An FK is NOT an ontology relationship; it is a
  clue. A CHECK is NOT a business rule; it is a fragment.

Layer 3 — semantic candidates: named, directional predicates (verb phrases) and
  business-rule statements, INFERRED from the structural evidence and presented
  for review. The FK stays visible as the proof.

Nothing here is a merge; every candidate names its evidence.
"""
from __future__ import annotations

import re
from collections import defaultdict

from .store import Store

_ID_COL = re.compile(r"(?:^|_)(id|key|code|num|no)$", re.I)

# Light verb-phrase inference from a table/column name. Deterministic and
# humble: it proposes a reading, it does not assert one.
_VERBS = (
    ("order", "placedBy"), ("invoice", "billedTo"), ("payment", "settles"),
    ("shipment", "shipsTo"), ("line", "partOf"), ("item", "partOf"),
    ("employee", "worksIn"), ("manager", "manages"), ("report", "reportsTo"),
    ("ticket", "raisedBy"), ("contact", "contactFor"), ("address", "addressOf"),
)


def _tables(store: Store) -> dict[str, dict]:
    from .parsers import parse_ddl
    from pathlib import Path
    out: dict[str, dict] = {}
    for row in store.conn.execute(
            """SELECT DISTINCT s.uri, st.table_name, st.system, st.department
               FROM source_table st JOIN source s USING (source_id)"""):
        try:
            tables, _ = parse_ddl(
                Path(row["uri"]).read_text(encoding="utf-8", errors="replace"),
                Path(row["uri"]).name)
        except Exception:  # noqa: BLE001
            continue
        for t in tables:
            if t.name == row["table_name"]:
                out[t.name] = {
                    "name": t.name, "system": row["system"],
                    "department": row["department"], "pk": list(t.pk),
                    "columns": [vars(c) for c in t.columns],
                    "checks": list(t.checks),
                }
    return out


def _verb(subject: str, obj: str) -> str:
    low = subject.lower()
    for key, verb in _VERBS:
        if key in low:
            return verb
    return "references"


def structure(store: Store) -> dict:
    """Layer 2: the structural evidence, plainly labelled as such."""
    tables = _tables(store)
    fks, inbound, outbound = [], defaultdict(int), defaultdict(int)
    for name, t in tables.items():
        for col in t["columns"]:
            if col.get("fk_table"):
                fks.append({
                    "from_table": name, "from_column": col["name"],
                    "to_table": col["fk_table"], "to_column": col["fk_column"] or "",
                    "scope": f"{t['system']} / {t['department']}",
                })
                inbound[col["fk_table"]] += 1
                outbound[name] += 1
    hubs = sorted(inbound.items(), key=lambda kv: -kv[1])[:8]
    orphans = sorted(n for n in tables if inbound[n] == 0 and outbound[n] == 0)
    return {"fks": fks, "hubs": hubs, "orphans": orphans, "tables": len(tables)}


def infer_relationships(store: Store) -> list[dict]:
    """Layer 3: named candidate predicates, each citing its FK evidence."""
    tables = _tables(store)
    out = []
    for name, t in tables.items():
        for col in t["columns"]:
            if col.get("fk_table"):
                subj, obj = name, col["fk_table"]
                out.append({
                    "subject": subj, "predicate": _verb(subj, obj), "object": obj,
                    "evidence": f"FK {name}.{col['name']} -> "
                                f"{col['fk_table']}.{col['fk_column'] or ''}",
                    "scope": f"{t['system']} / {t['department']}",
                    "status": "candidate",
                })
    # Undeclared references -> weaker candidates.
    pk_by_table = {n: (t["pk"][0] if t["pk"] else "") for n, t in tables.items()}
    for name, t in tables.items():
        declared = {c.get("fk_table") for c in t["columns"] if c.get("fk_table")}
        for col in t["columns"]:
            cname = col["name"].lower()
            if col.get("fk_table") or col.get("pk") or not _ID_COL.search(cname):
                continue
            for other, pkcol in pk_by_table.items():
                if other == name or not pkcol:
                    continue
                base = cname[:-3] if cname.endswith("_id") else cname
                if base and base in other.lower() and other not in declared:
                    out.append({
                        "subject": name, "predicate": _verb(name, other),
                        "object": other,
                        "evidence": f"column {name}.{col['name']} (no FK declared)",
                        "scope": f"{t['system']} / {t['department']}",
                        "status": "weak candidate",
                    })
                    break
    return out


def rules(store: Store) -> dict:
    """Layer 2 constraints, plus Layer 3 candidate business rules."""
    tables = _tables(store)
    enums, checks, integrity, gaps = [], [], [], []
    enum_by_col: dict[str, dict[str, list]] = defaultdict(dict)
    for name, t in tables.items():
        for col in t["columns"]:
            scope = f"{t['system']} / {t['department']}"
            if col.get("enum_values"):
                enums.append({"table": name, "column": col["name"],
                              "values": col["enum_values"], "scope": scope})
                enum_by_col[col["name"].lower()][name] = col["enum_values"]
            for expr, _line in col.get("checks", []):
                if " IN " not in expr.upper():
                    checks.append({"table": name, "column": col["name"],
                                   "expression": expr, "scope": scope})
            if col.get("pk"):
                integrity.append({"table": name, "column": col["name"],
                                  "rule": "primary key", "scope": scope})
            elif not col.get("nullable", True):
                integrity.append({"table": name, "column": col["name"],
                                  "rule": "not null", "scope": scope})
            if col.get("unique"):
                integrity.append({"table": name, "column": col["name"],
                                  "rule": "unique", "scope": scope})

    conflicts = []
    for col, per_table in enum_by_col.items():
        if len(per_table) < 2:
            continue
        if len({tuple(sorted(v)) for v in per_table.values()}) > 1:
            conflicts.append({"column": col, "definitions": dict(per_table)})

    for name, t in tables.items():
        for col in t["columns"]:
            cname = col["name"].lower()
            if any(k in cname for k in ("status", "state", "type", "code")) \
                    and not col.get("enum_values") and not col.get("checks"):
                gaps.append({"table": name, "column": col["name"],
                             "issue": "no allowed values or check constraint",
                             "scope": f"{t['system']} / {t['department']}"})

    # Layer 3: candidate business rules phrased as statements.
    candidate_rules = []
    for e in enums:
        candidate_rules.append({
            "statement": f"A {e['table']} {e['column']} must be one of: "
                         f"{', '.join(e['values'])}.",
            "kind": "allowed values", "evidence": f"CHECK on {e['table']}.{e['column']}",
            "scope": e["scope"]})
    for c in checks:
        candidate_rules.append({
            "statement": f"For every {c['table']}, {c['expression']}.",
            "kind": "invariant", "evidence": f"CHECK on {c['table']}.{c['column']}",
            "scope": c["scope"]})
    for i in integrity:
        if i["rule"] == "not null":
            candidate_rules.append({
                "statement": f"Every {i['table']} must have a {i['column']}.",
                "kind": "required", "evidence": f"NOT NULL on {i['table']}.{i['column']}",
                "scope": i["scope"]})

    return {"enums": enums, "checks": checks, "integrity": integrity,
            "conflicts": conflicts, "gaps": gaps,
            "candidate_rules": candidate_rules}
