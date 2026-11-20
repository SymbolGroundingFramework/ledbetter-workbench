# The input contract

**Status: current.** What the workbench accepts, what it does with each format,
and what it refuses. The whole contract is: *the customer exports files; the
workbench reads them.*

## 1. Files in, nothing else

Ledbetter does **not**:

- connect to a database;
- fetch email, Jira, Confluence, Slack, or SharePoint;
- hold credentials or connection strings;
- call a SaaS API;
- schedule a crawl.

The customer exports what they want analyzed. A plain folder is enough; an
optional manifest adds declared scope.

```
customer-corpus/
  schema/         DDL, information_schema dumps, dbt YAML, ORM models
  documents/      .md, .txt, .html, .pdf (text), .docx text
  email/          .mbox, .eml
  tickets/        Jira / Azure DevOps CSV or JSON exports
  code/           .py, .cs, .java, .ts, .js, .go, .rb, .php, .sql, and more
  procs/          stored procedures (T-SQL, PL/SQL)
  glossaries/     .csv, .xlsx, .json, .ttl
  samples/        optional CSV/JSON data samples
  manifest.yaml   optional: context (bounded context), owner, scope
```

`manifest.yaml` is read for one declared field: `context`, the bounded context
the folder belongs to. Everything else is inferred from the folder layout
(`systems/<unit>/departments/<domain>/`) and the files themselves.

## 2. What each format contributes

| Kind | Formats | What is extracted |
|---|---|---|
| **Schema** | `.sql` DDL, `information_schema` JSON/CSV, dbt YAML | tables, columns, types, keys, FKs, CHECKs, uniques, comments, views |
| **Code** | 22 languages incl. `.py`, `.cs`, `.java`, `.ts`, `.js`, `.go`, `.rb`, `.php` | types, fields, doc comments, and **method-body guard rules** |
| **Stored procedures** | T-SQL, PL/SQL | reads, writes, lineage, and conditional guard rules |
| **Documents** | `.md`, `.txt`, `.html`, `.pdf` (text layer), `.docx` text | definitions, prose rules, is-a statements, part-of statements |
| **Email** | `.mbox`, `.eml` | definitions, decisions, rationale, disagreement |
| **Tickets** | Jira/ADO JSON or CSV | decisions, acceptance criteria, rationale |
| **ETL specs** | SSIS, ADF, Matillion, Informatica, Talend, Pentaho, Airbyte | source → target lineage |
| **SQL** | CTAS, INSERT…SELECT, MERGE, dbt refs | table and column lineage |
| **Glossaries** | XLSX, CSV, SKOS/Turtle, JSON | existing terms and definitions, as a baseline |

Scanned PDFs (image-only), archives other than the supported set, and binary
containers become **explicit gaps**, not silent skips.

## 3. What the run produces

```
out/register.yaml        the candidate register
out/coverage.md          what was read, what was skipped
out/gap-report.md        what the run could not do, and why
out/export/              every projection, plus loss-report.md and dataset.ttl
```

Every candidate carries a span: `table.column`, `file:line`, `message-id`, or a
paragraph locator, plus a verified quotation.

## 4. Commands

```powershell
lb --db studio.db init
lb --db studio.db ingest C:\corpus\customer
lb --db studio.db discover --out out
lb --db studio.db report --out out
```

`discover` uses the model when `OPENROUTER_KEY` resolves; pass `--no-llm` for the
deterministic-only run. A manifest is picked up automatically when it sits in the
corpus folder; there is no `--manifest` flag.

## 5. What the run refuses to do

- Assert an ontology relationship from a foreign key alone. A foreign key is
  evidence for a relationship; it is not one.
- Treat a CHECK constraint as a business rule. It is a fragment.
- Invent a definition, a rule, or a hierarchy when the corpus does not state one.
  Unsupported items become gaps.
- Merge conflicting definitions silently. Every disagreement becomes a conflict
  row with holders and dates.
- Claim completeness. `gap-report.md` and `loss-report.md` are the honest
  boundary, and export refuses to write an empty loss report.

## 6. Security and privacy

- **Local-only** processing. The one outbound path is the model call, which is
  the default when a key resolves; `--no-llm` makes the run fully offline.
- **No credentials.** There is nothing to steal because the app never holds a
  connection secret.
- **User-controlled scope.** The customer decides which files to provide; the app
  records exactly what it received, with hashes.
- **PII.** Email and samples can carry PII. `lb privacy` scans with masking, and
  `lb export --redact` redacts at projection time with a declared loss.
  Redaction is a projection measure, not a guarantee for the store.
- **Air-gap.** The whole deterministic pass works offline.

## 7. Limits worth stating up front

- **Office and scanned documents**: text PDFs are read; image-only PDFs, some
  `.docx` bodies, and spreadsheets outside the glossary path become gaps.
- **Dialect coverage**: DDL parsing handles common T-SQL, PostgreSQL, MySQL,
  Oracle, and ANSI forms; an unsupported dialect form becomes a gap.
- **Scale**: verified to roughly 25k rows and a few thousand files.
- **Entity resolution** on records is out of scope: deciding two records are the
  same person is record linkage, not ontology.
