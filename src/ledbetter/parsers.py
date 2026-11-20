"""DDL and dbt parsers. Unknown syntax becomes a gap, never a crash."""
from __future__ import annotations

import logging

logging.getLogger("sqlglot").setLevel(logging.ERROR)

import re

import sqlglot
import yaml
from sqlglot import exp

from .model import Column, Table, Gap

DIALECTS = ("sqlite", "postgres", "mysql", "tsql", "duckdb", "spark")


def _lines(text: str) -> list[str]:
    return text.splitlines()


def _line_of(lines: list[str], pattern: str, start: int = 0) -> int:
    rx = re.compile(pattern, re.I)
    for i in range(max(start, 0), len(lines)):
        if rx.search(lines[i]):
            return i + 1
    return start + 1


def _table_block(lines: list[str], start: int) -> list[str]:
    """Lines from a CREATE statement to its closing `);` (1-based start)."""
    block, depth = [], 0
    for line in lines[start - 1:]:
        block.append(line)
        depth += line.count("(") - line.count(")")
        if depth <= 0 and re.search(r"\)\s*;?\s*$", line):
            break
    return block


def _preceding_comment(lines: list[str], start: int, table: str) -> str | None:
    collected = []
    i = start - 2
    while i >= 0 and lines[i].lstrip().startswith("--"):
        collected.append(lines[i].lstrip()[2:].strip())
        i -= 1
    collected.reverse()
    if not collected or len(collected) > 2:
        return None
    text = " ".join(x for x in collected if x)
    if not text:
        return None
    # A comment separated from the statement by a blank line is a file header,
    # not a description. An adjacent block belongs to the statement it precedes
    # even when it does not repeat the table name: "A party that buys goods from
    # us." is exactly the sentence a reviewer needs.
    detached = i + 1 < start - 1 and any(
        not lines[j].strip() for j in range(i + 1, start - 1))
    if detached and table.lower() not in text.lower() and "table" not in text.lower():
        return None
    return text


def _trailing_comment(line: str) -> str | None:
    idx = line.find("--")
    if idx < 0:
        return None
    text = line[idx + 2:].strip()
    return text or None


def _enum_values(check_sql: str) -> list[str]:
    m = re.search(r"\bIN\s*\((.*?)\)", check_sql, re.I | re.S)
    if not m:
        return []
    return re.findall(r"'([^']*)'", m.group(1))


def parse_ddl(text: str, source: str = "") -> tuple[list[Table], list[Gap]]:
    text = text.lstrip("\ufeff")
    text = re.sub(r"(?im)^\s*GO\s*(?:\d+)?\s*$", "", text)
    statements = None
    for dialect in DIALECTS:
        try:
            statements = sqlglot.parse(text, read=dialect)
            break
        except Exception:
            continue
    if statements is None:
        if re.search(r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:PROCEDURE|FUNCTION|TRIGGER)\b",
                     text, re.I):
            return [], [Gap("other", source,
                            "stored procedure/function/trigger: no table extraction")]
        return [], [Gap("other", source, "no supported SQL dialect parsed this file")]

    lines = _lines(text)
    tables: list[Table] = []
    gaps: list[Gap] = []
    unique_indexes: dict[str, list[tuple[list[str], int]]] = {}

    for stmt in statements:
        if not isinstance(stmt, exp.Create):
            continue
        kind = str(stmt.args.get("kind") or "").upper()
        if kind == "INDEX":
            if stmt.args.get("unique") and isinstance(stmt.this, exp.Index):
                idx = stmt.this
                target = idx.args.get("table")
                if isinstance(target, exp.Table):
                    cols = []
                    params = idx.args.get("params")
                    for ordered in (params.args.get("columns") or []) if params else []:
                        column = ordered.this if isinstance(ordered, exp.Ordered) else ordered
                        if isinstance(column, exp.Column):
                            cols.append(column.name)
                    if cols:
                        line = _line_of(lines, rf"CREATE\s+UNIQUE\s+INDEX\s+[\[\"`]?{re.escape(idx.name)}")
                        unique_indexes.setdefault(target.name, []).append((cols, line))
            continue
        if kind not in ("TABLE", "VIEW"):
            continue
        node = stmt.this
        table_expr = node.this if isinstance(node, exp.Schema) else node
        if not isinstance(table_expr, exp.Table) or not table_expr.name:
            continue
        name = table_expr.name
        start = _line_of(lines, rf"CREATE\s+(OR\s+REPLACE\s+)?{kind}\s+(IF\s+NOT\s+EXISTS\s+)?"
                                rf"[\[\"`]?(?:\w+\.)?[\[\"`]?{re.escape(name)}")
        block = _table_block(lines, start)
        table = Table(
            name=name,
            line=start,
            origin="ddl",
            is_view=(kind == "VIEW"),
            comment=_preceding_comment(lines, start, name),
        )

        if isinstance(node, exp.Schema):
            for item in node.expressions:
                if isinstance(item, exp.ColumnDef):
                    table.columns.append(_column(item, block, start))
                elif isinstance(item, exp.PrimaryKey):
                    table.pk = [c.name for c in item.expressions]
                elif isinstance(item, exp.ForeignKey):
                    _table_fk(item, table)
                elif isinstance(item, exp.UniqueColumnConstraint):
                    columns = []
                    if isinstance(item.this, exp.Schema):
                        columns = [c.name for c in item.this.expressions]
                    elif isinstance(item.this, exp.Identifier):
                        columns = [item.this.name]
                    table.unique.append((columns, start))
                elif isinstance(item, exp.Check):
                    table.checks.append((item.sql(dialect="sqlite"), start))
                elif isinstance(item, exp.Constraint):
                    for inner in item.expressions:
                        if isinstance(inner, exp.PrimaryKey):
                            table.pk = [c.name for c in inner.expressions]
                        elif isinstance(inner, exp.ForeignKey):
                            _table_fk(inner, table)
                        elif isinstance(inner, exp.UniqueColumnConstraint):
                            cols = ([c.name for c in inner.this.expressions]
                                    if isinstance(inner.this, exp.Schema) else [])
                            if cols:
                                table.unique.append((cols, start))

        if not table.pk:
            pk_cols = [c.name for c in table.columns if c.pk]
            table.pk = pk_cols
        if not table.columns and kind == "TABLE":
            gaps.append(Gap("other", name, "table parsed with no columns"))
        tables.append(table)

    for table_name, entries in unique_indexes.items():
        target = next((t for t in tables if t.name == table_name), None)
        if target is None:
            gaps.append(Gap("other", table_name,
                            "unique index references a table that was not parsed"))
        else:
            target.unique.extend(entries)
    return tables, gaps


