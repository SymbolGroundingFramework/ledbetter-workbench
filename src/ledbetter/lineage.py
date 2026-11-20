"""Tool-agnostic data lineage: read the SQL, not the ETL product.

SSIS is legacy; its successors (dbt, Spark SQL, Azure Data Factory, stored
procedures, warehouse tasks) mostly agree on one thing: the transformation is
written as SQL. So the durable capability is not a `.dtsx` parser, it is a
statement-level lineage extractor over SQL text, with a small accommodation for
dbt's `ref()`/`source()` templates.

Each edge says "this target is written from these sources", which is a *business
lineage* observation, not a semantic claim about what the columns mean.
"""
from __future__ import annotations

import logging

logging.getLogger("sqlglot").setLevel(logging.ERROR)

import re

import sqlglot
from sqlglot import exp

_REF = re.compile(r"\{\{\s*ref\(\s*['\"]([^'\"]+)['\"]\s*\)\s*\}\}")
_SOURCE = re.compile(
    r"\{\{\s*source\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"]\s*\)\s*\}\}")


def _clean(sql: str) -> str:
    """dbt templates are not SQL; replace ref('x') and source('s','t') with names."""
    text = _SOURCE.sub(lambda m: f"{m.group(1)}.{m.group(2)}", sql)
    return _REF.sub(lambda m: m.group(1), text)


def _bare(node) -> str:
    """Qualified table name without alias or column list."""
    if isinstance(node, exp.Schema):
        node = node.this
    if isinstance(node, exp.Table):
        return ".".join(part for part in (node.catalog, node.db, node.name) if part)
    return (node.sql(dialect="").strip() if node is not None else "")


def _tables(node) -> list[str]:
    names = []
    for table in node.find_all(exp.Table):
        name = _bare(table)
        if name and name not in names:
            names.append(name)
    return names


def extract(sql: str, model_name: str | None = None, dialect: str | None = None) -> list[dict]:
    """Lineage edges, or nothing. Dialect quirks are not a run-level failure."""
    try:
        return _extract(sql, model_name=model_name, dialect=dialect)
    except Exception:  # noqa: BLE001 - unparseable SQL makes no claim
        return []


def _extract(sql: str, model_name: str | None = None, dialect: str | None = None) -> list[dict]:
    """Source -> target edges found in one SQL text.

    ``model_name`` names the target when the text is a bare SELECT, which is how
    dbt models and many ADF/Spark steps are written: the file is the target.
    """
    if not (sql or "").strip():
        return []
    text = _clean(sql)
    edges: list[dict] = []
    try:
        statements = sqlglot.parse(text, read=dialect)
    except Exception:  # noqa: BLE001 - unparseable SQL is not a lineage claim
        return []

    for statement in statements:
        if statement is None:
            continue
        target = None
        kind = None
        body = statement

        if isinstance(statement, exp.Insert):
            target = statement.this
            kind = "insert"
            body = statement.expression
        elif isinstance(statement, exp.Create) and (statement.kind or "").upper() == "TABLE":
            target = statement.this
            kind = "ctas"
            body = statement.expression
        elif isinstance(statement, exp.Merge):
            target = statement.this
            kind = "merge"
            body = statement

        if target is None:
            if model_name and isinstance(statement, (exp.Select, exp.Union)):
                target = exp.to_table(model_name)
                kind = "model"
                body = statement
            else:
                continue

        target_name = _bare(target)
        for source in _tables(body):
            if source == target_name:
                continue
            edges.append({
                "target": target_name,
                "source": source,
                "kind": kind,
                "sql": statement.sql(dialect="")[:400],
            })
    return edges


def extract_columns(sql: str, model_name: str | None = None,
                    dialect: str | None = None) -> list[dict]:
    """Column-level movement for INSERT ... SELECT and CREATE TABLE AS SELECT.

    Only unambiguous column expressions are claimed; functions and expressions
    are skipped rather than guessed.
    """
    if not (sql or "").strip():
        return []
    text = _clean(sql)
    edges: list[dict] = []
    try:
        statements = sqlglot.parse(text, read=dialect)
    except Exception:  # noqa: BLE001 - unparseable SQL makes no claim
        return []

    for statement in statements:
        if isinstance(statement, exp.Insert):
            kind = "insert"
            target = statement.this
            body = statement.expression
        elif isinstance(statement, exp.Create) and (statement.kind or "").upper() == "TABLE":
            kind = "ctas"
            target = statement.this
            body = statement.expression
        else:
            continue
        if body is None or not hasattr(body, "expressions"):
            continue

        target_table = _bare(target)
        target_columns: list[str] = []
        if isinstance(target, exp.Schema):
            target_columns = [column.name for column in target.expressions]
        source_tables = _tables(body)
        single_source = source_tables[0] if len(source_tables) == 1 else ""
        aliases = {}
        for table in body.find_all(exp.Table):
            if table.alias:
                aliases[table.alias_or_name] = _bare(table)

        for index, expression in enumerate(body.expressions):
            target_column = (target_columns[index] if index < len(target_columns)
                             else (expression.alias_or_name or ""))
            if not target_column:
                continue
            columns = list(expression.find_all(exp.Column))
            if len(columns) != 1:
                continue
            column = columns[0]
            source_column = column.name
            source_table = aliases.get(column.table, column.table or single_source)
            if source_table and source_table not in source_tables and single_source:
                source_table = single_source
            if not source_table:
                continue
            edges.append({"source_table": source_table,
                          "source_column": source_column,
                          "target_table": target_table,
                          "target_column": target_column,
                          "kind": f"column:{kind}",
                          "sql": statement.sql(dialect="")[:300]})
    unique = {(e["source_table"], e["source_column"], e["target_table"],
               e["target_column"]): e for e in edges}
    return list(unique.values())
