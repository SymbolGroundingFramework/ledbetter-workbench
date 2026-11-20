# LEDBETTER WORKBENCH — BUILD PLAN (P0)

> **Status: historical build log.** The plan below records how P0 was built; the product has moved well beyond it. Current state: [CAPABILITIES.md](CAPABILITIES.md).


**Status:** P0 core built 2026-11-09 — all ten acceptance tests pass (`py -3.12 -m pytest`). P1 deterministic core built: Markdown/email definitions, conflict rows, steward candidates, glossary reconciliation. LLM engine built: opt-in `--llm` through the vendored `llm_wrapper.py` (local llama.cpp by default), quote-validated proposals only. Provenance gate built: every candidate must carry source, locator, and exact quote; `--strict` exits 2 on violation. Conflict rulings built: A/B governs, split, supersede with `valid_until`, scope-partition with declared domains, and defer — each writing a `review_event` with actor, rationale, and scope. P2 exporters built: SKOS, OWL (candidate/accepted), SHACL, Cypher, SQLite, JSON-LD, and CSV, with a mandatory declared-loss report. P3 local web UI built: `lb serve` renders sources, candidates with evidence, conflicts, the six-ruling form, export, and the executive brief. Bulk review built: filter a set, accept/reject/reset with a named actor, and undo through a compensating review event. Alignment Pack built: profile registration, per-candidate mapping rows with match/status/reviewer, coverage and unresolved classes, and a versioned YAML pack with declared loss. Drift/CI built: every discover keeps a run snapshot; `lb diff`/`lb ci` classify added, removed, renamed, retyped, definition, and standing changes, and exit 2 on a configured breach. Baseline glossary import built: new and conflicting terms become definition claims with cell-level provenance; matched terms are untouched. Local RBAC built: PBKDF2 users, signed sessions, viewer/reviewer/admin gates on the HTTP mutation surface, and actor-attributed review events. P2 breadth partly closed: XLSX review pack and `lb validate` (SHACL conformance, exit 3 on violation) are built. PII pass built: masked corpus scan plus opt-in export redaction with declared loss. Packaging built: `build_exe.ps1` produces a one-folder `dist/lb/lb.exe`; the frozen executable passed ingest → discover → report → export with bundled schema, templates, and LLM wrapper. Python code extraction built: classes, docstrings, and enum values become candidates with `file:line` spans; syntax errors become gaps. Domain inference built: a proposal needs two independent signals, and tables/candidates are scoped to the inferred domain; operator documentation lives in `USER_GUIDE.md` and `DEPLOYMENT.md`. Edge-case hardening built: 16 additional tests cover empty/malformed/binary/deleted inputs, atomic batch review, safe login redirects, duplicate table provenance, and bad CSV/JSON handling; malformed input becomes a gap, not a crash. Ontology edge hardening built: Unicode/plural term folding, placeholder-definition rejection, duplicate glossary rows as conflicts, same-holder revisions marked informational, FK-cycle detection, 3-way junction classification, and guards against ambiguous supersede and split collisions. Identifier-variant matching built: `lb similar` and `/similarity` canonicalize abbreviations, fold warehouse prefixes, and use same-table/FK/source context to propose pairs without merging. Key identification built: composite PKs, named composite FKs, table UNIQUE, unique indexes, and dbt unique/not_null tests are extracted into annotated properties and constraint candidates. First-run usability built: empty-state onboarding, in-UI ingest/discover for reviewers, paginated candidates with totals, downloadable export artifacts, and an Apache-2.0 LICENSE file. Column semantics built: one LLM call per table with every column in context names business purposes, and shared purposes become probable matches; UTF-8 BOM inputs are now parsed. Large-input handling added: ZIP/TAR expansion with traversal rejection, streamed MBOX parsing, 64 MB text-file guard, and explicit 24k-character LLM truncation gaps; true chunking remains open. Format flexibility added: unknown text is sniffed as a document, HTML is converted to Markdown, PDF/Office containers become explicit gaps, and `EXTENDING.md` documents the extension recipe. Offline semantic verification added: rdflib/SPARQL/SHACL/SKOS/OWL checks run without a triplestore and caught a dangling junction-class domain in the OWL export. Export semantics tightened: SQL types persist in `column_type`, datatype properties emit XSD ranges, the custom vocabulary is declared as OWL annotation properties, and SKOS declares top concepts. Synthetic multi-source corpus added at `corpus/harborline/` and covered by a regression test. Deferred: ZIP input, manifest declarations, column defaults, dbt tests/refs, view modeling, CSV profiling, code AST, domain inference.
**Rule:** the design docs are the contract. If code disagrees with `SPEC.md` or `DISCOVER.md`, the docs win until the author rules.

---

## 1. P0 goal

A local, file-in-only vertical slice:

> **folder of DDL/dbt files → schema graph → table-role classification → candidate register → coverage report → SQLite store**

No GUI. No LLM. No network. No downloader. No model compiler yet.

This is the first honest artifact: it can be run on a named corpus and inspected.

---

## 2. In scope

