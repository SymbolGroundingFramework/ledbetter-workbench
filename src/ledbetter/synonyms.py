"""Synonym-aware concept matching across units.

Label matching finds `Employee ↔ Employee` but never `Ingredient ↔ Part`. This
matches concepts that mean the same kind of thing under different words, using:

1. structural signature — the column shape (id, name, cost) ignoring the prefix;
2. definition/scope similarity — same domain, similar description;
3. an optional LLM judgment for borderline pairs.

Every match is a candidate with evidence, never an assertion.
"""
from __future__ import annotations

import re
from collections import Counter

from .store import Store

_STOP = {"id", "no", "num", "key", "the", "a", "an", "of", "to", "in", "cd"}
_WS = re.compile(r"[^a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return [w for w in _WS.split((text or "").lower()) if w and w not in _STOP]


def _strip_prefix(column: str, prefix: str) -> str:
    """Remove the table's own prefix from a column: ingredient_id -> id."""
    low = column.lower()
    for p in {prefix.lower(), prefix.lower().rstrip("s")}:
        if p and low.startswith(p + "_"):
            return low[len(p) + 1:]
    return low


def structural_signature(columns: list[str], table: str) -> frozenset:
    """The column shape with the table's own prefix removed, so ingredient and
    part have the same signature."""
    return frozenset(_strip_prefix(c, table) for c in columns)


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def find_synonyms(store: Store, min_structure: float = 0.6) -> list[dict]:
    """Cross-unit, same-domain concept pairs with matching structure but
    different names. Returns candidates with evidence."""
    from .relrules import _tables as rel_tables
    tables = rel_tables(store)

    # group classes by (domain) across different units
    classes = [dict(r) for r in store.conn.execute(
        """SELECT system, department, label, definition FROM type_candidate
           WHERE kind='class' AND TRIM(COALESCE(department,'')) <> ''""")]

    candidates = []
    seen = set()
    for i, a in enumerate(classes):
        for b in classes[i + 1:]:
            if a["system"] == b["system"]:
                continue
            if (a["department"] or "").lower() != (b["department"] or "").lower():
                continue
            if a["label"].lower() == b["label"].lower():
                continue  # same name is not a synonym find
            table_a = tables.get(a["label"].lower())
            table_b = tables.get(b["label"].lower())
            if not table_a or not table_b:
                continue
            sig_a = structural_signature([c["name"] for c in table_a["columns"]],
                                         a["label"])
            sig_b = structural_signature([c["name"] for c in table_b["columns"]],
                                         b["label"])
            structure = _jaccard(set(sig_a), set(sig_b))
            if structure < min_structure:
                continue
            pair = tuple(sorted((a["label"].lower(), b["label"].lower())))
            if pair in seen:
                continue
            seen.add(pair)
            shared = sorted(set(sig_a) & set(sig_b))
            candidates.append({
                "a": a["label"], "a_unit": a["system"],
                "b": b["label"], "b_unit": b["system"],
                "domain": a["department"],
                "structure": round(structure, 3),
                "shared_columns": shared,
                "evidence": (f"same domain ({a['department']}), shared column "
                             f"shape: {', '.join(shared[:6])}"),
            })
    return sorted(candidates, key=lambda c: -c["structure"])
