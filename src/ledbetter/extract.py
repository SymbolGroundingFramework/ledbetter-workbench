"""Table-role classification and candidate generation.

P0 rules are deliberately conservative (BUILD_PLAN §9): a false class is
worse than a gap.  Every candidate carries the line it came from.
"""
from __future__ import annotations

import re

from .model import Candidate, Column, Gap, Table


def pascal(name: str) -> str:
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", name) if p]
    return "".join(p[:1].upper() + p[1:] for p in parts) or name


def classify(table: Table) -> str:
    n = table.name.lower()
    if table.is_view:
        return "view"
    if n.startswith(("fact_", "fct_")):
        return "fact"
    if n.startswith(("dim_", "dimension_")):
        return "dimension"
    if any(tok in n for tok in ("snapshot", "history", "_hist", "_audit", "audit_",
                                "_log", "event", "archive")):
        return "history"
    if n.startswith(("cfg", "config", "setting", "param")):
        return "config"
    fks = [c for c in table.columns if c.fk_table]
    if len(fks) >= 2 and set(table.pk) == {c.name for c in fks} \
            and len(table.columns) == len(fks):
        return "junction"
    if any(c.fk_table == table.name for c in table.columns):
        return "reference"
    if n in ("category", "status", "type", "code", "lookup") or n.endswith(
            ("_type", "_status", "_code", "_category")) or n.startswith(("ref_", "lkp_", "lookup_")):
        return "reference"
    return "entity"


def _text(lines: list[str], line: int) -> str | None:
    if 1 <= line <= len(lines):
        return lines[line - 1].strip()
    return None


