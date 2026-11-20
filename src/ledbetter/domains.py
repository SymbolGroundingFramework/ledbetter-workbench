"""Inferred domain registry.

A domain is a scope claim, not a folder.  The inference accepts a domain only
when at least two independent signal classes agree (path, declaration, table
prefix); the registry records the basis and a human can ratify it later.
"""
from __future__ import annotations

import re
from pathlib import Path

from .extract import pascal
from .store import Store, now, uid

DOMAIN_LINE = re.compile(r"^\s*Domain:\s*([A-Za-z][A-Za-z0-9 &_\-]{1,40})\s*$",
                         re.I | re.M)


def _path_token(uri: str) -> str | None:
    """A domain is signalled by `domains/<x>/` or by `departments/<x>/`."""
    parts = [p.lower() for p in Path(uri).parts]
    for marker in ("domains", "departments"):
        if marker in parts:
            idx = parts.index(marker)
            if idx + 1 < len(parts):
                return re.sub(r"[^a-z0-9]+", "_", parts[idx + 1]).strip("_")
    return None


def infer_domains(store: Store) -> list[dict]:
    """Rebuild inferred domains from active sources, declarations, and tables."""
    store.conn.execute(
        """DELETE FROM domain_membership WHERE domain_id IN
           (SELECT domain_id FROM domain WHERE status='inferred')""")
    store.conn.execute("DELETE FROM domain WHERE status='inferred'")
    store.conn.commit()

    signals: dict[str, dict[str, set]] = {}
    names: dict[str, str] = {}
    sources_by_domain: dict[str, set] = {}

    for source in store.sources():
        if source["status"] == "stale":
            continue
        token = _path_token(source["uri"])
        declared = None
        try:
            text = Path(source["uri"]).read_text(encoding="utf-8", errors="replace")
            match = DOMAIN_LINE.search(text[:4000])
            if match:
                declared = re.sub(r"[^a-z0-9]+", "_", match.group(1).lower()).strip("_")
                names[declared] = match.group(1).strip()
        except OSError:
            text = ""
        if token:
            names.setdefault(token, token.replace("_", " ").title())
            signals.setdefault(token, {}).setdefault("path", set()).add(source["source_id"])
            sources_by_domain.setdefault(token, set()).add(source["source_id"])
        if declared:
            signals.setdefault(declared, {}).setdefault("declaration", set()).add(source["source_id"])
            sources_by_domain.setdefault(declared, set()).add(source["source_id"])

    for table in store.tables():
        token = _path_token(table["uri"])
        if token is None:
            prefix = table["table_name"].split("_")[0].lower()
            token = prefix if prefix in signals else None
        if token and token in signals:
            signals[token].setdefault("table", set()).add(table["table_name"])

    created = []
    for token, classes in sorted(signals.items()):
        if len(classes) < 2:
            continue
        name = names.get(token, token.replace("_", " ").title())
        existing = store.conn.execute(
            "SELECT * FROM domain WHERE name=? OR name=?", (name, token)).fetchone()
        if existing is not None:
            domain_id = existing["domain_id"]
            continue
        domain_id = uid("domain", token)
        basis = "signals: " + ", ".join(sorted(classes))
        store.conn.execute(
            """INSERT OR IGNORE INTO domain
               (domain_id, name, status, basis, created_at)
               VALUES (?,?, 'inferred', ?, ?)""",
            (domain_id, name, basis, now()))
        for source_id in sources_by_domain.get(token, ()):
            store.conn.execute(
                """INSERT OR IGNORE INTO domain_membership
                   (domain_id, member_kind, member_ref, assigned_by, assigned_at)
                   VALUES (?, 'source', ?, 'inferred:domain-scan', ?)""",
                (domain_id, source_id, now()))
        for table_name in classes.get("table", ()):
            store.conn.execute(
                """INSERT OR IGNORE INTO domain_membership
                   (domain_id, member_kind, member_ref, assigned_by, assigned_at)
                   VALUES (?, 'table', ?, 'inferred:domain-scan', ?)""",
                (domain_id, table_name, now()))
            class_id = store.conn.execute(
                """SELECT candidate_id FROM type_candidate
                   WHERE kind='class' AND lower(label)=lower(?)""",
                (pascal(table_name),)).fetchall()
            linked = {r["candidate_id"] for r in class_id}
            linked |= {r["candidate_id"] for r in store.conn.execute(
                """SELECT DISTINCT c.candidate_id FROM type_candidate c
                   JOIN candidate_evidence e USING (candidate_id)
                   JOIN artifact_span s USING (span_id)
                   WHERE s.selector LIKE ?""",
                (table_name + ".%",))}
            for candidate_id in linked:
                store.conn.execute(
                    """INSERT OR IGNORE INTO domain_membership
                       (domain_id, member_kind, member_ref, assigned_by, assigned_at)
                       VALUES (?, 'candidate', ?, 'inferred:table-scope', ?)""",
                    (domain_id, candidate_id, now()))
        created.append({"domain_id": domain_id, "name": name, "basis": basis,
                        "signals": sorted(classes)})
    store.conn.commit()
    return created


def list_domains(store: Store):
    return store.conn.execute(
        """SELECT d.*,
                  (SELECT COUNT(*) FROM domain_membership m
                   WHERE m.domain_id=d.domain_id AND m.member_kind='source') AS sources,
                  (SELECT COUNT(*) FROM domain_membership m
                   WHERE m.domain_id=d.domain_id AND m.member_kind='table') AS tables,
                  (SELECT COUNT(*) FROM domain_membership m
                   WHERE m.domain_id=d.domain_id AND m.member_kind='candidate') AS candidates
           FROM domain d ORDER BY d.name""").fetchall()


def domain_tables(store: Store, domain_id: str):
    return store.conn.execute(
        """SELECT member_ref AS table_name FROM domain_membership
           WHERE domain_id=? AND member_kind='table' ORDER BY member_ref""",
        (domain_id,)).fetchall()
