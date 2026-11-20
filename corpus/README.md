# Corpus

Put the customer's exported files here. Ledbetter never fetches; the folder is the input.

```
corpus/
  schema/        DDL, information_schema JSON/CSV, dbt YAML, ORM models
  documents/     DOCX, PDF, MD, TXT, HTML
  email/         MBOX, EML, MSG
  tickets/       Jira/ADO CSV or JSON
  code/          PY, CS, JAVA, SQL, TS, proto, GraphQL
  glossaries/    XLSX, CSV, SKOS/Turtle, JSON
  samples/       optional CSV/JSON samples
  manifest.yaml  optional: owner, date range, source system, scope, PII flags
```

A plain folder works. A manifest upgrades guessing into declaration. See `../DISCOVER.md`.

## Fixtures in this repo

- `sample/` — the minimal P0 acceptance fixture (one DDL file, one definitions file).
- `harborline/` — a synthetic freight-forwarder corpus across DDL, dbt, documents,
  email, tickets, code, glossary, and samples. Its consistency contract and three
  deliberate disagreements are documented in `../harborline_README.md`; run
  `../tests/test_corpus_harborline.py` to see it exercised end to end.
