"""Scope-aware search across the register.

A workbench with dozens of pages needs one place to ask "where is this term?"
Filters are first-class: a search can be limited to one business unit or one
domain, which is the difference between a demo and a tool.
"""
from __future__ import annotations

from .store import Store

LIMIT = 20


def _like(query: str) -> str:
    return f"%{query}%"


def search(store: Store, query: str, unit: str = "", domain: str = "",
           limit: int = LIMIT) -> dict:
    query = (query or "").strip()
    if not query:
        return {"query": "", "units": [], "domains": [], "groups": []}
    like = _like(query)
    unit_clause = " AND system = ?" if unit else ""
    domain_clause = " AND department = ?" if domain else ""
    filters = [value for value in (unit, domain) if value]

    groups: list[dict] = []

    rows = store.conn.execute(
        f"""SELECT candidate_id, kind, label, system, department
            FROM type_candidate
            WHERE (label LIKE ? OR definition LIKE ?){unit_clause}{domain_clause}
            ORDER BY kind, label LIMIT ?""",
        (like, like, *filters, limit)).fetchall()
    if rows:
        groups.append({"name": "Candidates", "results": [
            {"label": row["label"], "detail": row["kind"],
             "scope": " / ".join(p for p in (row["system"], row["department"]) if p),
             "href": f"/candidates?q={query}"} for row in rows]})

    rows = store.conn.execute(
        f"""SELECT d.term, d.definition, s.system, s.department
            FROM definition_claim d
            JOIN artifact_span sp ON sp.span_id = d.span_id
            JOIN source s ON s.source_id = sp.source_id
            WHERE (d.term LIKE ? OR d.definition LIKE ?){unit_clause}{domain_clause}
            ORDER BY d.term LIMIT ?""",
        (like, like, *filters, limit)).fetchall()
    if rows:
        groups.append({"name": "Definitions", "results": [
            {"label": row["term"], "detail": (row["definition"] or "")[:140],
             "scope": " / ".join(p for p in (row["system"], row["department"]) if p),
             "href": f"/candidates?q={query}"} for row in rows]})

    rows = store.conn.execute(
        f"""SELECT display_name, system, department, kind
            FROM source
            WHERE display_name LIKE ?{unit_clause}{domain_clause}
            ORDER BY display_name LIMIT ?""",
        (like, *filters, limit)).fetchall()
    if rows:
        groups.append({"name": "Sources", "results": [
            {"label": row["display_name"], "detail": row["kind"],
             "scope": " / ".join(p for p in (row["system"], row["department"]) if p),
             "href": "/sources"} for row in rows]})

    rows = store.conn.execute(
        f"""SELECT term_a, term_b, relation, status, file_a
            FROM reconcile_proposal
            WHERE (term_a LIKE ? OR term_b LIKE ?)
            ORDER BY term_a LIMIT ?""", (like, like, limit)).fetchall()
    if rows:
        groups.append({"name": "Reconciliation", "results": [
            {"label": f"{row['term_a']} ↔ {row['term_b']}",
             "detail": f"{row['relation']} · {row['status']}",
             "scope": row["file_a"] or "", "href": "/reconciliation"}
            for row in rows]})

    rows = store.conn.execute(
        f"""SELECT a_table, b_table, relationship, status, a_unit, b_unit
            FROM table_match
            WHERE (a_table LIKE ? OR b_table LIKE ? or department LIKE ?)
            ORDER BY a_table LIMIT ?""", (like, like, like, limit)).fetchall()
    if rows:
        groups.append({"name": "Table alignment", "results": [
            {"label": f"{row['a_table']} ↔ {row['b_table']}",
             "detail": f"{row['relationship']} · {row['status']}",
             "scope": f"{row['a_unit']} / {row['b_unit']}", "href": "/table-alignment"}
            for row in rows]})

    units = [row[0] for row in store.conn.execute(
        """SELECT DISTINCT system FROM source
           WHERE TRIM(COALESCE(system,'')) <> '' ORDER BY system""")]
    domains = [row[0] for row in store.conn.execute(
        """SELECT DISTINCT department FROM source
           WHERE TRIM(COALESCE(department,'')) <> '' ORDER BY department""")]
    return {"query": query, "unit": unit, "domain": domain,
            "units": units, "domains": domains, "groups": groups}
