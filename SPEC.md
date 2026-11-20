# LEDBETTER WORKBENCH — The ontology workbench
### Files in · Model out · Product and technical specification · v4 · 2026-11-06

> **Status: design draft, written 2026-11-06 — before the ontology registry, taxonomy, lint, and export layers shipped.** Kept as a design record. For what the workbench does today, see [CAPABILITIES.md](CAPABILITIES.md).


**Status:** design draft. Builds on `APP_CONCEPT.md`, `ONTOLOGY_PART_PROPOSAL_V1.md` (the proposal lives in `C:\UMS_book\`), and `DISCOVER.md`. Feeds the book's ontology part and the P0 build.
**Product shape:** one product, three modes — **Discover** (files → candidates), **Model** (candidates → draft model), **Govern** (standing, authority, scope, alignment, export). **Studio** is the workspace; **Compiler** is the model engine. **No Collector, no downloader, no credentials, no network.**
**One-line:** *Find the ontology already in your data — then govern it.*

---

## 1. Concept and positioning

Ledbetter Workbench reads the artifacts a company already has — DDL, dbt YAML, data-catalog exports, white papers, meeting transcripts, and years of email between architects and SMEs — extracts candidate types with provenance, surfaces the disagreements instead of merging them, routes them through a standing ladder, aligns them to a declared ontology profile, and exports standards-native projections plus an honest gap report.

It is **not** an ontology editor and **not** a knowledge-graph platform. It is the ingress and governance layer those platforms assume you already did.

---

## 2. What it is not

- Not a reasoner. It exports an OWL module for an external reasoner when one is warranted; it does not infer into standing or authority.
- Not an OWL editor. It emits modules; Protégé and friends can edit them.
- Not a graph database. It emits Cypher DDL and a SQLite store.
- Not a data catalog. It reads catalogs; it does not replace them.
- Not a truth machine. It classifies and aligns; it does not certify the world.
- Not a cloud service. Local-first is a product requirement, not a limitation.

---

## 3. The pain it solves

The seven bleeds from `C:\UMS_book\ontology\00_ONTOLOGY_CATALOG.md` (C14–C20), each mapped to a mechanism:

| Bleed | Observable symptom | Ledbetter Studio mechanism |
|---|---|---|
| Invisible ontology | every project re-does schema archaeology | structural extractor: tables→classes, FKs→properties, CHECKs→constraints, comments→definitions |
| Definition civil war | N definitions, N holders, forced merge | conflict rows with holders and dates; **keep-both** is a first-class action |
| Protégé greenfield trap | 12–18 months authoring, then drift | bootstrap from evidence; no blank canvas; CI drift gate |
| Ontology theater | LLM-generated classes with no origin | every candidate cites a span; model proposes, program commits |
| Standards conformity theater | spreadsheet alignment, undemonstrable claims | asserted-only projection; SHACL run; non-empty loss report |
| Silent drift | schema evolves, types freeze | `lb diff` + CI mode; type changes are claims with authors |
| AI amplification | unprovenanced types fed to RAG | typed context bundles with provenance and standing |

**The buying test** (C7): Ledbetter Workbench is worth deploying when the problem requires persistent semantics, reusable standards, formal consistency, heterogeneous integration, or class-level knowledge that application code does not reproduce well. It is not worth deploying because a diagram has a box labeled "ontology." The app should say so in its own onboarding.

---

## 4. Personas and jobs

| Persona | Job to be done | Surface |
|---|---|---|
| **Data architect** | "Show me the type system my schemas already encode, and where they disagree." | CLI + Candidate Explorer |
| **Ontology steward** | "Give me a review queue I can defend, with evidence for every accept." | Review Queue + Alignment |
| **SME / domain owner** | "Let me settle the definition of *active customer* without reading 400 emails." | Conflict Explorer + CSV review pack |
| **CDO / executive** | "Tell me what our data says about our business, and what it cannot answer." | Executive Brief |
| **AI / RAG engineer** | "Give me typed context with provenance, not another embedding index." | Export: context bundles, JSON-LD, typed store |
| **Auditor** | "Show me when this classification changed and who decided it." | Provenance ledger, drift report, review events |

---

## 5. Architecture and integration

### 5.1 Where it sits

The customer supplies a corpus; the Workbench runs the pipeline below.

```text
  USER FILES                 WORKBENCH                            OUTPUTS
  ──────────                 ─────────                            ───────
  DDL / YAML      ┐
  catalogs        │   ┌──────────────────────────────┐
  documents       ├──▶│ 1 ingest + fingerprint       │
  email / chat    │   │ 2 evidence store (spans)     │
  transcripts     │   │ 3 extractors                 │
  ETL / BI        │   │ 4 candidates + evidence      │   ┌── SKOS / OWL / SHACL
  glossaries      │   │ 5 sense match (Synapedia)    │   │   JSON-LD / JSON Schema
  existing OWL    ┘   │ 6 conflicts (no merge)       │──▶├── Cypher / SQLite
                      │ 7 standing ladder            │   │   Alignment Pack
                      │ 8 assembly + gates           │   │   query pack
                      │ 9 review                     │   │   GapReport / loss report
                      │10 projection + conformance   │   │   Executive Brief
                      │11 drift / CI                 │   └── drift / impact
                      └──────────────┬───────────────┘
                                     │ reads/writes
                                     ▼
                      ┌──────────────────────────────┐
                      │  UMS LEDGER — the home       │
                      │  claims · standing · spans   │
                      │  bitemporal · lifecycle      │
                      └──────────────┬───────────────┘
                                     │ projects to
                                     ▼
                      ┌──────────────────────────────┐
                      │  ONTOLOGY PROFILE (external) │
                      │  BFO/CCO · domain · SKOS     │
                      └──────────────────────────────┘
```

### 5.2 The four integration contracts

**Contract 1 — UMS is the home.**
The Studio's tables live inside the UMS ledger (`ls_` prefix in the full schema). A candidate is a claim with standing, provenance, and bitemporal time. A type assignment, once accepted, is written as a `BE` predication:

```text
BE(THEME=customer_17, ATTRIBUTE=Customer,
   standing=accepted, basis=span:crm_schema.sql:212)
```

This is the architectural move that distinguishes Ledbetter Studio from every catalog and ontology tool: the type layer is auditable by the same machinery as the prose layer, for free. No second home; the ontology module is rebuilt from accepted claims.

**Contract 2 — SGF supplies the grammar.**
A relation candidate is not an edge label. It is a predication with a predicate and role bindings drawn from the closed fifteen roles (`C:\UMS_book\roles_grammar.md` §3). Ledbetter Studio validates every relation candidate against the inventory. A candidate declaring `related_to`, a retired prefixed role, or any role outside the fifteen becomes a `gap_item` (`invalid_role`), not a quiet edge. This is the difference between a typed graph and a labeled one, and it is visible in the UI.

**Contract 3 — Synapedia supplies the vocabulary.**
Terms are tethered to canonical senses. If a sense exists, the candidate carries its canonical ID. If it does not, the candidate stays local with `sense_status = unresolved` — a legal gap, not an invented ID. Private senses remain private; the tether is a claim, not a merge. Ledbetter Studio never mints a public ID.

**Contract 4 — the profile is a projection target.**
An external ontology (BFO/CCO subset, domain ontology, SKOS scheme) is registered with version, IRI, license, reasoning profile, and authority. Alignment is a mapping row with SKOS-grade match strength (`exact/close/broader/narrower/related/candidate/rejected`), evidence, reviewer, status, effective date. The Alignment Pack is the projection contract: it declares what the export preserves, what it loses, and what remains unresolved. An export with an empty loss report fails the build.

### 5.3 The five laws it obeys

1. **One home.** The ledger is canonical; exports are projections.
2. **No silent promotion.** `candidate → corroborated → accepted` requires an event and an actor.
3. **A hole is legal; a guess is a defect.** Unresolved terms and unmapped candidates are listed, not filled.
4. **Evidence or it didn't happen.** Every candidate cites `file:line`, `table.column`, or `message-id`.
5. **Conformance is not truth.** SHACL proves a shape; it does not prove a source claim.

---

## 6. Inputs

| Class | Formats | What it yields |
|---|---|---|
| Structure | Postgres/MySQL/SQLite/SQL Server DDL, `information_schema` JSON, ORM models (SQLAlchemy/JPA/Django) | classes, properties, PK/FK relations, CHECK/enum constraints, column comments |
| Transformation | dbt models + YAML, stored procedures, ETL SQL, Airflow DAGs | mapping facts, join semantics, resurrected dead mappings |
| Semantics-in-use | LookML, dbt metrics, Power BI/Tableau exports | de facto metric definitions and dimensions |
| Prose | white papers, design docs, notes, Confluence/Notion exports, data dictionaries (CSV/XLSX) | definitions, IS-A statements, decisions, caveats |
| Communications | `.eml`/`.mbox`, Teams/Slack JSON, meeting transcripts (VTT/SRT) | decisions with dates, disagreements with holders, rationale, open questions, steward evidence |
| Prior art | OWL/SKOS/CSV glossaries, catalog exports (DataHub/OpenMetadata), legacy mapping spreadsheets | tether targets, diff baselines |
| Ledger | compiled UMS claims (prose + tabular lanes) | predicate/type frequency; the pipeline's own output as an input |

**Ingest rule:** every artifact is hashed, registered, and announced. Silence about inputs is indistinguishable from correct coverage, so the loader prints what it read.

### 6a. Format detection and precedence

When no manifest declares a file's kind, detection runs in layers: **magic bytes** (ZIP / OLE / PDF / gzip) → **charset** (UTF-8 / BOM / UTF-16, with detection fallback) → **structural probes** (JSON vs JSONL, mbox, EML, XML dialects, SQL DDL, CSV/TSV dialects, YAML, Markdown) → **dialect detection** (the same format may be Jira, Graph-mail, or a catalog export — structural keys decide) → **extractor routing**.

Precedence, highest first: `--kind` flag → **manifest declaration** (the customer or packager already knows what the corpus contains) → content sniffing → file extension → **unknown** (registered as `kind=unknown`, listed in the GapReport, exit 3 — never a crash). Detection decisions cache by artifact fingerprint so re-ingest is stable. **Declarations always outrank inference.**

---

## 7. The pipeline

| Stage | Deterministic? | Output |
|---|---|---|
| 0 Register | yes | `source`, `artifact_span` rows; sha256; capture time |
| 1 Parse | yes | normalized structural model per source class |
| 2 Extract structure | yes | class/property/relation/constraint candidates with `table.column` provenance |
| 3 Extract prose/email | model-assisted, span-bound | definition, decision, disagreement, question, steward candidates |
| 4 Sense-match | deterministic lookup + model proposals | `sense` rows; canonical ID or `unresolved` |
| 5 Reconcile | deterministic | de-dupe, merge only identical evidence, conflict rows for different definitions |
| 6 Stand | policy | `candidate → corroborated` (≥2 independent source classes) `→ accepted` (named ratifier) |
| 7 Assemble | deterministic | IS-A lattice; cycle/dangling checks; coverage stats |
| 8 Gate | deterministic | coverage report; competency-question smoke set; GapReport |
| 9 Review | human | `review_event` rows; CLI queue or GUI |
| 10 Project | deterministic | SKOS/OWL/SHACL/JSON-LD/Cypher/SQLite + loss report + conformance |
| 11 Diff / CI | deterministic | drift report; non-zero exit on unowned/ unresolved/ drift |

**Model discipline:** the LLM may propose a candidate, a definition, or a mapping. It may not assert, promote, or mint. Every model output carries model ID, version, and the span it read. Temperature-zero where possible; the candidate is re-runnable.

---

## 8. Standing ladder

```text
candidate ──(2+ independent source classes)──▶ corroborated ──(named ratifier)──▶ accepted
    │                                              │                                │
    ├── rejected (with reason)                     ├── disputed (conflict row)      ├── retired
    └── unresolved (no evidence)                    └── deferred                     └── superseded
```

- **candidate** — one source class says so.
- **corroborated** — schema and email, or document and ETL, independently agree. Frequency alone never corroborates; two mentions in one email thread are one source class.
- **accepted** — a named human ratifier with authority. This is the only state that may enter an operational projection.
- **disputed** — a conflict row exists; both claims stay visible.
- **rejected** — with a reason and an actor.

A type assignment is a claim; changing it is a new claim with a lifecycle link. No overwrite.

---

### 8a. Authority resolution - evidence tiers and the decision procedure

When two sources disagree, the system does not auto-rank; it computes a dossier:

1. **Classify the claim** (structural / definitional / decision / policy / operational). A source class is only *competent* for claim types it actually establishes: schema is structural truth, not meaning; a contemporaneous decision email outranks a stale glossary for definitions.
2. **Evidence tiers**, highest first: **T1** declared system-of-record policy or ratified contract · **T2** ADR or resolved ticket with merged implementation · **T3** enforced schema structure · **T4** ETL lineage direction · **T5** contemporaneous decision with holder and date · **T6** derived-store structure · **T7** undocumented comment, folklore, rejected proposals.
3. **Temporal rules.** Keep `decided_at`, `effective_from`, and `implemented_at` distinct. A later explicit ruling supersedes within the same tier - the loser gets `valid-until`, never deletion. Recency breaks ties *within* a tier only, never across tiers. A difference that time explains (90 days in 2021, 180 since the 2023 ruling) is a **supersession**, not a conflict.
4. **Corroboration** weights independent *source classes*, never artifact counts: ten emails in one thread are one class.
5. **Routing bands.** One-sided evidence -> consent queue (bulk-approve; each accept writes actor + rationale). Independent corroboration -> auto-corroborated with sampled audit. Balanced or high-consequence claims (money, safety, regulatory) -> escalate with the dossier. Root-cause clustering collapses leaf conflicts into governance rulings whose propagation is visible and revocable.

An undecided conflict stays open and visible forever - that is honesty, not failure.

**Scope rides on the definition, not on the term.** Every definition claim carries `scope`: `global` or a scope ref — a domain id or another kind declared by DECISIONS D11 (legal entity, jurisdiction, product line, channel, process, population; combinations recorded as composite). Scope is part of the claim's standing, and it must survive export — flattening a domain-scoped definition into a global one at export time is a silent promotion and fails the build.

**Ruling menu** — after classification, the reviewer chooses one of six: **A governs** · **B governs** · **split** (different senses -> separate candidates) · **supersede** (later ruling wins; the loser keeps `valid-until`) · **scope-partition** (both valid — each definition assigned its domains, optionally with a global default) · **defer/escalate** (dossier to the decider of record). Every ruling writes a `review_event` with actor, rationale, and scope. The losing claim stays visible — superseded, disputed, or scoped-out.

Authority declared beats authority guessed.

### 8b. Domain registry - scope for definitions

When definitions differ by business area rather than by fact, the system must know *which* area a claim is scoped to. Domains are governed objects, discovered like everything else — **declared outranks inferred**. A domain proposal requires **at least two independent signal classes** — one table prefix is not a domain; membership is many-to-many, and **no domain** is always a valid answer.

- **Evidence sources for inference:** table/namespace prefixes (`crm.` vs `lending.`), Jira projects, BI/dashboard folders, Confluence spaces, distribution lists, and clusters of steward signals. An inferred domain is a **candidate** — *"domain 'marketing', inferred from Jira MKT + dashboards/marketing + the @marketing list"*, each with spans.
- **Declared domains** are an owned, versioned registry: name, status, basis, owner, declared-at, review-at. A declared domain outranks inferred clusters the way a declared system-of-record outranks a computed authority signal (8a, tier T1). Someone with standing creates and amends it; the tool never partitions a company into domains and treats its guess as fact.
- **Membership with standing:** sources, tables, terms, candidates, and definition claims attach via `domain_membership`, each carrying evidence (inferred) or an actor (declared).
- **Domain != profile.** A domain is the business area a claim is *scoped in* (marketing, lending); a profile is the external standard a projection aligns *to* (BFO/CCO subset). Two axes, two tables, never overloaded.
- **Caution:** the org chart is not the domain list. Regulatory regimes, product lines, and geographies are often truer domains than departments — evidence may propose non-obvious partitions; humans ratify them.

**Ruling integration:** scope-partition (8a, ruling 5) assigns definitions to domains from this registry; a global definition is simply scope = all domains.

**Acceptance test (P1 rulings, P2 inference):** given five definitions of one term across three source classes and no declared registry, a run (a) classifies each collision type, (b) proposes at least two domains with evidence spans, (c) offers scope-partition in the ruling menu, and (d) never writes a merged definition.

## 9. Data model

See `schema.sql` for the executable DDL. Core tables:

`source` · `artifact_span` · `sense` · `type_candidate` · `candidate_evidence` · `definition_claim` · `disagreement` · `profile` · `mapping` · `review_event` · `projection_run` · `conformance_result` · `gap_item` · `steward_candidate` · `competency_question` · `drift_event` · `domain` · `domain_membership`.

Three design choices worth defending:

1. **Evidence is a join table, not a column.** A candidate with twelve spans is normal; a candidate with zero spans is a gap item.
2. **Definitions are claims, not fields.** A term can have N definitions; the conflict table is the product, not an error.
3. **Mappings are rows with status.** A candidate mapping is not an asserted mapping; the distinction is enforced by the export query.
4. **Scope is part of the claim.** A definition is global or domain-scoped (8b); scope survives export or the loss report says it was dropped. Flattening a domain definition into a global one is a silent promotion and fails the build.

---

## 10. Outputs

| Output | Format | Audience |
|---|---|---|
| Candidate register | YAML/JSON + Markdown | governance / review board |
| SME review pack | CSV triads (class, parent, sources, status) | Excel review |
| Concept scheme | SKOS Turtle + JSON-LD | vocabulary / Protégé / PoolParty |
| Ontology module | OWL Turtle (candidate and accepted in separate files) | reasoner / standards |
| Shapes | SHACL | validation without inference |
| Graph DDL + seed | Cypher | Neo4j / property graph |
| Typed store | SQLite `ontology.db` | plain SQL, reader's own tools |
| Alignment Pack | versioned YAML/JSON | interoperability contract |
| Query pack | SPARQL + Cypher, from mined competency questions | day-one usefulness |
| GapReport + declared loss | Markdown | honesty / audit |
| Executive Brief | Markdown, every sentence cited | CDO / exec |
| Drift / impact | Markdown + JSON | CI |

**Deliberate omission:** Ledbetter Studio does not emit query files as if they were the store. It emits the store and a query pack; the reader runs the queries against their own endpoint. That is the answer to "how do they check it?" — they check it with their tools, on their data.

---

## 11. CLI

```text
lb init --workspace ./acme --profile bfo-cco-subset@2.0
lb ingest ./schemas ./docs ./mail --kind auto
lb extract --all
lb candidates list --standing candidate --kind class
lb candidates show Customer --evidence
lb conflicts list --open
lb conflicts keep-both active_customer --note "finance vs revops"
lb review --queue out/review.yaml --actor d.okafor
lb align --profile bfo-cco-subset@2.0 --out out/alignment-pack.yaml
lb export --formats skos,owl,shacl,jsonld,cypher,sqlite --out dist/
lb validate --shapes dist/shapes.ttl
lb query --pack dist/queries --endpoint http://localhost:7200
lb report --audience exec --out out/brief.md
lb diff runs/38 runs/39 --impact
lb ci --fail-on unresolved,unowned,drift
lb serve --port 8765
```

Exit codes: `0` ok · `1` usage · `2` gate failure (CI) · `3` conformance failure · `4` unresolved above threshold.

Every command supports `--json` for automation. Every run writes `run_manifest.json` with inputs, hashes, model versions, and durations.

---

## 12. GUI

**Framework decision:** local web UI (FastAPI + Jinja/HTMX) served by `lb serve`, wrapped with `pywebview` for the Windows executable. This replaces the earlier PySide6 recommendation for one reason: the CLI and GUI share one codebase, and the PNG mockups in `screens/v2/` are the layout source for the web UI, not a separate native implementation. PySide6 remains the alternative if native widgets are required.

Screens:

1. **Sources** — registry, adapters, pipeline run, coverage rail.
2. **Candidate Explorer** — list/graph of classes/properties/relations with standing badges and evidence counts.
3. **Conflict Explorer** — same term, N definitions, holders, dates, timeline; keep-both / adjudicate / defer.
4. **Review Queue** — candidate detail with evidence pane (candidate ⇄ source span ⇄ counterpart definition); accept/reject/edit/defer; role validation.
5. **Alignment** — profile selector, candidate→profile mappings, match strength, unresolved.
6. **Export & Conformance** — format picker, coverage, SHACL violations, GapReport, declared loss, dual-query preview.
7. **Executive Brief** — generated, cited narrative.

**Design status:** seven screens are specified here. Six are wireframed in `WIREFRAMES.md`. The v2 PNG set in `screens/v2/` renders all seven plus **Bulk Review** (eight PNGs); the original five-screen set remains in `screens/v1/` for history. The GUI never contains logic the CLI does not have; it is a view over the same store and the same commands.

### 12.1 Gap register (origin session, turn 27)

The seven screens above are the specified core. The origin session identified these additional screens and capabilities; they are recorded here so they are not lost. **Status:** `new` = not in the current spec; `partial` = mentioned in the roadmap or D8 but not designed; `covered` = current screen/feature.

| # | Gap | Type | Priority | Status and reason |
|---|---|---|---|---|
| 1 | **Bulk review triage** | screen | P0 of the GUI work (overall P3) | `partial` — v2 mockup in `screens/v2/07_bulk_review.png`; not built. 1,103 candidates one-by-one is fatal; review-by-rule, keyboard triage, undo |
| 2 | **Baseline glossary import/reconcile** | screen + feature | **P1** | `new` — enterprises augment an existing Excel/SKOS glossary; report new/missing/conflicting |
| 3 | **Onboarding wizard + Settings** | screen | P1 | `new` — sources → privacy/LLM config → first run; thresholds, Synapedia path, telemetry-off |
| 4 | **Stewards** | screen | P1 | `new` — the mined authority map: who answers/defines/decides; reviewer assignment |
| 5 | **Lineage/audit view** | screen | P2 | `partial` — D8 item 11; source → span → candidate → standing event → export |
| 6 | **Audit log / governance** | screen | P2 | `new` — standing-event timeline, actor filter, export |
| 7 | **Gaps browser** | screen | P2 | `new` — reasons, hints, and coverage trend across runs |
| 8 | **Query lab** | screen | P3 | `partial` — D8 item 13; competency questions against SQL and SPARQL side by side |
| 9 | **Diff/CI screen** | screen | P3 | `partial` — `lb diff` exists as a CLI command; no screen |
| 10 | **Live DB introspection** | capability | out of scope | `out of scope` — file-in only; a DDL or `information_schema` export is the input. No connection, no credentials. |
| 11 | **Multi-user identities** | capability | P1/P3 | `partial` — SPEC §13 roles are P3; shared workspace, viewer/reviewer/admin, audit export |
| 12 | **Incremental ingestion** | capability | P1 | `new` — schedule/watch, delta re-extract, resumable runs |
| 13 | **Scale profile** | capability | P1 (measure) | `partial` — D8 item 9; 10k-table schemas, 100k-email mailboxes, chunking, indexing |
| 14 | **PII/redaction pass** | capability | P2 | `partial` — SPEC §13 and PRODUCT §12; needs a pass before exports leave the building |
| 15 | **Git-based governance** | capability | P2 | `new` — register as a repo; diff → PR → merge = review in the client's existing workflow |
| 16 | **Stakeholder report PDF/Word** | capability | P2 | `partial` — Executive Brief is Markdown; executives do not open YAML |
| 17 | **LLM provenance in the UI** | capability | P2 | `partial` — model/prompt/span metadata exists; the screen does not show it |
| 18 | **External validation invocation** | capability | P2 | `new` — run rdflib/owlready2/ROBOT on exports; validates output without embedding a reasoner |
| 19 | **Catalog round-trip** | capability | P2/P3 | `partial` — D8 item 15 export-back; DataHub/OpenMetadata glossary import/export |
| 20 | **Bulk operations + undo** | capability | P1/P2 | `partial` — undo as a compensating event is in FAQ 33; bulk operations are missing |
| 21 | **i18n extractors** | capability | P2 | `new` — non-English schemas, documents, and mailboxes; no hard-coded language content |

**The origin session's three must-build items:** Sources (covered by the current Sources screen), **Candidates browser with bulk review** (Candidate Explorer covers the browser; bulk review is mocked up in `screens/v2/07_bulk_review.png` but not built), and **baseline glossary import** (new). The last two are the highest-value gaps: without bulk review, the review queue dies at scale; without baseline import, the tool cannot meet an enterprise where it already is.

**Input clarification:** the input is files only. There is no live database introspection, no connector, and no downloader. A DDL dump or `information_schema` export is the input.

---

## 13. Privacy and security

- **Local-first, no telemetry.** Email is the most sensitive input; it never leaves the machine.
- **Redaction before extraction** (optional): names, addresses, phone numbers can be masked while preserving span offsets.
- **Role-based review** (P3): reviewer, steward, admin; every accept records the actor.
- **Air-gap friendly.** No network calls except the optional LLM endpoint, which can be a local model.
- **Audit export.** The store plus review events is the audit trail; it travels with the projection.

---

## 14. Non-goals (v1)

- No connectors, live database introspection, or downloader in v1. The customer supplies exports; the Workbench reads files only.
- No action framework or operational app builder.
- No embedded reasoner; export to an external one. No OWL editor, no triplestore.
- No entity resolution across instances (that is UMS grounding, not the type layer).
- No automatic adjudication of conflicts.
- No claim of BFO/CCO compliance; only declared alignment.

---

## 15. Roadmap and acceptance tests

**P0 — schema → register (CLI).**
Acceptance: given a DDL folder, `lb extract` produces ≥1 class per table, ≥1 property per FK, a YAML register, and a Markdown coverage report; every row has a span; `lb export --formats json` is valid JSON.

**P1 — prose + email extractors.**
Acceptance: given a folder of documents and an `.mbox`, the system finds ≥1 definition conflict in a seeded corpus, produces a conflict row with two holders and two dates, and a steward candidate with evidence; no definition is merged.

**P2 — exporters.**
Acceptance: SKOS/OWL/SHACL load in Protégé/GraphDB; SHACL validates the exported graph; the loss report is non-empty; `ontology.db` answers the same class query as the OWL file.

**P3 — GUI + Alignment Pack + diff.**
Acceptance: a reviewer can accept a candidate end-to-end in the GUI; the Alignment Pack round-trips; `lb diff` flags a renamed column as a drift event.

**P4 — query pack + packaging.**
Acceptance: mined competency questions run as SPARQL and Cypher against the exports; `pyinstaller` produces a single Windows exe that runs `lb --help` and `lb serve` on a clean machine.

---

## 16. Metrics (standing-labeled)

| Metric | Label | Definition |
|---|---|---|
| Time to first candidate register | **measured** | wall-clock from `lb ingest` to first YAML register on a named corpus |
| Typed coverage | **measured** | candidates with ≥1 evidence span ÷ candidates proposed |
| Corroboration rate | **measured** | corroborated ÷ candidates |
| Conflict yield | **measured** | open conflicts per 100 terms, by source class |
| Unresolved rate | **measured** | unresolved ÷ candidates (a *feature*, not a failure) |
| Review throughput | **measured** | accepts per reviewer-hour |
| Conformance pass rate | **measured** | SHACL-conformant rows ÷ rows |
| Time to first defensible answer | **designed** | business question answered with provenance, end-to-end |

Do not print a single "ontology quality score." The vector is the product; a scalar hides which field moved.

---

## 17. Risks

| Risk | Why it matters | Mitigation |
|---|---|---|
| Extraction quality on messy DDL/email | the whole ballgame | deterministic-first; span-bound; GapReport makes partial extraction trustworthy |
| LLM hallucinated classes | reproduces the disease | model proposes, program commits; no class without span |
| Email privacy | blocks adoption in regulated sectors | local-only hard rule; redaction; no telemetry |
| Ontology standards depth | BFO/CCO is hard | start with SKOS + small profile; declared alignment, not compliance |
| GUI time sink | delays the demo | CLI first; GUI is a view over the same core |
| "We already have an operational ontology platform" | procurement objection | position as upstream bridge, not replacement; export into their platform |
| Scope creep into catalog/graph platform | loses the wedge | non-goals list; one job |

---

## 18. Open decisions

1. **Name** — LOCKED in `DECISIONS.md` D1 (platform + Studio/Compiler; no Collector); trademark clearance still pending.
2. **Repo home** — new repo (recommended) vs inside `sgf_pipeline`. Thin dependency keeps the Apache-2.0 core clean.
3. **GUI shell** — DECIDED (see §12): local web + pywebview; PySide6 retained as the documented alternative.
4. **Email policy** — local-only hard rule (recommended); no cloud extraction.
5. **First demo corpus** — public sample schema (Chinook/Northwind) + synthetic email thread, with an option to run on the author's own material.
6. **Book placement** — this app is the "companion artifact" for the ontology part; whether it is referenced in the body or only the scope note is the author's call.

---

## 19. Demo script (the money shot)

1. `lb init` in a folder with `crm_schema.sql`, `dbt_project.yml`, `strategy.docx`, `emails_2021_2025.mbox`.
2. `lb ingest . && lb extract --all` — 6 sources, 2,918 spans, 214 candidates, 31 conflicts in under a minute.
3. Open `lb serve` → **Conflict Explorer** → `active customer` shows three definitions, three holders, three dates. Click **Keep both**. Nothing is merged.
4. **Review Queue** → accept `Customer` (corroborated by schema + email + document). The standing ladder moves; a `review_event` is written.
5. **Alignment** → map `Customer` to `cco:Customer` with `close` match; leave `Prospect` unresolved.
6. `lb export --formats skos,owl,shacl,cypher,sqlite` → open the OWL in Protégé; run the SHACL; open the SQLite.
7. Run the dual query: SQL over the ledger says "three definitions, two in force"; SPARQL over the aligned graph says "one class, two subclasses, one unresolved."
8. Show the **GapReport**: 14 unresolved, 2 SHACL violations, 1 blocking conflict. Say: *this is the honest part; every ontology tool hides it.*
9. Show the **Executive Brief**: one page, every sentence cited.

---

## 20. The platform answer

Operational ontology platforms sell the operational layer — objects, actions, links, apps — on top of integrated data, with the moat being connectors, the action framework, forward-deployed engineers, and trust. Their ontology is authored *inside* the platform, usually by those engineers.

Ledbetter Workbench is upstream of that. It answers the question a platform engagement starts with and bills for: *what ontology does this company already have, buried in its schemas, documents, and email?* It produces evidence-backed candidates, keeps the disagreements, governs the promotion, and exports in open formats. The output can feed Neo4j, GraphDB, an operational platform, or nothing.

**The 10x claims, defensible:**
1. Bootstrap from existing artifacts in hours, not an eighteen-month professional-services engagement.
2. Decision archaeology from email — nobody commercial mines years of threads for "we agreed in 2023 that…, and here is who agreed," and keeps the dissent.
3. Honesty as a feature — declared loss, visible unresolved mappings, provenance on every class.
4. Open formats, no lock-in — Apache-2.0 core; output feeds every downstream.
5. Runs on a laptop, air-gapped — for defense, healthcare, and anyone whose data cannot leave.

**What we are not cloning:** the connector ecosystem, the action framework, the professional-services org, the app platform. The Adobe-clone lesson applies: clone the workflow, not the feature list. CapCut won by doing one job fast and cheap, not by matching Premiere's timeline. The Workbench's one job: *your existing mess → governed ontology candidates → open exports.*

---

### 20a. What operational platforms do better - and what we borrow from them

**Honest ledger, their side:** hundreds of production connectors; write-back *actions* wired to real systems; enterprise maturity (SSO, RBAC, multi-project tenancy, certifications); the forward-deployed-engineer model that absorbs integration effort for you; years of battle-tested deployment; polished data lineage.

**Borrow list - match or beat, on our terms:**

1. **Lineage view.** Their data lineage is their best-loved feature. Ours: a screen tracing source -> span -> candidate -> standing event -> export run - with the twist no platform store has: lineage back to `message-id` and `file:line`, not just to a table. *(P2; wireframe pending.)*
2. **Guided mapping wizard.** Their column-to-object-type UX is polished; ours becomes a guided alignment flow: pick a candidate -> profile matches pre-loaded with evidence -> accept. Same governance as the review queue, less friction. *(P2/P3.)*
3. **Ask the Workbench - the cited interface.** Their platform AI grounds an LLM in the ontology; our honest version: the LLM *translates* natural language to SQL/SPARQL, the deterministic store *executes*, and every answer carries its span or returns a GapReport. Never free-form chat. *(P4, ships with the query pack.)*
4. **Impact preview.** Their object sets test changes before they land; ours extends `diff`: a proposed definition change lists affected claims, mappings, and exports *before* it is accepted. *(P3.)*
5. **Write-back - our middle path.** Their actions write to source systems; ours stays read-only by contract and does governed *export-back* instead: accepted definitions flow out as pull requests to DataHub / OpenMetadata / dbt docs. *(P3.)*
6. **Deployment maturity.** SSO, RBAC, and project workspaces move up the priority list (DECISIONS D8.10) rather than waiting for enterprise demand to force them.

**The services lesson:** we cannot out-scale their services organization - we out-focus it. The pilot (30-60 days, one corpus, measured against our metrics) is our version of the forward-deployed engineer: embedded, outcome-bound, and it ends with the customer owning open-format artifacts instead of a platform relationship.
*Companion files: `schema.sql` (executable DDL), `WIREFRAMES.md` (ASCII), `screens/v2/` (PNG mockups), `render_pil.py` (deterministic renderer).*
