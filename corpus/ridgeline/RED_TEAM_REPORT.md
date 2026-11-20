# Red-team report — Ridgeline bundle

Date: 2026-11-09

## Bundle

44 files, 54 tables, five business schemas, six acquisition-era tables, three
email threads, four documents with definitions, a dbt model set, Oracle and SQL
Server exports, a stored procedure, Java/C# code, Jira exports, and malformed
edge files.

## Run result

```text
44 files registered
54 tables | 897 candidates | 443 spans | 54 definitions | 6 conflicts | 24 gaps
provenance PASS (897/897 cited)
```

## Findings

### F1 — SQL Server `GO` batches lost tables (fixed)

The SQL Server export split batches with `GO`. The parser stopped after the
first table, silently dropping `InvoiceLine`. Fixed by stripping standalone
`GO` lines before dialect parsing. Regression: `test_sql_server_go_batches_are_all_parsed`.

### F2 — Java and C# were fed to the Python parser (fixed)

Both extensions were classified as `code`, then handed to the Python AST parser,
producing two misleading gaps per file (“Python parse failed”). Fixed: non-Python
code receives one explicit gap: “no code extractor for .java/.cs; Python is the
only parsed language.” Regression: `test_non_python_code_gets_a_specific_gap`.

### F3 — Stored procedures reported a generic dialect failure (fixed)

`close_work_order.sql` produced “no supported SQL dialect parsed this file,” which
implies the file is malformed. It is valid Oracle. Fixed: procedures, functions,
and triggers now get “stored procedure/function/trigger: no table extraction.”
Regression: `test_stored_procedure_is_named_not_generic_parse_failure`.

### F4 — Markdown glossary tables are not extracted (open)

`edge/glossary_table.md` is a term/definition table, a common SharePoint shape.
The prose extractor sees no heading-per-term and emits a gap. This is the next
parser feature: table-aware glossary extraction with cell spans.

### F5 — Forwarded email definitions are skipped (open)

`forwarded_invoice_thread.mbox` contains definitions inside `>` quoted lines.
The email extractor intentionally ignores quoted text to avoid attributing a
prior message to the forwarder. Consequence: forwarded glossaries are invisible.
A future rule should parse quoted definitions and attribute them to the original
sender/date when available.

### F6 — Duplicate table names are kept, with a gap (accepted)

`customer` appears in `core.sql` and `edge/bom_customer.sql`; `job_master` appears
in `legacy_variants.sql` and the dbt model. Both are kept and a gap is emitted.
This is honest but the UI does not yet offer a merge/namespace decision.

### F7 — Edges are handled without crashes (pass)

- empty `.sql` → “parsed but produced no tables/models”
- broken `.yml` → “YAML parse failed”
- binary `.bin` → unknown/gap
- UTF-8 BOM `.sql` → parsed
- duplicate table → kept + gap
- no primary key → gap
- denormalized copy (`co_log.job_no`) → lineage gap, not a class

### F8 — Oracle and dbt inputs survive (pass)

Oracle `VARCHAR2`/`NUMBER`, named FKs, unique indexes, and dbt models with
`unique`/`not_null` tests all parse into candidates with spans.

## Known gaps after the bundle

1. Markdown/HTML glossary tables.
2. Quoted/forwarded email attribution.
3. Non-Python code extraction.
4. Jira/JSON ticket extraction (currently a catalog gap).
5. Duplicate-name namespace/merge UI.
6. Stored-procedure lineage (which tables it touches).
7. PDF/DOCX body extraction.

## Verdict

The bundle is doing its job: it found two real ingestion defects (F1, F2),
one misleading diagnostic (F3), and four product gaps. The pipeline did not
crash, did not invent evidence, and every candidate retained a citation.
