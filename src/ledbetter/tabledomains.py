"""Ask the model what business domain(s) a table stores, from its schema.

Folder scope is a hint. This is an inference: a table is shown its name,
comment, keys, and columns, and the model proposes one or more domains — because
a denormalized roll-up may genuinely carry customer and supplier data in one row.
"""
from __future__ import annotations

import json
from pathlib import Path

from .llm_extract import (LLMOptions, parse_response, resolve_model,
                          run_resilient)
from .parsers import parse_ddl
from .store import Store

PROMPT_VERSION = "table-domain-v1"


def _prompt(table, columns: list[str]) -> str:
    return "\n".join([
        "<system>",
        "You classify database tables by the business domain whose data they store.",
        "Answer only from the schema supplied. A table may store more than one domain",
        "when it is denormalized or built for reporting.",
        "</system>",
        "<rules>",
        "1. Domain means business area: Customer, Supplier, Employee, Finance,",
        "   Inventory, Sales, Support, HR, Payroll, Logistics, or similar.",
        "2. Return one or more domains, most confident first.",
        "3. A reporting roll-up can legitimately return two domains.",
        "4. Do not infer from the file path; use the columns and comment.",
        "5. Return JSON inside <answer> tags.",
        "</rules>",
        "<table>",
        f"name: {table.name}",
        f"comment: {table.comment or ''}",
        f"primary_key: {', '.join(table.pk) if table.pk else ''}",
        "columns:",
        *[f"  - {column}" for column in columns[:40]],
        "</table>",
        '<output_format>{"domains":[{"name":"Customer","confidence":0.9,'
        '"reason":"..."}]}</output_format>',
        "<reminder>Return one JSON object inside <answer>...</answer>.</reminder>",
    ])


def infer(store: Store, options: LLMOptions, out_dir: str | Path,
          progress=None, max_tables: int = 20) -> dict:
    """One bounded call per table, up to the budget."""
    stats = {"tables": 0, "calls": 0, "inferred": 0, "errors": []}
    rows = list(store.conn.execute(
        """SELECT t.source_id, t.table_name, t.comment, s.uri, s.display_name
           FROM source_table t JOIN source s USING (source_id)
           ORDER BY s.display_name, t.table_name"""))
    stats["tables"] = len(rows)
    parsed_by_file: dict[str, dict] = {}

    for row in rows[:max_tables]:
        uri = row["uri"]
        try:
            if uri not in parsed_by_file:
                text = Path(uri).read_text(encoding="utf-8", errors="replace")
                tables, _ = parse_ddl(text, row["display_name"])
                parsed_by_file[uri] = {t.name: t for t in tables}
            table = parsed_by_file[uri].get(row["table_name"])
        except Exception as exc:  # noqa: BLE001 - a parse fault is not a domain claim
            stats["errors"].append(f"{row['table_name']}: {type(exc).__name__}")
            continue
        if table is None:
            continue
        columns = [f"{c.name} {c.type or ''} {c.comment or ''}".strip()
                   for c in table.columns]
        raw, error, _cached = run_resilient(_prompt(table, columns), options,
                                            out_dir, namespace=PROMPT_VERSION)
        stats["calls"] += 1
        if progress:
            try:
                progress(stats["calls"], min(len(rows), max_tables), row["table_name"])
            except Exception:  # noqa: BLE001
                pass
        if error:
            stats["errors"].append(f"{row['table_name']}: {error}")
            continue
        try:
            data = parse_response(raw)
        except Exception as exc:  # noqa: BLE001
            stats["errors"].append(f"{row['table_name']}: unparseable {exc}")
            continue
        domains = [item for item in (data.get("domains") or [])
                   if isinstance(item, dict) and str(item.get("name") or "").strip()]
        if domains:
            store.set_table_domains(row["source_id"], row["table_name"],
                                    domains[:3],
                                    f"llm:{resolve_model(options)}@{PROMPT_VERSION}")
            stats["inferred"] += 1
    return stats