1. **CLI:** `lb ingest <folder>`, `lb discover`, `lb report`.
2. **Corpus registrar:** walk a folder or ZIP; hash every file; record path, size, kind, source folder; optional manifest.
3. **Format detection:** manifest → extension → magic bytes → structural probe → semantic probe → `unknown`.
4. **DDL parser:** use `sqlglot` (or a dialect-aware parser) to extract tables, columns, types, PK/FK/unique/check/default, comments, views.
5. **dbt parser:** `dbt_project.yml` / `schema.yml` models, columns, descriptions, tests, refs.
6. **Table-role classifier:** entity, reference/code, junction, history/event, audit/log, view/projection, config, fact/dimension, queue/outbox.
7. **Candidate generator:**
   - class candidate per entity/reference table;
   - property candidate per column;
   - relation candidate per FK and junction;
   - constraint candidate per CHECK/unique/enum;
   - definition candidate per comment/description.
8. **Evidence:** every candidate cites `table.column` or `file:line`.
9. **Store:** SQLite; reuse `schema.sql` (trim to P0 tables if needed).
10. **Outputs:** `register.yaml`/`.json`, `coverage.md`, `gap-report.md`.
11. **Tests:** sample corpus under `corpus/sample/`; CLI and parser tests.

---

## 3. Out of scope for P0

- GUI / local web UI.
- Model compiler / ModelPlan.
- LLM calls.
- Prose/email extraction.
- Profiling / data samples.
- Code AST parsing.
- SKOS/OWL/SHACL exporters.
- Review queue / standing ladder.
- Network, credentials, live DB introspection.

Those are P1+.

---

## 4. Acceptance tests

1. `lb ingest corpus/sample` registers `acme_schema.sql` and `definitions.md`, with hashes.
2. `lb discover` emits at least one class candidate per table, one property per column, one relation per FK.
3. Every candidate has a span (`acme_schema.sql:line` or `table.column`).
4. The `category` table is classified as a reference/taxonomy candidate, not an entity class per row.
5. `product_category` is classified as a junction, not a class.
6. `status` columns become enum/constraint candidates, not classes.
7. `order_customer_snapshot.cust_name` is flagged as a denormalized copy candidate (grain/lineage), not a second `Customer`.
8. `lb report` writes `coverage.md` and `gap-report.md`.
9. Unknown file types are recorded as `kind=unknown` and listed in the GapReport.
10. `py -3.12 -m pytest` passes.

---

## 5. Layout

```text
C:\ledbetter\
  README.md                 package index
  DISCOVER.md               input contract
  PRODUCT_DESCRIPTION.md    product definition
  SPEC.md                   technical contract
  DECISIONS.md              authority record
  WHITE_PAPER.md            customer narrative
  WIREFRAMES.md             layout contract
  screens/                  v1, v2
  schema.sql                full type-layer DDL
  src/ledbetter/            package
    cli.py                  `lb`
    __main__.py
  tests/                    pytest
  corpus/
    sample/                 acme_schema.sql, definitions.md
  pyproject.toml
  BUILD_PLAN.md             this file
```

---

## 6. Milestones

| Milestone | Deliverable | Done when |
|---|---|---|
| **M0** | Workspace scaffold | `lb --version`, pytest collects |
| **M1** | Corpus registrar | `lb ingest` hashes and lists files |
| **M2** | DDL/dbt parser | schema graph with tables/columns/FKs |
| **M3** | Table roles + candidates | class/property/relation/constraint rows |
| **M4** | Store + reports | SQLite + `register.yaml` + `coverage.md` + `gap-report.md` |
| **M5** | Tests | sample corpus passes all acceptance tests |

---

## 7. First commands

```powershell
cd C:\ledbetter
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
lb --version
lb ingest corpus/sample
lb discover
lb report
py -3.12 -m pytest
```

If the venv is not used, set `PYTHONPATH=src` for the CLI and tests.

---

## 8. Store (P0)

Use the full `schema.sql` where possible. P0 needs at least:

- `source` — registered file, hash, kind, owner, captured_at;
- `artifact_span` — file/line or table/column;
- `type_candidate` — class/property/relation/constraint/definition;
- `candidate_evidence` — candidate ↔ span;
- `gap_item` — unknown/unparsed/ambiguous.

The full schema can wait for P1/P2 tables; do not block P0 on it.

---

## 9. Risks

- **DDL dialect variance.** `sqlglot` covers many; unknown syntax becomes a gap, not a crash.
- **File detection.** Extension lies; use layered detection.
- **Table-role rules.** Start conservative; false class candidates are worse than gaps.
- **Scope creep.** No GUI, no LLM, no model compiler in P0.
- **Synthetic corpus bias.** Add a real public schema (Chinook/Northwind) after the sample.

---

## 10. Next after P0

P1: profiling (optional samples), code AST, prose/email definitions, conflicts, domains, baseline glossary.
P2: Model compiler, ModelPlan, draft OWL/SKOS/SHACL, exceptions.
P3: GUI, Candidate Explorer, Bulk Review, Alignment, Governance.
P4: packaging, query pack, multi-user.

---

## 11. Atlas case-study extension (2026-11-10)

- `corpus/atlas/` — 30 tables, ~191k rows, eight systems, six business units,
  documents, code, email, and tickets.
- SQLite profiling: candidate keys, null/distinct profiles, and value sets.
- Dictionary grounding: public Synapedia snapshots, private namespace entries,
  ghosts, and term links.
- `ONTOLOGY_LOGIC.md` and `CASE_STUDY.md` document the end-to-end behavior and
  the observed limits.
