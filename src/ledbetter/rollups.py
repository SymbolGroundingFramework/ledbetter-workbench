"""Rollups: a group-level concept proposed from its children.

A rollup never merges. Accepting creates a new class in the parent's scope and
records which child concepts it summarizes; the children are untouched.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timezone

from . import org
from .store import Store, uid


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _lca(store: Store, units: list[str]) -> str | None:
    chains = [[unit] + org.ancestors(store, unit) for unit in units]
    if not chains:
        return None
    for candidate in chains[0]:
        if all(candidate in chain for chain in chains[1:]):
            return candidate
    return None


def propose(store: Store, min_units: int = 2) -> int:
    """Propose one group concept per label shared by several child units."""
    org.ensure_units(store)
    classes = [dict(row) for row in store.conn.execute(
        """SELECT system, department, label FROM type_candidate
           WHERE kind='class' AND TRIM(COALESCE(department,'')) <> ''""")]
    grouped: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(
        lambda: defaultdict(set))
    for row in classes:
        grouped[(row["department"].lower(), _norm(row["label"]))][
            row["label"]].add(row["system"])
    created = 0
    for (domain, _key), labels in grouped.items():
        label, units = max(labels.items(), key=lambda item: len(item[1]))
        units = sorted(units)
        if len(units) < min_units:
            continue
        parent = _lca(store, units)
        if parent is None or parent in units:
            continue
        exists = store.conn.execute(
            """SELECT 1 FROM rollup_proposal
               WHERE LOWER(domain)=? AND parent_unit=? AND label=?""",
            (domain, parent, label)).fetchone()
        if exists:
            continue
        members = [{"unit": unit, "label": label} for unit in units]
        store.conn.execute(
            """INSERT INTO rollup_proposal
               (rollup_id, domain, parent_unit, label, members, confidence,
                rationale, status, method, created_at)
               VALUES (?,?,?,?,?,?,?,'proposed',?,?)""",
            (uid("rollup", parent, label, domain), domain, parent, label,
             json.dumps(members), 0.6,
             f"{len(units)} child concepts named {label}", "rollup:shared-label",
             _now()))
        created += 1
    store.conn.commit()
    return created


def proposals(store: Store) -> list[dict]:
    out = []
    for row in store.conn.execute(
            """SELECT * FROM rollup_proposal ORDER BY status, domain, label"""):
        item = dict(row)
        try:
            item["members"] = json.loads(item["members"] or "[]")
        except ValueError:
            item["members"] = []
        out.append(item)
    return out


def decide(store: Store, rollup_id: str, status: str,
           actor: str = "local") -> dict:
    if status not in ("accepted", "rejected"):
        raise ValueError(f"unsupported rollup decision: {status}")
    row = store.conn.execute(
        "SELECT * FROM rollup_proposal WHERE rollup_id=?", (rollup_id,)).fetchone()
    if row is None:
        raise ValueError("unknown rollup")
    store.conn.execute(
        "UPDATE rollup_proposal SET status=? WHERE rollup_id=?",
        (status, rollup_id))
    created = None
    if status == "accepted":
        created = uid("candidate", row["parent_unit"], row["domain"], "rollup",
                      row["label"])
        members = json.loads(row["members"] or "[]")
        definition = ("Group-level concept summarizing "
                      + ", ".join(f"{m['unit']}" for m in members) + ".")
        store.conn.execute(
            """INSERT OR IGNORE INTO type_candidate
               (candidate_id, kind, label, normalized_label, system, department,
                context, definition, standing, extractor, confidence,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?, 'candidate', ?, ?, ?, ?)""",
            (created, "class", row["label"], row["label"].lower(),
             row["parent_unit"], row["domain"], "", definition,
             "rollup:accepted", 0.8, _now(), _now()))
    store.add_review_event("candidate", rollup_id,
                           "accept" if status == "accepted" else "reject",
                           actor, note=f"rollup {status}")
    store.conn.commit()
    return {"status": status, "candidate_id": created}
