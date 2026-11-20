"""Pattern review: decide a filtered set, not a row at a time."""
from __future__ import annotations

from .reconcile import decide as decide_proposal
from .store import Store
from .tablematch import decide as decide_table


def _reconcile_ids(store: Store, relation: str, min_confidence: float,
                   max_confidence: float, limit: int) -> list[str]:
    sql = """SELECT proposal_id FROM reconcile_proposal
             WHERE status='proposed' AND confidence >= ? AND confidence <= ?"""
    params: list = [min_confidence, max_confidence]
    if relation:
        sql += " AND relation = ?"
        params.append(relation)
    sql += " ORDER BY confidence DESC LIMIT ?"
    params.append(limit)
    return [row[0] for row in store.conn.execute(sql, params)]


def _table_ids(store: Store, relationship: str, min_confidence: float,
               max_confidence: float, limit: int) -> list[str]:
    sql = """SELECT match_id FROM table_match
             WHERE status='proposed' AND confidence >= ? AND confidence <= ?"""
    params: list = [min_confidence, max_confidence]
    if relationship:
        sql += " AND relationship = ?"
        params.append(relationship)
    sql += " ORDER BY confidence DESC LIMIT ?"
    params.append(limit)
    return [row[0] for row in store.conn.execute(sql, params)]


def preview(store: Store, scope: str = "reconcile", relation: str = "",
            min_confidence: float = 0.9, max_confidence: float = 1.0,
            limit: int = 500) -> dict:
    reconcile_ids, table_ids = [], []
    if scope in ("reconcile", "both"):
        reconcile_ids = _reconcile_ids(store, relation, min_confidence,
                                       max_confidence, limit)
    if scope in ("table", "both"):
        table_ids = _table_ids(store, relation, min_confidence,
                               max_confidence, limit)
    return {"reconcile": len(reconcile_ids), "table": len(table_ids),
            "total": len(reconcile_ids) + len(table_ids)}


def bulk(store: Store, status: str, scope: str = "reconcile",
         relation: str = "", min_confidence: float = 0.9,
         max_confidence: float = 1.0, limit: int = 500,
         actor: str = "bulk:pattern") -> dict:
    if status not in ("accepted", "rejected", "distinct"):
        raise ValueError(f"unsupported bulk status: {status}")
    reconcile_ids, table_ids = [], []
    if scope in ("reconcile", "both"):
        reconcile_ids = _reconcile_ids(store, relation, min_confidence,
                                       max_confidence, limit)
    if scope in ("table", "both"):
        table_ids = _table_ids(store, relation, min_confidence,
                               max_confidence, limit)
    for proposal_id in reconcile_ids:
        decide_proposal(store, proposal_id, status, actor=actor)
    for match_id in table_ids:
        decide_table(store, match_id, status, actor=actor)
    return {"reconcile": len(reconcile_ids), "table": len(table_ids),
            "total": len(reconcile_ids) + len(table_ids), "status": status}


WEIGHTS = {"conflict": 1.6, "conditional": 1.2, "broader": 1.05,
           "narrower": 1.05, "overlapping": 1.0, "sameConcept": 1.0}


def queue(store: Store, limit: int = 10) -> list[dict]:
    """Rank human work by uncertainty times consequence, not by insertion order."""
    items: list[dict] = []
    for row in store.conn.execute(
            """SELECT proposal_id AS id, term_a AS a, term_b AS b,
                      relation AS kind, confidence, 'term' AS scope
               FROM reconcile_proposal WHERE status='proposed'"""):
        items.append(dict(row))
    for row in store.conn.execute(
            """SELECT match_id AS id, a_table AS a, b_table AS b,
                      relationship AS kind, confidence, 'table' AS scope
               FROM table_match WHERE status='proposed'"""):
        items.append(dict(row))
    for item in items:
        confidence = float(item["confidence"] or 0.0)
        weight = WEIGHTS.get(item["kind"], 1.0)
        item["priority"] = round((1.0 - confidence) * weight, 3)
        item["why"] = (f"{item['kind']} at {confidence:.2f} confidence; "
                       f"uncertainty weighted {weight:.2f}")
    items.sort(key=lambda row: -row["priority"])
    return items[:max(1, int(limit))]