def build(tables: list[Table], lines_by_source: dict[str, list[str]],
          source_for_table: dict[str, str]) -> tuple[list[Candidate], list[Gap]]:
    """Generate P0 candidates for every parsed table."""
    candidates: list[Candidate] = []
    gaps: list[Gap] = []
    by_name = {t.name: t for t in tables}
    origin_by_class = {pascal(t.name): t.origin for t in tables}

    def _cand(table: Table, **kwargs) -> Candidate:
        return Candidate(source_id=table.source_id, **kwargs)

    for table in tables:
        # Quote from the table's own source. Keying this by table name put a
        # second corpus's line under the first corpus's candidate when two
        # sources shared a table name.
        src = table.source_id or source_for_table.get(table.name, "")
        lines = lines_by_source.get(src, [])
        table.role = classify(table)
        cls = pascal(table.name)
        quote = _text(lines, table.line)

        if table.role == "view":
            gaps.append(Gap("other", table.name, "view/projection is registered but not modeled in P0",
                            selector=str(table.line)))
            continue
        if table.role == "junction":
            for col in table.columns:
                if not col.fk_table:
                    continue
                candidates.append(_cand(table, 
                    kind="relation",
                    label=f"{cls}.{col.name} -> {pascal(col.fk_table)}",
                    anchor=f"{table.name}.{col.name}",
                    line=col.line,
                    selector=f"{table.name}.{col.name}",
                    quoted=_text(lines, col.line),
                    role_code="junction",
                    evidence_kind="structural",
                ))
            continue

        # class
        candidates.append(_cand(table, 
            kind="class",
            label=cls,
            anchor=table.name,
            line=table.line,
            selector_kind="line_range",
            selector=str(table.line),
            quoted=quote,
            definition=table.comment,
            role_code=table.role,
            evidence_kind="structural",
        ))

        unique_sets = [set(cols) for cols, _ in table.unique if cols]
        for col in table.columns:
            label = f"{cls}.{col.name}"
            notes = []
            if col.comment:
                notes.append(col.comment)
            if col.name in table.pk:
                notes.append("Primary key")
            if col.fk_table:
                notes.append(f"Foreign key -> {pascal(col.fk_table)}"
                             f".{col.fk_column or '?'}")
            if col.unique or any(s == {col.name} for s in unique_sets):
                notes.append("Unique key")
            candidates.append(_cand(table, 
                kind="property",
                label=label,
                anchor=f"{table.name}.{col.name}",
                line=col.line,
                selector=f"{table.name}.{col.name}",
                quoted=_text(lines, col.line),
                definition="; ".join(notes) or None,
                evidence_kind="structural",
                data_type=col.type,
            ))
            if col.fk_table:
                ref = by_name.get(col.fk_table)
                target = pascal(col.fk_table)
                if ref is None:
                    gaps.append(Gap("missing_parent", label,
                                    f"foreign key references unknown table '{col.fk_table}'",
                                    selector=f"{table.name}.{col.name}"))
                candidates.append(_cand(table, 
                    kind="relation",
                    label=f"{cls}.{col.name} -> {target}",
                    anchor=f"{table.name}.{col.name}",
                    line=col.line,
                    selector=f"{table.name}.{col.name}",
                    quoted=_text(lines, col.line),
                    evidence_kind="structural",
                ))
            if col.enum_values:
                candidates.append(_cand(table, 
                    kind="value_set",
                    label=f"{label} values",
                    anchor=f"{table.name}.{col.name}",
                    line=col.line,
                    selector=f"{table.name}.{col.name}",
                    quoted=_text(lines, col.line),
                    definition="Allowed values: " + ", ".join(col.enum_values),
                    evidence_kind="structural",
                ))
            elif col.checks:
                candidates.append(_cand(table, 
                    kind="constraint",
                    label=f"{label} check",
                    anchor=f"{table.name}.{col.name}",
                    line=col.line,
                    selector=f"{table.name}.{col.name}",
                    quoted=_text(lines, col.line),
                    definition=col.checks[0][0],
                    evidence_kind="structural",
                ))
            if col.unique and not col.pk:
                candidates.append(_cand(table, 
                    kind="constraint",
                    label=f"{label} unique",
                    anchor=f"{table.name}.{col.name}",
                    line=col.line,
                    selector=f"{table.name}.{col.name}",
                    quoted=_text(lines, col.line),
                    definition="UNIQUE",
                    evidence_kind="structural",
                ))
            if col.comment:
                candidates.append(_cand(table, 
                    kind="definition",
                    label=f"{label} definition",
                    anchor=f"{table.name}.{col.name}",
                    line=col.line,
                    selector=f"{table.name}.{col.name}",
                    quoted=_text(lines, col.line),
                    definition=col.comment,
                    evidence_kind="definitional",
                ))

        if table.pk:
            candidates.append(_cand(table, 
                kind="constraint",
                label=f"{cls} primary key",
                anchor=table.name,
                line=table.line,
                selector_kind="line_range",
                selector=str(table.line),
                quoted=quote,
                definition="PRIMARY KEY (" + ", ".join(table.pk) + ")",
                evidence_kind="structural",
            ))
        else:
            gaps.append(Gap("other", table.name, "table has no primary key", selector=str(table.line)))

        for cols, uline in table.unique:
            if not cols:
                continue
            candidates.append(_cand(table, 
                kind="constraint",
                label=f"{cls} unique ({', '.join(cols)})",
                anchor=table.name,
                line=uline,
                selector_kind="line_range",
                selector=str(uline),
                quoted=_text(lines, uline),
                definition="UNIQUE (" + ", ".join(cols) + ")",
                evidence_kind="structural",
            ))

        if table.comment:
            candidates.append(_cand(table, 
                kind="definition",
                label=f"{cls} definition",
                anchor=table.name,
                line=table.line,
                selector_kind="line_range",
                selector=str(table.line),
                quoted=quote,
                definition=table.comment,
                evidence_kind="definitional",
            ))

        # Denormalized copies: only on history/snapshot tables; a second
        # Customer from a copied column is the classic false class.
        if table.role == "history":
            for col in table.columns:
                if col.fk_table:
                    continue
                match = _copied_from(col, table, tables)
                if match:
                    other_table, other_col = match
                    candidates.append(_cand(table, 
                        kind="constraint",
                        label=f"{cls}.{col.name} (denormalized copy)",
                        anchor=f"{table.name}.{col.name}",
                        line=col.line,
                        selector=f"{table.name}.{col.name}",
                        quoted=_text(lines, col.line),
                        definition=(f"Copies {other_table.name}.{other_col.name} "
                                    f"({other_col.type}); lineage/grain copy, not a second "
                                    f"{pascal(other_table.name)} type."),
                        evidence_kind="structural",
                    ))
                    gaps.append(Gap("other", f"{table.name}.{col.name}",
                                    f"denormalized copy of {other_table.name}.{other_col.name} - kept as lineage, not a class",
                                    selector=f"{table.name}.{col.name}"))

    for cand in candidates:
        cand.extractor = origin_by_class.get(cand.label.split(".")[0], "ddl")
    gaps.extend(_fk_cycles(tables))
    return candidates, gaps


def _fk_cycles(tables: list[Table]) -> list[Gap]:
    """Report genuine multi-table FK cycles; self-referencing hierarchies are legal."""
    names = {t.name for t in tables}
    graph = {t.name: sorted({c.fk_table for c in t.columns
                             if c.fk_table in names and c.fk_table != t.name})
             for t in tables}
    cycles: dict[tuple, list[str]] = {}

    def walk(node: str, path: list[str]) -> None:
        for nxt in graph.get(node, []):
            if nxt == path[0] and len(path) > 1:
                key = tuple(sorted(path))
                cycles.setdefault(key, path + [nxt])
            elif nxt not in path:
                walk(nxt, path + [nxt])

    for name in graph:
        walk(name, [name])
    return [Gap("other", path[0], "foreign-key cycle: " + " -> ".join(path))
            for path in cycles.values()]


def _copied_from(col: Column, table: Table, tables: list[Table]) -> tuple[Table, Column] | None:
    for other in tables:
        if other.name == table.name:
            continue
        for candidate in other.columns:
            if (candidate.name == col.name and candidate.type == col.type
                    and not candidate.fk_table and not candidate.pk):
                return other, candidate
    return None
