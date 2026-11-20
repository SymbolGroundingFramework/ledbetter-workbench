"""Workspaces: which corpus is the user looking at?

A workspace is one ingested corpus (a folder of files). It is not multi-tenant;
it is the answer to "which dataset am I analyzing right now?" A conglomerate is
one workspace that contains many business units — a different level, handled by
the org tree, not by workspaces.

The workspace is derived from the source URI's corpus root, so no migration is
needed for existing registers.
"""
from __future__ import annotations

from pathlib import Path

from .store import Store


ALL = "all"

# What each shipped corpus is, in the words a user recognizes.
LABELS = {
    "complex": "Atlas — one company",
    "conglomerate": "Helvica Group — nested units",
    "multi_unit": "Vantora — six sibling units",
    "oltp": "OLTP systems — transactional rows",
    "easy": "Easy — three tables",
    "prose_lane": "Prose lane — documents only",
}


def label(name: str) -> str:
    return LABELS.get(name, name)


def _workspace_of(uri: str) -> str:
    """The corpus folder name for a source URI, e.g. 'complex' or 'conglomerate'."""
    parts = Path(uri).parts
    lowered = [p.lower() for p in parts]
    if "demo_corpus" in lowered:
        index = lowered.index("demo_corpus")
        if index + 1 < len(parts):
            return parts[index + 1]
    # Fall back to the parent folder of the file's top-level corpus dir.
    return parts[-2] if len(parts) >= 2 else "default"


def workspaces(store: Store) -> list[dict]:
    """Every workspace in the register, with source and unit counts."""
    out: dict[str, dict] = {}
    for row in store.conn.execute(
            "SELECT uri, system FROM source"):
        name = _workspace_of(row["uri"])
        entry = out.setdefault(name, {"name": name, "sources": 0, "units": set()})
        entry["sources"] += 1
        if row["system"]:
            entry["units"].add(row["system"])
    result = []
    for entry in out.values():
        result.append({"name": entry["name"], "sources": entry["sources"],
                       "units": len(entry["units"])})
    return sorted(result, key=lambda e: -e["sources"])


def current(store: Store) -> str:
    """The active corpus filter, or ALL.

    ALL is the default: a register that holds several corpora is shown whole,
    because only the Sources page can honestly be filtered by corpus. Pretending
    otherwise made the switcher look like isolation it does not provide.
    """
    row = store.conn.execute(
        "SELECT value FROM setting WHERE key='workspace'").fetchone() \
        if _has_setting(store) else None
    if row and row["value"]:
        return row["value"]
    return ALL


def set_current(store: Store, name: str) -> None:
    store.conn.execute(
        """CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT)""")
    store.conn.execute(
        "INSERT OR REPLACE INTO setting (key, value) VALUES ('workspace', ?)",
        (name,))
    store.conn.commit()


def _has_setting(store: Store) -> bool:
    row = store.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='setting'"
    ).fetchone()
    return row is not None
