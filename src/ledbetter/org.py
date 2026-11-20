"""The group chart: units with parents, not a flat list.

`source.system` remains the artifact's scope. This table is an overlay that
records how those units relate, so comparisons can be read as parent/child,
sibling, or cousin instead of all being "peers".
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .store import Store


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "unit"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ensure_units(store: Store) -> int:
    """Register every scope system that has no org row yet."""
    names = [row[0] for row in store.conn.execute(
        """SELECT DISTINCT system FROM source
           WHERE TRIM(COALESCE(system,'')) <> ''""")]
    created = 0
    for name in names:
        existing = store.conn.execute(
            "SELECT 1 FROM org_unit WHERE name=?", (name,)).fetchone()
        if existing:
            continue
        parent = name if name.lower() in ("group", "root") else None
        store.conn.execute(
            """INSERT INTO org_unit (unit_id, name, parent_id, kind, created_at)
               VALUES (?,?,?,?,?)""",
            (_slug(name), name, _slug(parent) if parent and parent != name else None,
             "group" if parent == name else "subsidiary", _now()))
        created += 1
    store.conn.commit()
    return created


def rows(store: Store) -> list[dict]:
    ensure_units(store)
    data = [dict(row) for row in store.conn.execute(
        """SELECT o.unit_id, o.name, o.parent_id, p.name AS parent_name,
                  o.kind, o.ownership_pct
           FROM org_unit o LEFT JOIN org_unit p ON p.unit_id = o.parent_id
           ORDER BY o.name""")]
    return data


def by_name(store: Store, name: str) -> dict | None:
    for row in rows(store):
        if row["name"] == name:
            return row
    return None


def ancestors(store: Store, name: str) -> list[str]:
    chain, seen = [], set()
    current = by_name(store, name)
    while current and current["parent_id"] and current["parent_id"] not in seen:
        seen.add(current["parent_id"])
        parent = next((row for row in rows(store)
                       if row["unit_id"] == current["parent_id"]), None)
        if parent is None:
            break
        chain.append(parent["name"])
        current = parent
    return chain


def set_parent(store: Store, child: str, parent: str | None) -> None:
    child_row = by_name(store, child)
    if child_row is None:
        raise ValueError(f"unknown unit: {child}")
    if parent:
        parent_row = by_name(store, parent)
        if parent_row is None:
            raise ValueError(f"unknown parent: {parent}")
        if parent == child:
            raise ValueError("a unit cannot be its own parent")
        if child in ancestors(store, parent):
            raise ValueError("that edge would create a cycle")
        store.conn.execute(
            "UPDATE org_unit SET parent_id=? WHERE unit_id=?",
            (parent_row["unit_id"], child_row["unit_id"]))
    else:
        store.conn.execute(
            "UPDATE org_unit SET parent_id=NULL WHERE unit_id=?",
            (child_row["unit_id"],))
    store.conn.commit()


def relationship(store: Store, left: str, right: str) -> str:
    """same, parent, child, sibling, cousin, or unrelated."""
    if left == right:
        return "same"
    left_chain = [left] + ancestors(store, left)
    right_chain = [right] + ancestors(store, right)
    if left in ancestors(store, right):
        return "parent"
    if right in ancestors(store, left):
        return "child"
    if len(left_chain) > 1 and len(right_chain) > 1 and \
            left_chain[1] == right_chain[1]:
        return "sibling"
    if set(left_chain[1:]) & set(right_chain[1:]):
        return "cousin"
    return "unrelated"


def subtree(store: Store, name: str) -> list[str]:
    units = rows(store)
    children: dict[str, list[str]] = {}
    for row in units:
        if row["parent_name"]:
            children.setdefault(row["parent_name"], []).append(row["name"])
    out, stack = [], [name]
    while stack:
        current = stack.pop()
        out.append(current)
        stack.extend(children.get(current, []))
    return out


def tree(store: Store) -> list[dict]:
    units = rows(store)
    children: dict[str | None, list[dict]] = {}
    for row in units:
        children.setdefault(row["parent_name"], []).append(row)

    def build(parent, depth):
        return [{"unit": row, "depth": depth,
                 "children": build(row["name"], depth + 1)}
                for row in sorted(children.get(parent, []),
                                  key=lambda item: item["name"])]

    return build(None, 0)


TIERS = {"same": 0, "parent": 1, "child": 1, "sibling": 2, "cousin": 3,
         "unrelated": 4}


def tier(store: Store, left: str, right: str) -> int:
    """Lower is closer: parent/child first, then siblings, cousins, unrelated."""
    return TIERS.get(relationship(store, left, right), 4)
