"""Stored-procedure extraction: T-SQL and PL-SQL.

A procedure is not a table. It is a unit of transformation logic: what it reads,
what it writes, and the rules it enforces. We surface three things, all as
evidence-backed candidates, never as facts:

- reads/writes (data movement, like lineage);
- guard statements (IF ... RAISE/THROW/RETURN) as candidate business rules;
- the procedure itself as a typed artifact with its name and parameters.

T-SQL (CREATE PROC[EDURE]) and PL-SQL (CREATE [OR REPLACE] PROCEDURE/FUNCTION)
share enough shape to read the same way: body statements, DML targets, guards.
"""
from __future__ import annotations

import re

from .store import Store, uid

_PROC = re.compile(
    r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:PROCEDURE|PROC|FUNCTION)\s+"
    r"[\[\"`]?([\w.]+)[\]\"`]?", re.I)
_READ = re.compile(r"\bFROM\s+[\[\"`]?([\w.]+)[\]\"`]?", re.I)
_JOIN = re.compile(r"\bJOIN\s+[\[\"`]?([\w.]+)[\]\"`]?", re.I)
_WRITE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO)\s+[\[\"`]?([\w.]+)[\]\"`]?",
    re.I)
_GUARD = re.compile(
    r"\bIF\b(.{10,300}?(?:RAISE[A-Z_]*|THROW|RETURN|SIGNAL)[^;]{0,200})",
    re.I | re.S)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_") or "proc"


def split_procedures(text: str) -> list[dict]:
    """Split a SQL file into procedure blocks. Returns [] if none."""
    matches = list(_PROC.finditer(text))
    if not matches:
        return []
    procs = []
    for index, m in enumerate(matches):
        start = m.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        procs.append({"name": m.group(1), "body": text[start:end]})
    return procs


def parse_procedure(name: str, body: str) -> dict:
    """Reads, writes, and guards for one procedure body."""
    reads = sorted({_clean(t) for t in _READ.findall(body)}
                   | {_clean(t) for t in _JOIN.findall(body)})
    writes = sorted({_clean(t) for t in _WRITE.findall(body)})
    guards = [re.sub(r"\s+", " ", g).strip()[:240] for g in _GUARD.findall(body)]
    return {"name": name, "reads": reads, "writes": writes, "guards": guards}


def _clean(token: str) -> str:
    return token.strip().strip("[]\"`").rstrip(",;")


def extract_procedures(store: Store, source_id: str, display_name: str,
                       text: str) -> dict:
    """Store procedure artifacts, lineage, and rule candidates. Returns stats."""
    procs = split_procedures(text)
    if not procs:
        return {"procedures": 0}
    stats = {"procedures": 0, "reads": 0, "writes": 0, "guards": 0}
    for proc in procs:
        parsed = parse_procedure(proc["name"], proc["body"])
        for target in parsed["writes"]:
            store.add_lineage(source_id, display_name, {
                "source": ",".join(parsed["reads"]) or "(unknown)",
                "target": target,
                "kind": f"proc:{_slug(parsed['name'])}",
                "sql": proc["body"][:400]})
            stats["writes"] += 1
        for guard in parsed["guards"]:
            store.conn.execute(
                """INSERT OR IGNORE INTO rule
                   (rule_id, statement, kind, subject, expression, evidence,
                    status, source, version, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (uid("rule", parsed["name"], guard),
                 f"In {parsed['name']}: if {guard}",
                 "conditional", parsed["name"], guard,
                 f"{display_name} ({parsed['name']})",
                 "proposed", f"proc:{_slug(parsed['name'])}", 1, _now(store)))
            stats["guards"] += 1
        stats["procedures"] += 1
        stats["reads"] += len(parsed["reads"])
    store.conn.commit()
    return stats


def _now(store: Store) -> str:
    return store.now() if hasattr(store, "now") else _utcnow()


def _utcnow() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
