# APP CONCEPT — "the bridge layer": schema/SME/email → governed candidate ontology

**Status:** historical brainstorm · 2026-11-05 · Naming authority is `DECISIONS.md` (D1, D12): Ledbetter Workbench → Studio (Discover · Model · Govern) + Compiler. The Collector is retired.

---

## 1. The one-line concept

**A Windows CLI + GUI app that extracts the ontology a company already has — buried in DDL, essays, ETL code, dashboards, and years of email — and returns it as evidence-backed candidates you can review, govern, and export to every standard format.** "Your mess → governed candidates → open exports, in hours, on your laptop."

## 2. What goes in (inputs)

**A. Structure (the written-down-but-unrecorded ontology)**
- DDL files: Postgres / MySQL / SQLite / SQL Server — tables, columns, PK/FK, **CHECK constraints, enums, and `COMMENT`s** (column comments are often the only written definition a company has)
- YAML: dbt models, ORMs (SQLAlchemy/JPA/Django class definitions), config-as-schema
- Live SQLite/DuckDB files; `information_schema` dumps
- **ETL/SQL code** (dbt SQL, stored procedures) — *the mappings live in ETL and die there*: mine them back out
- BI/dashboard metadata: LookML, dbt metrics, Power BI — dashboard definitions are the *de facto* semantic layer, already written