def _column(item: exp.ColumnDef, block: list[str], table_line: int) -> Column:
    name = item.name
    type_sql = item.args.get("kind").sql() if item.args.get("kind") else "UNKNOWN"
    line = _line_of(block, rf"^\s*[\[\"`]?{re.escape(name)}[\]\"`]?\s+\S") + table_line - 1
    col = Column(name=name, type=type_sql, line=line)
    raw = block[line - table_line] if 0 <= line - table_line < len(block) else ""
    col.comment = _trailing_comment(raw)

    for constraint in item.constraints:
        kind = constraint.args.get("kind")
        if isinstance(kind, exp.PrimaryKeyColumnConstraint):
            col.pk = True
        elif isinstance(kind, exp.NotNullColumnConstraint):
            col.nullable = False
        elif isinstance(kind, exp.UniqueColumnConstraint):
            col.unique = True
        elif isinstance(kind, exp.Reference):
            m = re.search(r"REFERENCES\s+[\[\"`]?([\w.]+)[\]\"`]?\s*(?:\(([^)]*)\))?",
                          kind.sql(dialect="sqlite"), re.I)
            if m:
                col.fk_table = m.group(1).split(".")[-1]
                col.fk_column = (m.group(2) or "").strip().split(",")[0].strip() or None
        elif isinstance(kind, exp.CheckColumnConstraint):
            sql = kind.this.sql(dialect="sqlite")
            col.checks.append((sql, line))
            col.enum_values = _enum_values(sql)
    return col


def _table_fk(item: exp.ForeignKey, table: Table) -> None:
    cols = [c.name for c in item.expressions]
    ref = item.args.get("reference")
    if not isinstance(ref, exp.Reference):
        return
    target = ref.this
    target_name = target.name if isinstance(target, exp.Table) else str(target)
    target_cols = []
    if isinstance(target, exp.Schema):
        target_cols = [c.name for c in target.expressions]
        target_name = target.this.name if isinstance(target.this, exp.Table) else target_name
    for i, col_name in enumerate(cols):
        col = next((c for c in table.columns if c.name == col_name), None)
        if col:
            col.fk_table = target_name
            col.fk_column = target_cols[i] if i < len(target_cols) else None


def parse_dbt(text: str, source: str = "") -> tuple[list[Table], list[Gap]]:
    text = text.lstrip("\ufeff")
    try:
        doc = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        return [], [Gap("other", source, f"YAML parse failed: {exc.__class__.__name__}")]
    if not isinstance(doc, dict):
        return [], [Gap("other", source, "YAML root is not a mapping")]
    if "models" not in doc:
        return [], [Gap("other", source, "YAML is not a dbt model file")]

    models = doc.get("models") or []
    if not isinstance(models, list):
        return [], [Gap("other", source, "dbt 'models' is not a list")]

    lines = _lines(text)
    tables, gaps = [], []
    for model in models:
        if not isinstance(model, dict) or not model.get("name"):
            gaps.append(Gap("other", source, "model entry has no name"))
            continue
        name = str(model["name"])
        line = _line_of(lines, rf"^\s*-\s*name:\s*[\"']?{re.escape(name)}\b")
        table = Table(name=name, line=line, origin="dbt",
                      comment=(model.get("description") or None))
        for col in model.get("columns") or []:
            if not isinstance(col, dict) or not col.get("name"):
                continue
            tests = col.get("data_tests") or col.get("tests") or []
            names = []
            for test in tests:
                if isinstance(test, str):
                    names.append(test)
                elif isinstance(test, dict):
                    names.extend(test.keys())
            table.columns.append(Column(
                name=str(col["name"]),
                type=str((col.get("data_type") or "UNKNOWN")),
                line=_line_of(lines, rf"^\s*-\s*name:\s*[\"']?{re.escape(str(col['name']))}\b", line),
                comment=(col.get("description") or None),
                unique=("unique" in names),
                nullable=("not_null" not in names),
            ))
        tables.append(table)
    return tables, gaps
