# Extending the Workbench

No tool anticipates every export format. The Workbench is built so an unknown
file never stops a run, and so adding a format is a local, testable change.

## The posture

1. **Unknown is a gap, not a crash.** A file that cannot be classified is
   registered as `kind=unknown` and listed in the GapReport.
2. **Sniff before believing an extension.** Unknown extensions get a text/binary
   probe; PDF, ZIP/OOXML, and legacy OLE get explicit container gaps.
3. **Every extracted fact keeps a span.** `file:line`, `table.column`, row, or
   message id — or it is not a candidate.
4. **Proposals are not assertions.** A parser or LLM may propose; review and
   conflict detection decide.
5. **Open formats, no lock-in.** A fork or local patch can replace one parser
   without touching the store, exports, or UI.

## Where formats are wired

| Stage | File |
|---|---|
| Extension map + magic/text sniffing | `src/ledbetter/ingest.py` (`EXT_KIND`, `detect_kind`) |
| DDL and dbt parsers | `src/ledbetter/parsers.py` |
| Prose (Markdown/TXT) | `src/ledbetter/prose.py` |
| Email (.eml/.mbox) | `src/ledbetter/emailx.py` |
| Python AST | `src/ledbetter/codex.py` |
| HTML → Markdown | `src/ledbetter/htmltext.py` |
| CSV/XLSX glossaries | `src/ledbetter/glossary.py` |
| Routing | `src/ledbetter/pipeline.py` (`run_discover`) |

## Add a format — the recipe

Example: DOCX.

1. **Classify it.** Add `.docx` handling in `detect_kind` (it is already mapped
   to `document`), or add a new source kind in `schema.sql` if the parser needs
   its own lane.
2. **Write a parser.** It should return rows with exact spans:
   - structural files → `Table` / `Column` objects (`model.py`);
   - prose → `Definition(term, definition, holder, line, asserted_at, ...)`;
   - anything else → `Candidate(kind=..., label=..., selector=..., quoted=...)`.
3. **Route it.** Add a branch in `run_discover` before the generic text read.
   For container formats, inspect magic bytes first and emit a `Gap` rather than
   decoding binary as text.
4. **Test it.** Add a fixture and tests to `tests/`; include an empty, malformed,
   and oversized case. Assert the gap path, not just the happy path.
5. **Update docs.** Add the format to `USER_GUIDE.md`, the loss report if it
   affects projections, and `ACCEPTANCE.md` if it changes a claim.

## Current supported formats

| Format | Extraction |
|---|---|
| `.sql` DDL, views | tables, columns, PK/FK/UNIQUE/CHECK, unique indexes, comments |
| dbt `.yml` | models, columns, descriptions, `unique`/`not_null` tests |
| `.md`, `.txt` | headings + definition blocks; definitional sentences |
| `.html`, `.htm` | converted to Markdown, then prose extraction |
| `.eml`, `.mbox` | definitional sentences, holder, date (streamed) |
| `.py` | classes, docstrings, enum values |
| `.csv`, `.tsv`, `.xlsx` | glossary reconciliation/import (CSV/XLSX) |
| `.zip`, `.tar`, `.tgz`, `.tar.bz2`, `.tar.xz` | expanded safely, members registered |
| anything with a readable text body | sniffed as `document` and passed to prose |

## Explicitly unsupported (becomes a gap)

- PDF (`.pdf`) — no text extraction yet.
- DOCX/XLSX/PPTX as prose — Office containers are detected and refused as
  prose; XLSX is supported only through the glossary import path.
- Legacy `.doc`/`.xls`/`.ppt` (OLE) — refused.
- Unknown binary files — `kind=unknown`.
- Nested archives inside an archive — the inner archive is registered but not
  expanded.

## What does not exist yet

There is no runtime plugin loader. Adding a format means editing the package and
running the tests. If third-party parsers become a requirement, the natural seam
is a registry keyed by source kind, called from `run_discover`; the store and
export contracts already accept arbitrary candidates.