**B. Prose (the said-out-loud ontology)**
- Essays, white papers, notes, design docs, Confluence/Notion exports, wiki dumps
- Data dictionaries and glossary spreadsheets (CSV/XLSX — where most companies' "ontology" actually lives)
- Policy manuals, runbooks, standards docs, post-mortems/AARs

**C. Communications (the tribal knowledge — the differentiator)**
- **Email threads** (.eml / .mbox / Outlook+M365 exports) across *years* between architects and SMEs
- Chat exports (Teams/Slack JSON), meeting transcripts
- What these uniquely carry: *decisions* ("as of 2023 we agreed active means…"), *naming rationale* ("we called it X because…"), *disagreements with holders*, *unanswered questions* (→ competency-question candidates), and **who answers definition questions = your de facto stewards** (authority discovery from social evidence)

**D. Vocabulary & prior art (for tethering and diffing)**
- Existing OWL/SKOS/CSV/YAML glossaries; legacy source-to-target mapping spreadsheets; data-catalog exports (DataHub/OpenMetadata)
- The compiled UMS ledger (prose + tabular lanes) — the pipeline's own output becomes an input

**E. Optional later:** OpenAPI specs (entity/endpoint candidates), query logs (which joins/dashboards actually *use* what — importance weighting)

## 3. What happens inside (transformation)

0. **Ingest & fingerprint** — every source hashed, id'd, listed (the loader announces what it read; silence about inputs is indistinguishable from correct coverage)
1. **Normalize → evidence store** — everything addressable: `file:line` · `table.column` · `message-id`. Nothing exists in this system without an origin.
2. **Extractors (one per source class)**
   - Schema → structural model (classes from tables, properties from FKs, constraints from CHECK/enums, candidates from comments; join-table detection; **unpivot `status`/`type` columns into subclasses with row counts**)
   - Documents → terms, definitional sentences ("X is a kind of Y"), IS-A candidates — with source spans
   - **Email/chat → decision mining**: definition statements, agreements-with-dates, rationale, open questions, steward candidates
   - ETL code → mapping facts and join semantics (resurrect the dead mappings)
   - Ledger → predicate/type frequency from compiled claims
3. **Candidate generation** — every candidate an evidence bundle, never a bare row
4. **Sense-matching & correspondence** — across sources by *sense*, not string; SKOS-grade proposals (exact/close/broader/related/**candidate**); tether to dictionary when Synapedia present. Never auto-identity.
5. **Disagreement surfacing** — the definition civil war made visible: same term, N definitions, each with holder + dates → **conflict rows, no merge**
6. **Standing ladder** — `candidate` → `corroborated` (≥2 independent *source classes* — schema AND email, say) → `accepted` (named human ratifier). *Models assist; programs commit.*
7. **Assembly** — IS_A lattice, cycle/dangling checks, coverage stats
8. **Gates (L6)** — coverage report (typed vs untyped remainder *listed*), competency-question smoke set (mined from the email questions!), **GapReport: what couldn't be determined, and why**
9. **Review** — CLI: YAML/CSV queue · GUI: side-by-side evidence pane (candidate ⇄ its tables ⇄ its emails ⇄ its counterparty definition)
10. **Export** — §4
11. **CI mode** — re-run on schema v2 → **drift report** (the silent-drift pain, made a build failure)

## 4. What comes out (outputs)

| Output | Format | For |
|---|---|---|
| **Candidate register** (every class/property: kind, sources, evidence, standing, conflicts) | YAML/JSON + Markdown | governance — the thing a review board approves |
| **SME review pack** | CSV triads (class, parent, sources, status) | where enterprise review actually happens: Excel |
| **Concept scheme** | SKOS Turtle + JSON-LD | vocabulary half — loads in Protégé/PoolParty |
| **Ontology module** | OWL (Turtle; candidate/accepted in separate files) | reasoner/standards audience |
| **Shapes** | SHACL | validation *without* inference |
| **Graph DDL + seed** | Cypher (labels, rels, constraints) | Neo4j/property-graph |
| **Single-file typed store** | `workbenchlogy.db` (SQLite: classes, instances, mappings, evidence) | *queryable with plain SQL — the reader's own tools* |
| **Alignment Pack** | versioned YAML/JSON mapping contract (target profile+version, source ID, target IRI, mapping type, evidence, reviewer, status, effective date) | the interoperability artifact |
| **Query pack** | starter SPARQL + Cypher (the mined competency questions, executable) | day-one usefulness |
| **Declared-loss report + GapReport** | Markdown | what the export dropped; what couldn't be typed and why |
| **"State of your ontology" essay** | Markdown, cited end-to-end (finding → table.column → email) | the executive + technical narrative, auto-written, every sentence traceable |
| **Drift/impact report** | diff Markdown | CI: schema changed → which types/claims affected |

*(SPARQL note: you don't emit SPARQL files — you emit the store + a query pack; the honesty matters for the demo.)*

## 5. CLI + GUI shape

- **Core:** one Python library (`extract → evidence store → candidates → gates → exporters`), SQLite storage, no mandatory cloud, LLM assist optional and gate-wrapped (model proposes, program commits), spaCy optional.
- **CLI first** (`workbench extract`, `workbench review`, `workbench export`, `workbench diff`, `workbench report`) — scriptable, CI-able, demo-able in a terminal recording. Ships P0–P2.
- **GUI second:** Windows exe (PyInstaller). Recommended: **PySide6** for a real desktop review app (evidence pane ⇄ candidate ⇄ source, accept/reject/edit buttons — the review queue *is* the UI); alternative Flet for speed. The GUI wraps the same core — never logic in the UI.
- Distribution: `ondir` PyInstaller build, spaCy small model bundled, Synapedia optional-external, **air-gap friendly** (everything local — and the email input makes local-only a feature, not a constraint).

## 7. Phasing (aligns with catalog C31–C36)

- **P0 — CLI, schema→register:** DDL/SQLite + docs → YAML/CSV/Markdown report. Demo-able on Chinook + a folder of notes in one sitting.
- **P1 — emails/ETL/chat extractors:** decision mining, conflict rows, steward candidates, Synapedia tether.
- **P2 — exporters:** SKOS/OWL/SHACL/Cypher/`workbenchlogy.db`, load-tested in Protégé + Neo4j; GapReport + loss report.
- **P3 — GUI shell + Alignment Pack + diff/CI.**
- **P4 — query pack (SPARQL/Cypher from mined CQs), instance projection, PyInstaller packaging.**

**Demo script (the money shot):** one real schema + a folder of essays + 500 old emails → `workbench extract` → review three conflicts in the GUI (each showing the table, the email, and the counter-definition) → `workbench export` → open in Protégé → run the dual query (SQL-over-ledger vs SPARQL-over-export) → show the GapReport.

## 8. Open decisions (feeds stage ④)

1. Repo home: new repo vs inside `sgf_pipeline` (recommend: **new repo**, thin dependency on the pipeline — keeps the Apache core clean).
2. Name (in spec, per D4).
3. GUI framework: PySide6 (recommended) vs Flet.
4. Email privacy stance (recommend: local-only hard rule, no telemetry, stated in README — a selling point).
5. First demo corpus: whose DDL + docs (recommend: a public sample schema + synthetic-but-realistic email thread, *plus* an option to run on the author's own material).
