"""Sister-system and department namespaces, plus cross-scope proposals.

A scope is `system/department`. Classes with the same label in different scopes
are never merged; they become `closeMatch` proposals in `system_link`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .similarity import similar_pairs
from . import org
from .store import Store, now, uid


def _scope(system: str, department: str) -> str:
    return f"{system}/{department}" if department else system


def overview(store: Store) -> dict:
    scopes: dict[str, dict] = {}
    for row in store.conn.execute(
            """SELECT system, department, COUNT(*) AS n FROM source
               GROUP BY system, department"""):
        scopes[_scope(row["system"], row["department"])] = {
            "sources": row["n"], "tables": 0, "classes": 0}
    for row in store.conn.execute(
            """SELECT system, department, COUNT(*) AS n FROM source_table
               GROUP BY system, department"""):
        scopes.setdefault(_scope(row["system"], row["department"]),
                          {"sources": 0, "tables": 0, "classes": 0})
        scopes[_scope(row["system"], row["department"])]["tables"] = row["n"]
    for row in store.conn.execute(
            """SELECT system, department, COUNT(*) AS n FROM type_candidate
               WHERE kind='class' GROUP BY system, department"""):
        scopes.setdefault(_scope(row["system"], row["department"]),
                          {"sources": 0, "tables": 0, "classes": 0})
        scopes[_scope(row["system"], row["department"])]["classes"] = row["n"]
    return scopes


def propose_links(store: Store, threshold: float = 0.65) -> int:
    store.conn.execute("DELETE FROM system_link")
    classes = [dict(r) for r in store.conn.execute(
        """SELECT candidate_id, system, department, label, definition
           FROM type_candidate WHERE kind='class'""")]
    seen = set()

    def add(a, b, relation, confidence, method):
        if (a["system"], a["department"]) == (b["system"], b["department"]):
            return
        # Same string in a different domain is a name collision, not a match.
        if (a["department"] or "").strip().lower() != (b["department"] or "").strip().lower():
            return
        key = tuple(sorted([
            (a["system"], a["department"], a["label"].lower()),
            (b["system"], b["department"], b["label"].lower())]))
        if key in seen:
            return
        seen.add(key)
        flat = [str(value) for pair in key for value in pair]
        store.conn.execute(
            """INSERT OR REPLACE INTO system_link
               (link_id, system_a, system_b, department_a, department_b,
                label_a, label_b, relation, confidence, method, status,
                evidence, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?, 'proposed', ?, ?)""",
            (uid("system-link", *flat), a["system"], b["system"],
             a["department"], b["department"], a["label"], b["label"],
             relation, confidence, method,
             f"{_scope(a['system'], a['department'])}:{a['label']} vs "
             f"{_scope(b['system'], b['department'])}:{b['label']}", now()))

    # Exact labels across scopes.
    for a in classes:
        for b in classes:
            if a["candidate_id"] == b["candidate_id"]:
                continue
            if a["label"].lower() == b["label"].lower():
                if (a["system"], a["department"]) < (b["system"], b["department"]):
                    left = (a.get("definition") or "").strip().lower()
                    right = (b.get("definition") or "").strip().lower()
                    if left and right and left != right:
                        add(a, b, "definitionConflict", 1.0,
                            "same_label_definition_diff")
                    else:
                        add(a, b, "closeMatch", 1.0, "exact_label")

    # Similar labels across scopes, proposals only.
    for pair in similar_pairs(store, threshold=threshold, kind="class", limit=500):
        left = [c for c in classes if c["label"] == pair["a"]]
        right = [c for c in classes if c["label"] == pair["b"]]
        for a in left:
            for b in right:
                if ((a["system"], a["department"]) !=
                        (b["system"], b["department"])):
                    add(a, b, "closeMatch", pair["score"], "label_similarity")
    store.conn.commit()
    return store.conn.execute("SELECT COUNT(*) FROM system_link").fetchone()[0]


def links(store: Store):
    return store.conn.execute(
        """SELECT * FROM system_link
           ORDER BY system_a, department_a, system_b, department_b,
                    label_a, label_b""").fetchall()


def write_report(store: Store, out_dir: str | Path) -> Path:
    scopes = overview(store)
    rows = links(store)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "systems.json").write_text(
        json.dumps({"scopes": scopes, "links": [dict(r) for r in rows]},
                   indent=2), encoding="utf-8")
    lines = ["# Sister systems", "", "| Scope | Sources | Tables | Classes |",
             "|---|---:|---:|---:|"]
    for name, data in sorted(scopes.items()):
        lines.append(f"| {name} | {data['sources']} | {data['tables']} | {data['classes']} |")
    lines += ["", "## Cross-scope proposals", "",
              "| A | B | Relation | Confidence | Method |",
              "|---|---|---|---:|---|"]
    for r in rows:
        a = _scope(r["system_a"], r["department_a"])
        b = _scope(r["system_b"], r["department_b"])
        lines.append(f"| {a}:{r['label_a']} | {b}:{r['label_b']} | "
                     f"{r['relation']} | {r['confidence']:.2f} | {r['method']} |")
    if not rows:
        lines.append("| - | No cross-scope matches proposed | | | |")
    path = out / "systems.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _domain(name: str) -> str:
    return (name or "").strip().lower()


def same_domain_links(store: Store):
    """Cross-unit links whose department is the same on both sides: IT to IT."""
    return store.conn.execute(
        """SELECT * FROM system_link
           WHERE LOWER(TRIM(department_a)) = LOWER(TRIM(department_b))
             AND TRIM(department_a) <> ''
             AND system_a <> system_b
           ORDER BY department_a, label_a""").fetchall()


def domain_summary(store: Store) -> list[dict]:
    """Per-domain view across the whole conglomerate."""
    rows = list(store.conn.execute(
        """SELECT department, COUNT(*) classes, COUNT(DISTINCT system) systems
           FROM type_candidate
           WHERE kind='class' AND TRIM(department) <> ''
           GROUP BY department ORDER BY department"""))
    same = same_domain_links(store)
    counts: dict[str, int] = {}
    for link in same:
        counts[_domain(link["department_a"])] = counts.get(_domain(link["department_a"]), 0) + 1
    return [{"name": row["department"], "classes": row["classes"],
             "systems": row["systems"],
             "cross_unit_links": counts.get(_domain(row["department"]), 0)}
            for row in rows]


def domain_detail(store: Store, department: str) -> dict:
    key = _domain(department)
    classes = list(store.conn.execute(
        """SELECT system, department, context, label, definition
           FROM type_candidate
           WHERE kind='class' AND LOWER(TRIM(department)) = ?
           ORDER BY system, context, label""", (key,)))
    by_system: dict[str, list] = {}
    for row in classes:
        by_system.setdefault(row["system"], []).append(dict(row))
    links = [dict(row) for row in same_domain_links(store)
             if _domain(row["department_a"]) == key]
    systems = sorted(by_system)
    return {"department": department, "systems": systems,
            "by_system": by_system, "links": links,
            "classes": len(classes)}


def write_domain_docs(store: Store, out_dir: str | Path) -> list[Path]:
    """One Markdown document per domain: the per-unit ontology plus matches."""
    out = Path(out_dir) / "domains"
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for summary in domain_summary(store):
        detail = domain_detail(store, summary["name"])
        lines = [f"# Domain: {detail['department']}", "",
                 f"{detail['classes']} class(es) across "
                 f"{len(detail['systems'])} system(s).", ""]
        for system in detail["systems"]:
            lines += [f"## {system}", ""]
            for row in detail["by_system"][system]:
                note = (row.get("definition") or "").strip()
                lines.append(f"- **{row['label']}**" + (f" — {note[:160]}" if note else ""))
            lines.append("")
        lines += ["## Same-domain matches across units", ""]
        if detail["links"]:
            lines += ["| A | B | Relation | Confidence |", "|---|---|---|---:|"]
            for link in detail["links"]:
                lines.append(f"| {link['system_a']}: {link['label_a']} | "
                             f"{link['system_b']}: {link['label_b']} | "
                             f"{link['relation']} | {link['confidence']:.2f} |")
        else:
            lines.append("No same-domain cross-unit match was proposed.")
        path = out / f"{re.sub(r'[^a-z0-9]+', '-', detail['department'].lower()).strip('-')}.md"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(path)
    return written


def unit_detail(store: Store, system: str) -> dict:
    """One business unit: its departments, its classes, its cross-unit matches."""
    key = (system or "").strip()
    departments = [dict(row) for row in store.conn.execute(
        """SELECT department, COUNT(*) AS sources FROM source
           WHERE system=? GROUP BY department ORDER BY department""", (key,))]
    classes = [dict(row) for row in store.conn.execute(
        """SELECT department, label, definition FROM type_candidate
           WHERE kind='class' AND system=? ORDER BY department, label""", (key,))]
    by_department: dict[str, list] = {}
    for row in classes:
        by_department.setdefault(row["department"] or "unscoped", []).append(row)
    links = [dict(row) for row in store.conn.execute(
        """SELECT * FROM system_link
           WHERE system_a=? OR system_b=?
           ORDER BY department_a, label_a""", (key, key))]
    same = [link for link in links
            if (link["department_a"] or "").lower() == (link["department_b"] or "").lower()
            and (link["department_a"] or "").strip()]
    return {"system": key, "departments": departments,
            "by_department": by_department, "classes": len(classes),
            "links": links, "same_domain": same}


def cross_unit_summary(store: Store) -> list[dict]:
    """Same-domain alignment grouped by domain, across all units."""
    grouped: dict[str, list] = {}
    for link in same_domain_links(store):
        grouped.setdefault(link["department_a"], []).append(dict(link))
    return [{"department": name, "links": rows,
             "systems": len({row["system_a"] for row in rows} |
                            {row["system_b"] for row in rows})}
            for name, rows in sorted(grouped.items())]


LINK_DECISIONS = ("accepted", "rejected", "distinct", "unresolved", "proposed")
_LINK_ACTION = {"accepted": "accept", "rejected": "reject",
                "distinct": "adjudicate", "unresolved": "defer",
                "proposed": "edit"}


def decide(store: Store, link_id: str, status: str, actor: str = "local") -> None:
    """Decide a cross-unit alignment. A decision is recorded, never a merge."""
    if status not in LINK_DECISIONS:
        raise ValueError(f"unknown status: {status}")
    store.conn.execute("UPDATE system_link SET status=? WHERE link_id=?",
                       (status, link_id))
    store.add_review_event("mapping", link_id, _LINK_ACTION[status], actor,
                           note=f"alignment status={status}")
    store.conn.commit()


def matrix(store: Store) -> dict:
    """Domains down, business units across, class counts in the cells."""
    units = [row[0] for row in store.conn.execute(
        """SELECT DISTINCT system FROM source
           WHERE TRIM(COALESCE(system,'')) <> '' ORDER BY system""")]
    domains = [row[0] for row in store.conn.execute(
        """SELECT DISTINCT department FROM type_candidate
           WHERE kind='class' AND TRIM(COALESCE(department,'')) <> ''
           ORDER BY department""")]
    cells: dict[str, dict[str, int]] = {domain: {} for domain in domains}
    for row in store.conn.execute(
            """SELECT system, department, COUNT(*) AS n
               FROM type_candidate WHERE kind='class'
               GROUP BY system, department"""):
        if row["department"] in cells:
            cells[row["department"]][row["system"]] = row["n"]
    links = {row["department_a"]: row["n"] for row in store.conn.execute(
        """SELECT department_a, COUNT(*) AS n FROM system_link
           WHERE LOWER(TRIM(department_a)) = LOWER(TRIM(department_b))
             AND system_a <> system_b
           GROUP BY department_a""")}
    return {"units": units, "domains": domains, "cells": cells, "links": links}
