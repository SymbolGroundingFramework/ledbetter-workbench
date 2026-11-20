"""Axioms: statements the ontology asserts about the world.

An axiom is not a rule. `Customer ⊑ Party`, `Individual ⊑ ¬Organization`, or
"every Order has exactly one Customer" are true of the domain: a reasoner entails
consequences, and contradictory axioms make the ontology unsatisfiable. A rule
("status must be one of new/paid") constrains data and is validated, not entailed.

Axioms here are **proposals with evidence**. Structural inference and the model
both produce them; a reviewer accepts them; only accepted axioms are exported.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .store import Store, uid

KINDS = ("subsumption", "disjointness", "cardinality", "domainRange", "identity")
STATUSES = ("proposed", "accepted", "rejected", "deprecated")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ensure(store: Store) -> None:
    store.conn.execute(
        """CREATE TABLE IF NOT EXISTS axiom (
               axiom_id   TEXT PRIMARY KEY,
               kind       TEXT NOT NULL,
               subject    TEXT NOT NULL DEFAULT '',
               object     TEXT NOT NULL DEFAULT '',
               expression TEXT NOT NULL DEFAULT '',
               statement  TEXT NOT NULL DEFAULT '',
               evidence   TEXT NOT NULL DEFAULT '',
               status     TEXT NOT NULL DEFAULT 'proposed',
               source     TEXT NOT NULL DEFAULT '',
               version    INTEGER NOT NULL DEFAULT 1,
               supersedes TEXT,
               created_at TEXT NOT NULL)""")
    store.conn.commit()


def add_axiom(store: Store, kind: str, subject: str, obj: str = "",
              expression: str = "", statement: str = "",
              evidence: str = "", source: str = "manual") -> str:
    ensure(store)
    if kind not in KINDS:
        raise ValueError(f"unknown axiom kind: {kind}")
    axiom_id = uid("axiom", kind, subject.lower(), obj.lower(), expression)
    store.conn.execute(
        """INSERT OR IGNORE INTO axiom
           (axiom_id, kind, subject, object, expression, statement, evidence,
            status, source, version, created_at)
           VALUES (?,?,?,?,?,?,?, 'proposed', ?, 1, ?)""",
        (axiom_id, kind, subject.strip(), obj.strip(), expression.strip(),
         statement.strip(), evidence.strip(), source, _now()))
    store.conn.commit()
    return axiom_id


def axioms(store: Store, status: str = "",
           include_deprecated: bool = False) -> list[dict]:
    ensure(store)
    sql = "SELECT * FROM axiom"
    params: list = []
    clauses = []
    if status:
        clauses.append("status=?")
        params.append(status)
    if not include_deprecated:
        clauses.append("status <> 'deprecated'")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY kind, subject, object"
    return [dict(r) for r in store.conn.execute(sql, params)]


def decide(store: Store, axiom_id: str, status: str,
           actor: str = "local") -> None:
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status}")
    ensure(store)
    exists = store.conn.execute(
        "SELECT 1 FROM axiom WHERE axiom_id=?", (axiom_id,)).fetchone()
    if exists is None:
        raise ValueError(f"unknown axiom: {axiom_id}")
    store.conn.execute("UPDATE axiom SET status=? WHERE axiom_id=?",
                       (status, axiom_id))
    action = {"accepted": "accept", "rejected": "reject",
              "deprecated": "retire"}.get(status, "edit")
    try:
        store.add_review_event("axiom", axiom_id, action, actor,
                               note=f"axiom {status}")
    except Exception:  # noqa: BLE001 - older stores restrict subject_kind
        store.add_review_event("candidate", axiom_id, action, actor,
                               note=f"axiom {status}")
    store.conn.commit()


def summary(store: Store) -> dict:
    rows = axioms(store, include_deprecated=True)
    counts = {kind: 0 for kind in KINDS}
    accepted = 0
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
        if row["status"] == "accepted":
            accepted += 1
    return {"total": len(rows), "accepted": accepted, "by_kind": counts}
