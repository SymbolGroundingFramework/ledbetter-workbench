# LEDBETTER WORKBENCH — PRODUCT DESCRIPTION
### The ontology workbench. Files in. Model out.
*A white paper on evidence-first ontology governance.*

> **Status: design-era product description (2026-11-06).** The product has since been implemented and extended; [CAPABILITIES.md](CAPABILITIES.md) is the current statement of what it does.


**Status:** product description v4 · 2026-11-06
**v4 change:** the downloader/Collector is removed. Ledbetter is **file-in only**: the customer supplies exports (DDL, JSON, XML, CSV, TXT, DOCX, MBOX, code, XLSX); the Workbench never fetches, connects, or holds credentials. One product, three modes: **Discover**, **Model**, **Govern**.
**Consolidates:** the origin session (workbench concept, screens, gap analysis, 50 questions), the reasoning-boundary decision, and the file-based input contract in [DISCOVER.md](DISCOVER.md).
**Standing:** this document describes a designed product. Unless a capability is explicitly labeled **built** or **roadmap**, treat it as **specified** — designed and written down, not yet run. Nothing here is claimed as measured unless a corpus is named.

**Companion documents:** `DISCOVER.md` (input contract and discovery) · `SPEC.md` (technical specification) · `FAQ_50_QUESTIONS.md` (quick answers) · `DECISIONS.md` (the authority record — it wins on conflict) · `C:\UMS_book\ontology\00_ONTOLOGY_CATALOG.md` (theses and claims) · `WIREFRAMES.md` + `screens/v2/` (the layout contract).

**Measured foundation:** the SGF prose pipeline behind the optional integration lane is separately measured — 10/10 fixtures, 0.9943 round-trip composite (its own README, 2026-10-31). Workbench extractors are specified; P0 is the next build. Numbers in mockups are illustrative until a named pilot corpus runs.

---

## 1. Executive summary

Ledbetter Workbench is a **local-first, file-based ontology workbench**. The customer gives it a folder of exports — database DDL, dbt YAML, JSON/XML/CSV, documents, email exports, ticket exports, code, existing glossaries. That is the input. The Workbench never fetches from a source, never holds a credential, and never opens a network connection.

It has three modes:

- **Discover** — register the files, parse them, extract candidate classes, properties, relations, constraints, definitions, domains, and conflicts, with a span on every row.
- **Model** — the Compiler turns the register into a draft model: taxonomy, properties, relations, constraints, value objects, patterns, exceptions.
- **Govern** — decides standing, authority, scope, version, alignment, and export; records who decided what, on what evidence, and when.

It is not an ontology editor, not a graph database, not a data catalog, and not a reasoner. It is the layer **before** those: the place where an enterprise discovers the ontology it already has, sees where its teams disagree, compiles a draft model, decides which claim governs, and exports the result in open standards — plus an honest report of everything it could not settle.

**One line:** *Find the ontology already in your data — then govern it.*

**The bet that makes it different:** a type is a **claim**. It has a source span, a standing, an author, and a time. That means the type layer is auditable by the same machinery as the prose and the tables — not a separate diagram that drifts.

**One product, three modes:**

| Mode | Job | Input | Network |
|---|---|---|---|
| **Discover** | register, parse, extract candidates, conflicts, domains | user-supplied files | no |
| **Model** | compile a draft model, apply patterns, surface exceptions | the register | no |
| **Govern** | standing, authority, scope, version, alignment, export | the register and model | no |

There is no downloader. There are no credentials. The customer owns the export; Ledbetter owns the analysis.

---

## 2. The problem

### 2.1 The seven bleeds

| Bleed | What it looks like |
|---|---|
| **Invisible ontology** | every project re-does schema archaeology; nobody knows what types already exist |
| **Definition civil war** | "customer" means five things; the merge is forced, or the last writer wins |
| **Greenfield trap** | a 12–18 month authoring project in Protégé that drifts from operations |
| **Ontology theater** | LLM-generated classes with confidence and no origin |
| **Conformity theater** | spreadsheet alignment; claimed conformance; nothing demonstrable |
| **Silent drift** | the schema changed; the types froze; nothing is versioned |
| **AI amplification** | unprovenanced types fed to RAG and agents make hallucination structural |

Two pains the seven bleeds do not name: the integration knowledge dies in ETL code — *"our mappings died in the ETL"* — and every ontology tool wants to become the place the knowledge lives (lock-in anxiety). The Workbench answers the first with evidence-backed mappings that outlive the ETL, and the second with open exports.

### 2.2 The authority problem at scale

The hard question is not "which database is authoritative?" It is: **when thousands of fine-grained claims disagree, how do you decide which is in force without a standing review team?**

The Studio's answer is a decision system, not a per-claim judgment:
- authority policies at the level of `(domain, predicate, source-class)`, not per row;
- claim clustering, so you adjudicate clusters, not instances;
- materiality tests, so only differences that change a business answer need a human;
- confidence bands and routing, so reviewers see the uncertain and the consequential;
- a learned reliability prior from review outcomes, corrected for source dependency;
- a recorded decision with a scope, a basis, an actor, and a review date.

### 2.2a Domains and scope

A **domain** is a scope claim, not a folder. The Studio proposes candidate domains from evidence — org data, catalog assignments, schema names, document ownership, email participants, ticket projects, BI ownership, regulatory boundaries — and a named human ratifies, renames, merges, splits, or rejects them. It never auto-assigns a term to a department.

**Scope is the primitive.** A definition may be scoped by business domain, legal entity, jurisdiction, product line, channel, process, or population. "Finance," "marketing," and "call center" are one dimension of scope, not the only one. A term may belong to several domains; "no domain" is a valid answer.

The workflow is **propose → confirm → refine**: extract signals, corroborate at least two independent signal classes, propose candidate domains and memberships, review in the Studio, record each domain and membership as a claim with an owner and a version. On rejection, the Studio offers at most two alternates before falling back to free-form definition. Domains are filters and scopes, not partitions; cross-domain conflicts stay visible.

The five-customer case: five definitions are not five domains. Diagnose first — same concept with different scope, different concepts sharing a word, subtype/specialization, supersession, contradiction, synonym, or error. If the concept is shared, use a core definition plus scoped profiles; if the referents differ, split the type. Domains scope the answer; they do not replace the diagnosis.

### 2.3 Why existing tools don't solve it

| Tool class | What it does | What it leaves undone |
|---|---|---|
| **Ontology editors** (Protégé, TopBraid) | author and edit a formal ontology | where the ontology comes from; how it stays tied to evidence |
| **Triplestores/reasoners** (Stardog, GraphDB) | store and infer | ingress; conflict reconciliation; authority |
| **Catalogs** (Collibra, Alation, DataHub, Purview) | metadata, stewardship, search | extraction of types from prose/email; authority at claim granularity |
| **MDM** (Reltio, Informatica) | golden records via survivorship | definitions, ontology alignment, evidence |
| **Operational ontology platforms** | objects, actions, apps on integrated data | day-zero discovery; open export; no lock-in |
| **LLM ontology generators** | plausible classes from prompts | provenance; conflict; authority; audit |

Ledbetter Workbench sits **upstream of the tools that consume a derived ontology** — editors, triplestores, catalogs, MDM, and operational platforms — and can feed them. The last row is not a consumer: an **LLM ontology generator** is an alternative way to do the derivation step, not a downstream tool. The Workbench competes with prompt-only generators on provenance, conflict, and authority; it does not feed them. (An LLM can be a candidate source *inside* the Workbench; that is a component, not a downstream generator.)

### 2.4 Schema alignment is ontology alignment — the work is older than the formalism

A relational schema is a **lightweight, implicit, closed-world ontology**:

| Schema term | Ontology term | The caveat |
|---|---|---|
| Table | Class / entity type | not always — an association table is a relationship; a history table is an event; a view is a projection |
| Column | Property / attribute | not always — a FK is a relationship, a discriminator is a type, a status is a state, a surrogate key is an identifier |
| FK | Relationship | not always — containment, reference, role, or temporal link |
| PK / unique | Identity constraint | identity is a claim, not a proof |
| CHECK | Constraint | closed-world; no axioms, no inference |
| Comment | Definition | often stale, incomplete, or absent |

So: tables are classes, columns are properties, FKs are relationships — **as a first approximation**, and the mapping breaks in interesting ways the moment you look closely. That is not a reason to reject the framing; it is the reason schema alignment is hard.

What a schema is **not**: a formal ontology in the OWL sense. It is closed-world (absence of a row means false; OWL is open-world), axiom-free (no disjointness, no defined classes, no inference), not a shared conceptualization — it encodes *one team's* model, often accidentally — and **names are not definitions**: `cust_nm` is a label; the meaning lives in the data, the code, the docs, the tickets, and the people. The honest formulation:

> **A schema is evidence of an ontology, not the ontology itself — the shadow it casts on a database. The Workbench reconstructs the object from that shadow, and from the other shadows: docs, code, email, tickets.**

**Schema alignment vs ontology alignment** — the same cognitive work, a different formalism:

| | Schema alignment | Ontology alignment |
|---|---|---|
| Input | tables, columns, types, keys, constraints, sample data | classes, properties, axioms, instances |
| Matching | names, types, value overlap, structure | names, structure, axioms, subsumption, equivalence |
| Output | mapping rules, views, ETL, canonical keys | correspondence claims with strength, scope, evidence |
| Semantics | implicit, often procedural | explicit, governed |
| Failure mode | the ETL works but the meaning is wrong | the alignment is logically consistent but business-wrong |

It becomes *formal* ontology alignment when the correspondences are explicit, scoped, evidence-backed, and machine-readable — which is what the Studio produces.

`Account` ≠ `Workspace` ≠ `Site` — a commercial relationship, a collaboration boundary, a content container. Forcing equivalence collapses three things; the scalable answer was hub-and-spoke (a canonical core plus scoped profiles), never 4,950 pairwise mappings. That is this product's core + scope + peer-alignment design, built instead of remembered: correspondences as claims with evidence, reviewer, and scope — not a mapping table that dies with the project.

**What the product adds to manual alignment:** it makes the implicit ontology explicit; records each correspondence as a claim with evidence, reviewer, scope, and status; keeps the conflicts instead of merging them; scopes definitions instead of forcing one global model; and exports the contract — so the *next* acquisition is cheaper than the last.

---

## 3. Who it is for

| Persona | Job to be done | Surface |
|---|---|---|
| **Data architect** | "Show me the type system my schemas already encode, and where they disagree." | CLI, Candidate Explorer |
| **Ontology steward** | "Give me a review queue I can defend, with evidence for every accept." | Review Queue, Alignment |
| **SME / domain owner** | "Let me settle the definition of *active customer* without reading 400 emails." | Conflict Explorer, CSV/XLSX review pack |
| **CDO / executive** | "Tell me what our data says about our business, and what it cannot answer." | Executive Brief |
| **AI / RAG engineer** | "Give me typed context with provenance, not another embedding index." | Exports: typed store, JSON-LD, context bundles |
| **Auditor / regulator** | "Show me when this classification changed and who decided it." | Provenance ledger, drift report, review events |
| **Security / procurement** | "Does it hold credentials? Does it phone home?" | no credentials; no network; local-first |

### 3.1 Use cases

| Use case | Before | With the Workbench | Proof artifact |
|---|---|---|---|
| **M&A schema alignment** | Salesforce, Slack, and Tableau schemas; N² mappings in spreadsheets | one register, peer alignment, a correspondence contract; `Account` ≠ `Workspace` ≠ `Site` kept distinct | Alignment Pack + conflict rows |
| **AI grounding** | unprovenanced types fed to RAG; plausible answers, no citation | typed context with standing and spans; unknown becomes a GapReport | JSON-LD/context bundle + GapReport |
| **Glossary reconciliation** | a 200-row Excel from 2019, ignored or overwritten | baseline import: match, new, missing, conflicting; augment, not replace | reconciliation report |
| **Definition civil war** | five definitions, a meeting, a silent merge | one conflict cluster, six rulings, scoped definitions, keep-both | conflict row + review events |
| **BFO/CCO alignment** | spreadsheet claims of conformance | declared alignment pack, SKOS-grade matches, non-empty loss report | OWL module + Alignment Pack |
| **ETL archaeology** | mappings die in code; re-derived on every project | extracted mappings with spans; a reusable contract | mapping candidates + lineage |

These are the six motions a pilot can start with. Each ends in a named artifact, not a demo.

---

## 4. What it does, in plain language

1. **Collects** the evidence: schemas, documents, email, tickets, transcripts, code, catalogs.
2. **Extracts** candidate types: classes from tables, properties from foreign keys, constraints from check constraints and enums, definitions from prose, decisions from email and tickets.
3. **Reconciles**: dedupes, links mentions to schema objects, and surfaces disagreements instead of merging them.
4. **Governs**: every candidate has a standing (`candidate → corroborated → accepted`), a source span, and a reviewer.
5. **Aligns**: maps candidates to an adopted ontology profile (BFO/CCO subset, domain ontology, SKOS) with SKOS-grade match strength.
6. **Projects**: exports to open standards, declaring what each projection preserves and loses.
7. **Reports**: a GapReport, a conformance report, a drift report, and an Executive Brief where every sentence is cited.
8. **Watches**: re-run on a new bundle and get a diff — schema drift becomes a build failure, not a surprise.

---

## 5. The pipeline, stage by stage

| Stage | What happens | Deterministic? | Output |
|---|---|---|---|
| 0 **Register** | every artifact hashed, dated, owner-attributed, announced | yes | `source`, `span` rows |
| 1 **Parse** | DDL or `information_schema` export, dbt YAML, catalogs, existing glossaries/SKOS, .docx, .mbox, .vtt, code normalized | yes | structural model per source |
| 2 **Extract structure** | tables→classes, FKs→relations, CHECKs→constraints, comments→definitions | yes | candidates with `table.column` provenance |
| 3 **Extract prose/email/tickets** | definitions, decisions, disagreements, questions, steward evidence | model-assisted, span-bound | candidates with spans |
| 4 **Sense-match** | tether terms to Synapedia senses, or mark unresolved | lookup + proposals | `sense` rows |
| 5 **Reconcile** | dedupe; merge only identical evidence; conflict rows for different definitions | yes | conflict rows, no silent merge |
| 6 **Stand** | candidate → corroborated (2+ independent source classes) → accepted (named ratifier) | policy | standing ladder |
| 7 **Assemble** | IS-A lattice; cycle/dangling checks; coverage | yes | assembly + stats |
| 8 **Gate** | coverage report; competency-question smoke set; GapReport | yes | gates |
| 9 **Review** | accept/reject/edit/defer; each accept writes an event and an actor | human | review events |
| 10 **Project** | SKOS/OWL/SHACL/JSON-LD/Cypher/SQLite; loss report; conformance | yes | exports |
| 11 **Diff / CI** | drift report; non-zero exit on unowned/unresolved/drift | yes | drift report |

**Model discipline:** the LLM may propose a candidate, a definition, or a mapping. It may not assert, promote, or mint. Every model output carries model ID, version, and the span it read. Temperature-zero where possible; the candidate is re-runnable.

**Baseline import (P1).** Enterprises rarely start clean. The Workbench can ingest an existing glossary, taxonomy, or SKOS scheme and reconcile it: what matches, what is new, what is missing, what conflicts. It augments the existing glossary; it does not replace it.

---

## 6. What comes out

### 6.1 The store

- **Standalone mode:** a local SQLite database, `studio.db`, using the same claim-shaped tables.
- **UMS mode:** the same tables inside the UMS ledger, so type claims share standing and provenance with prose and tabular claims.

### 6.2 The exports

| Output | Format | Audience |
|---|---|---|
| Candidate register | **YAML / JSON** + Markdown | governance, automation |
| SME review pack | **CSV / XLSX** | reviewers who live in Excel |
| Concept scheme | **SKOS Turtle** + JSON-LD | vocabulary, Protégé, PoolParty |
| Ontology module | **OWL Turtle** (candidate/accepted split) | external reasoner, standards |
| Shapes | **SHACL Turtle** | validation without inference |
| Graph DDL + seed | **Cypher** | Neo4j, property graph |
| Typed store | **SQLite `ontology.db`** | plain SQL, portable |
| Alignment Pack | **YAML / JSON** | interoperability contract |
| Query pack | **SPARQL + Cypher** | day-one usefulness |
| GapReport + declared loss | **Markdown** | honesty, audit |
| Executive Brief | **Markdown / PDF** | CDO, exec |
| Drift / impact | **Markdown + JSON** | CI |
| Evidence bundle | **ZIP** (manifest + artifacts + checksums) | user corpus → Studio; optional packaging |

**Does it export something?** Yes — JSON, YAML, CSV, XLSX, Markdown, Turtle (SKOS/OWL/SHACL), JSON-LD, Cypher, and a portable SQLite database.
**Does it write to SQLite?** Yes — `studio.db` in standalone mode, or the UMS ledger in integrated mode; plus `ontology.db` as a portable export.
**Does it write XLSX?** Yes — for the candidate register and the SME review pack.
**Does it write JSON/YAML?** Yes — for automation, the bundle format, and the Alignment Pack.
**Does it write Turtle?** Yes — SKOS, OWL, and SHACL.
**Does it write Cypher?** Yes — DDL plus seed.
**Does it write SPARQL?** It emits a query pack, not a store; the reader runs it against their own endpoint.

### 6.3 What it refuses to output

- It does not emit "the truth." Every export is a projection with a declared loss.
- It does not emit a single ontology quality score. The vector is the product; a scalar hides which field moved.
- It does not emit a projection with an empty loss report. That fails the build.
- It does not merge conflicting definitions. Both stay; the chosen one gets a holder and a date.

---

## 7. Architecture

### 7.1 One product, three modes

```
USER-SUPPLIED FILES                    LEDBETTER WORKBENCH
───────────────────                    ───────────────────
schema/   DDL, dbt YAML, ORM models    Discover: register, parse, extract,
documents/ DOCX, PDF, MD, HTML         reconcile, conflicts, domains
email/    MBOX, EML, MSG               Model:    compile draft model, patterns
tickets/  Jira/ADO CSV, JSON           Govern:   standing, authority, scope,
code/     PY, CS, JAVA, SQL, TS        version, alignment, export
glossaries/ XLSX, CSV, SKOS, JSON
samples/  CSV, JSON (optional)
        │
        ▼
  local corpus + optional manifest
        │
        ▼
  studio.db or UMS ledger
        │
        ▼
  SKOS / OWL / SHACL / JSON-LD
  Cypher / SQLite / XLSX / YAML
  GapReport / Executive Brief
```

No downloader. No credentials. No source connection. The customer exports; Ledbetter reads.

### 7.2 Components

- **Corpus registrar** — hash, path, size, source folder, optional manifest, scope, PII flags.
- **Format detector** — manifest declaration → extension → magic bytes → structural probe → semantic probe → `unknown`.
- **Parsers** — DDL/SQL, dbt YAML, JSON/JSONL, XML, CSV, DOCX/PDF/HTML/MD, MBOX/EML, Jira/ADO exports, code ASTs, XLSX, SKOS/OWL.
- **Profiler (optional)** — null rate, distinct count, top values, patterns, keys, FDs, inclusion dependencies, value overlap.
- **Candidate engine** — classes, properties, relations, constraints, definitions, decisions, questions, stewards, domains.
- **Conflict engine** — disagreement types, holders, dates, keep-both.
- **Compiler** — ModelPlan: table roles, class/property/relation assignment, taxonomy, mereology, value objects, enums, constraints, patterns, exceptions.
- **Standing/review** — ladder, review events, actors, bulk review.
- **Alignment** — profile registration, correspondence proposals, match strength, loss preview.
- **Projection/exporters** — per-format, each with a loss report.
- **Reports** — Executive Brief, drift, authority register, GapReport.

### 7.3 Ingest contract

- A folder or ZIP of user-supplied files. A plain folder works; a manifest is optional.
- No downloader, no connectors, no live database introspection, no credentials, no network calls.
- The app records what it actually read; declarations in the manifest outrank inference.
- Unknown files become `kind=unknown` and a GapReport item, never a crash.
- The customer owns the export scope; the app owns the evidence trail.

### 7.4 Data model

Core tables: `source` · `artifact_span` · `sense` · `type_candidate` · `candidate_evidence` · `definition_claim` · `disagreement` · `profile` · `mapping` · `review_event` · `projection_run` · `conformance_result` · `gap_item` · `steward_candidate` · `competency_question` · `drift_event` · `domain` · `domain_membership` · `design_decision`.

Four design choices:
1. Evidence is a join table, not a column.
2. Definitions are claims, not fields.
3. Mappings are rows with status.
4. Scope is part of the claim — global, or a scope ref per DECISIONS D11; scope survives export or the loss report says it was dropped.

### 7.5 LLM discipline

- The model proposes; the program commits.
- Every proposal carries model ID, version, prompt version, and the span it read.
- No candidate without a span.
- The reviewer can always see what the model suggested and override it.

### 7.6 Deployment

- **CLI:** `lb ingest`, `discover`, `model`, `review`, `align`, `export`, `validate`, `report`, `diff`, `ci`, `serve`.
- **GUI:** local web UI served by the CLI, wrapped with `pywebview` for a Windows executable.
- **Air-gap:** no network calls except an optional local LLM endpoint.
- **No Collector:** file-in only; the customer supplies the corpus.

---

## 8. Integration with SGF/UMS — and standalone use

### 8.1 The four contracts

1. **UMS is the home.** Type claims live in the UMS ledger; an accepted type assignment is a `BE` predication with standing, basis, and time. No second home; the ontology module is rebuilt from accepted claims.
2. **SGF supplies the grammar.** Relation candidates validate against the closed fifteen roles. A `related_to` candidate becomes a gap item, not a quiet edge.
3. **Synapedia supplies the vocabulary.** Terms tether to canonical senses or stay explicitly unresolved. Never invent a public ID.
4. **The profile is a projection target.** An external ontology is registered with version, IRI, license, and reasoning profile. Alignment is a mapping row with SKOS-grade match strength. The Alignment Pack is the projection contract.

### 8.2 Standalone mode

**Yes, it works without SGF/UMS.** The Studio runs against its own `studio.db` with the same claim-shaped tables. You get:
- candidate extraction and reconciliation;
- conflicts and review;
- alignment to any profile;
- standards exports;
- reports and drift.

You still get standing for type claims. What you lose is the **cross-lane join** with prose and tabular claims — the ability to answer a question that needs a table row and a sentence in the same home — and the shared ledger's cross-lane authority decisions. That is the honest trade, and it is a trade, not a failure.

**Standalone is a first-class mode, not a demo mode.** It uses the same bundle format, the same review model, the same alignment, and the same exports. Only the home changes.

### 8.3 Lock-in statement

**No lock-in.** The bundle format is open; the store is SQLite; the exports are standards. A customer can leave with their data. UMS is an optional backend, not a dependency; file-drop is the only input mode. The Workbench's value is the analysis and governance, not the storage.

---

## 9. Features

**Ingestion**
- Bundle ingestion with manifest, hash, and scope verification.
- File-drop ingestion with layered type detection and a refusal path.
- Parsers: DDL/SQL, dbt manifest, JSON/JSONL, CSV/TSV, XML, YAML, Markdown/text, MBOX/EML, DOCX/XLSX/PPTX/PDF.
- No downloader or connector adapters: the customer supplies exports. Parser coverage expands by file format, not by source API.

**Extraction**
- Structural: tables, columns, keys, constraints, comments.
- Prose: definitions, IS-A statements, caveats, decisions, open questions.
- Communications: decisions, dissent, rationale, steward evidence.
- Code (roadmap): identifiers, enums, validation, docstrings, deprecations, migrations.

**Reconciliation**
- Entity linking to schema objects.
- Dedupe and clustering.
- Disagreement typing: contradiction, different question, granularity, scope, time, vocabulary, evidence, error.

**Governance**
- Standing ladder with corroboration by independent source class.
- Review queue with evidence pane.
- Authority claims with scope, basis, actor, effective date, review date.
- Keep-both; no silent merge.
- Audit trail of review events.

**Alignment**
- Profile registry (BFO/CCO subset, domain, SKOS).
- Mapping with match strength and evidence.
- Alignment Pack.
- Adapter manifest.

**Projection**
- SKOS, OWL, SHACL, JSON-LD, Cypher, SQLite, Mermaid.
- Non-empty loss report enforced.
- Conformance report.

**Operations**
- CLI and local GUI.
- CI mode with exit codes.
- Drift detection and impact.
- Authority debt metric.

---

## 10. What it accomplishes

### 10.1 Outcomes

- A **candidate type register** from artifacts the company already owns, in hours rather than months.
- A **conflict map** that shows where teams disagree, with holders and dates, instead of a forced merge.
- **Authority decisions** that are scoped, recorded, and reviewable.
- **Standards exports** that feed Protégé, GraphDB, Neo4j, Stardog, dbt, or a catalog.
- A **GapReport** that states what could not be determined, and why.
- An **Executive Brief** that a CDO can read and a regulator can audit.
- **Drift detection** that turns schema change into a build failure.

### 10.2 Metrics

| Metric | Label | Definition |
|---|---|---|
| Time to first candidate register | measured | ingest → register on a named corpus |
| Typed coverage | measured | candidates with evidence ÷ proposed |
| Corroboration rate | measured | corroborated ÷ candidates |
| Conflict yield | measured | open conflicts per 100 terms |
| Unresolved rate | measured | unresolved ÷ candidates (a feature, not a failure) |
| Review throughput | measured | accepts per reviewer-hour |
| Conformance pass rate | measured | SHACL-conformant rows ÷ rows |
| Authority debt | measured | unresolved claims × downstream dependents |
| Time to first defensible answer | designed | a business question answered with provenance |

### 10.3 ROI sketch (a deployment computes its own numbers)

- **Avoided mappings:** N systems with N² pairwise mappings → N alignments against a pivot.
- **Avoided review:** clustering and materiality turn thousands of claims into hundreds of decisions.
- **Avoided rework:** drift caught at build time instead of after a dashboard is wrong.
- **Avoided audit cost:** authority chains and spans answer questions that otherwise take analyst-weeks.
- **Break-even at the second integration:** the first failed integration pays for the tool; the second is profit.

No number is claimed here; the arithmetic is deployment-specific.

### 10.4 The reasoning boundary: what the Workbench leaves to a reasoner

> The whole reasoner debate assumes the ontology exists. The Workbench is about where it comes from, and who stands behind it.

The Workbench does not embed a reasoner. It produces an **OWL 2 module** — a candidate TBox and an accepted TBox, with an optional ABox — that an external reasoner consumes. The split is deliberate: the Workbench governs which types are accepted; the reasoner computes what follows from the accepted axioms.

**What a reasoner reads.** Turtle, RDF/XML, or OWL/XML, usually loaded into a triplestore (GraphDB, Stardog, Jena, RDF4J, RDFox) or an OWL API application (HermiT, ELK, Openllet). Neo4j via Neosemantics (n10s) takes Turtle as the interchange format but stores a property graph; its inference is limited to subClassOf/subPropertyOf-style materialization, not full OWL DL. Relational data reaches a reasoner through an explicit mapping layer — OBDA/R2RML, Ontop, or an ETL that emits triples. A reasoner does not know which SQL column maps to which ontology property; that mapping is explicit.

**What a reasoner is good for:** classification and subsumption; consistency checking; transitive and multi-hop entailment; defined-class membership; disjointness and cardinality constraints.

**What a reasoner is not good for:** truth, standing, authority, or provenance; closed-world absence (absence is not negation); temporal validity (OWL 2 has no standard temporal semantics); transactions, side effects, or OLTP request paths; and label mapping.

**The distinction that matters most: label mapping is not reasoning.** Renaming columns, aligning synonyms, and reconciling definitions is semantic-layer and governance work. A reasoner does not read column names; it reads axioms and instances. If the problem is "our columns have different names," you need a mapping contract and a catalog, not a reasoner. If the problem is "we cannot compute which assemblies contain an embargoed component without recursive code," a reasoner may earn its place.

**When to use what:**

| Need | Tool |
|---|---|
| CRUD, transactions, simple validation | SQL / application code |
| Recursive traversal, multi-hop graph queries | Cypher, Gremlin, SQL CTE |
| Closed-world data quality and shape | SHACL, dbt tests, SQL constraints |
| Classification/consistency over changing axioms; multi-hop entailment; standards interchange | OWL reasoner (EL/RL/DL), often materialized |
| Natural language → query/definition; extraction; mapping suggestions | LLM, with deterministic execution and tests |
| Find the types, reconcile definitions, align to a profile, govern authority | **Ledbetter Workbench** |

**Two honest caveats:**

1. **Sound and complete is relative to the axioms and the profile.** HermiT and Pellet are sound and complete for OWL 2 DL under direct semantics; ELK is sound and complete for OWL 2 EL. That does not mean the ontology is correct, the data is correct, or the mapping is correct. Determinism is not truth. OWL 2 DL is NEXPTIME-complete in the worst case; EL and RL are tractable; OWL Full is undecidable.
2. **The reasoner does not acquire standing.** An inferred classification is not a source assertion. The Workbench records the accepted type claim; the reasoner's entailment is a derived fact, not an institutional decision. If an inference matters, it must be promoted by a named ratifier like any other claim.

**Who insists on a reasoner, and why it matters:**

| Legitimate reasons | Illegitimate reasons |
|---|---|
| regulated verification where a wrong classification has legal or safety consequences | deliberate misrepresentation |
| multi-vendor standards that must outlive any one application | sunk cost in a semantic-web toolchain |
| long-lived interoperability across organizations | "ontology = diagram" |
| genuinely combinatorial classification over changing axioms | formal purity for its own sake |
| audit requirements for a formal, repeatable derivation | procurement checkbox |

The honest test: **does the rule require classification or entailment over a changing axiom set, and does a wrong answer have legal or safety consequences?** If yes, a reasoner may earn its place. If no, use SQL, Cypher, SHACL, or an LLM with tests. Many enterprise "ontology" requests fail this test; the Workbench should say so.

**LLM or reasoner?** Not either/or. An LLM is a translator: it turns a question into a query or a draft axiom. A reasoner is an executor: it computes entailments deterministically. The hybrid — LLM proposes, deterministic engine executes — is the pattern that works. The Workbench supplies the typed evidence and the mapping contract; it does not choose the engine.

---

## 11. What it does not do

- No embedded reasoning. It exports an OWL module for an external reasoner when one is warranted; it does not infer into standing or authority.
- No ungoverned label mapping. A column-to-property mapping is a reviewed claim, not a guess; a reasoner does not perform it.
- No OWL editing. It exports modules; Protégé and friends edit them.
- No graph database. It exports Cypher and SQLite.
- No data catalog. It reads catalogs and can feed them.
- No master data management. It governs definitions and mappings, not golden records.
- No automatic adjudication of conflicts.
- No claim of BFO/CCO compliance; only declared alignment.
- No entity resolution across instances (that is UMS grounding).
- No cloud service. Local-first is a requirement.
- No "truth." Every export is a projection with declared loss.

---

## 12. Security, privacy, procurement

- **No credentials.** The Workbench never connects to a source; the customer supplies files.
- **No telemetry.** No network calls except an optional local LLM endpoint.
- **Air-gap friendly.** A folder on disk is the input; there is no crawl or scheduled fetch.
- **Redaction.** User/export-level masking; Studio redaction before projection or external export.
- **Audit.** Bundle hashes, review events, drift events, authority decisions.
- **RBAC/SSO:** roadmap (P3). Today, reviewer identity is recorded per event.
- **Encryption:** disk-level today; bundle encryption and signing are roadmap.
- **Deployment:** CLI, local web, Windows exe; Docker and Helm roadmap.
- **Certifications:** none claimed yet. Do not pretend otherwise in procurement.

---

## 13. Licensing and pricing

- **Open core:** the bundle format, the CLI, and the core Studio are intended to be Apache-2.0.
- **Commercial:** team features (SSO, RBAC, scheduling, support), parser/exporter packs, and enterprise packaging.
- **Pricing:** not set. Pilot pricing is the likely first motion.
- **Exit:** open formats and SQLite mean a customer can leave with their data.

---

## 14. Roadmap

| Phase | Scope | Acceptance |
|---|---|---|
| **P0** | DDL/dbt ingestion → candidate register → Markdown coverage report, span on every row | demoable in a sitting; JSON export valid |
| **P1** | prose/email extractors; conflicts; steward candidates; baseline glossary import | seeded corpus yields ≥1 conflict with two holders and dates; an existing glossary reconciles with new/missing/conflicting report |
| **P2** | SKOS/OWL/SHACL/Cypher/SQLite/**XLSX** exporters; loss report; conformance; PII pass | loads in Protégé/GraphDB; SHACL runs; redaction pass documented |
| **P3** | GUI; Alignment Pack; diff; RBAC; bulk review | reviewer accepts end-to-end; drift flagged; a reviewer triages 100 candidates without one-by-one clicks |
| **P4** | query pack; packaging | CQs run; exe on a clean machine |

---

## 15. Questions and answers

### 15.1 Business managers

**"What is it in one sentence?"**
A workbench that finds the ontology your company already has, shows where teams disagree, lets you decide what governs, and exports the result in open standards.

**"What does it solve that our catalog doesn't?"**
Catalogs store metadata about tables and reports. Ledbetter Studio extracts **types and definitions from prose, email, tickets, and code**, surfaces disagreements, and records authority decisions. It can feed your catalog.

**"How long until value?"**
The first candidate register from a DDL/dbt dump is a same-day exercise (P0). A bounded pilot with documents and email is 30–60 days.

**"Who has to be involved?"**
A data architect to run it, one or two stewards to review, and an executive sponsor for the authority decisions. No consultancy required.

**"What does it cost?"**
Not set. Expect open-core plus a commercial tier for team features and support. A pilot is the first motion.

**"Does it replace an operational ontology platform, a catalog, or an editor?"**
No. It sits upstream: the platform sells the operational layer, the catalog the metadata layer, the editor the canvas — and the Workbench finds and governs the types they assume you already have, handing them over as **design input**: the register, the definitions, the conflicts, the alignment pack. Direct ingestion by any of them is not claimed.

**"Is our data safe?"**
The Workbench holds no credentials and makes no network calls. You supply the files; email never leaves the machine. No telemetry.

**"What if we don't use SGF/UMS?"**
It runs standalone on `studio.db`. You lose the cross-lane claim ledger, not the workbench.

**"How do we measure success?"**
Authority debt, conflicts resolved, time to a defensible answer, coverage, review throughput. Not class count.

**"What are the failure modes?"**
Garbage in (bad exports), review capacity, political resistance to recording authority, extraction quality on messy sources. The GapReport makes the first and fourth visible.

**"Can we pilot?"**
Yes — one corpus, one profile, one review group, 30–60 days, measured against the metrics above.

**"What's the exit?"**
Open bundle, SQLite, standards exports. You leave with your data.

**"Can we import our existing glossary?"**
Yes — baseline import (P1): match it against the customer's Excel/SKOS and report new, missing, and conflicting. It augments the glossary; it never replaces it.

**"Can it connect live to our database?"**
No. The Workbench is file-in only: a DDL dump or `information_schema` export is the input. It does not connect to a database, and it never writes.

**"We have a thousand candidates. How do we review them?"**
Clustering and materiality reduce the set; bulk review (P0 of the GUI) lets a reviewer accept a rule, not a thousand clicks. The queue is a filter over the register, not the whole register.

### 15.2 Data architects / KG engineers

**"What formalism?"**
OWL 2 / RDFS / SKOS / SHACL. It exports an OWL module for an external reasoner; it does not embed one.

**"Does it reason?"**
No. It exports modules; a reasoner runs externally. It does not infer into standing or authority.

**"Do I need a reasoner?"**
Only if the problem is classification or consistency over changing axioms at scale — multi-hop entailment, defined classes, disjointness, cardinality — and a wrong answer has legal or safety consequences. If the problem is naming consistency, column mapping, or reconciling definitions, you need a semantic layer and governance, not a reasoner. The Workbench exports an OWL module when a reasoner is warranted; it does not pretend to be one.

**"Will an LLM replace the reasoner?"**
No. An LLM can propose a query or a draft axiom; it cannot guarantee soundness or repeatability. The hybrid is LLM as translator, deterministic engine as executor. The Workbench supplies the typed evidence and the mapping contract; it does not choose the engine.

**"Does it map `cust_nm` to an ontology property?"**
It discovers candidate mappings and aligns them to a profile; the mapping is a governed claim with evidence. It does not magically know the mapping, and it does not need a reasoner to do it. A reasoner reads axioms and instances, not column names; the mapping layer is explicit — R2RML, OBDA, Neosemantics, or an ETL that emits triples.

**"How does it handle n-ary relations?"**
Predication with a hub and role bindings; reification is an export decision, declared in the projection contract.

**"How does it handle identity?"**
Canonical IDs via Synapedia; unresolved terms stay unresolved. Never a minted public ID.

**"How does it handle time?"**
Bitemporal: asserted, effective, recorded, valid, system clocks.

**"How does it handle provenance?"**
Every claim cites a span; every review writes an event; every bundle has a hash.

**"Versioning?"**
Profile versions, type versions, drift events, and `diff`.

**"Incremental runs?"**
P1: schedule/watch, delta re-extract, resumable runs. The first run is a batch; the steady state is a pipeline.

**"Can multiple reviewers work at once?"**
Not in v1: local single-user. Shared workspace, roles, and audit export are P3; the standing ladder's named ratifier is real only when identities are real.

**"Can I edit the ontology?"**
Not in the Studio. Export to Protégé/TopBraid and edit there; re-import the profile.

**"Can I import OWL?"**
Yes, as a profile and prior art for alignment.

**"How does it compare to Protégé/TopBraid/Stardog?"**
Complement. They author, store, and reason; the Studio finds, reconciles, governs, and projects into them.

**"How does it compare to Collibra/Alation/DataHub?"**
Catalogs are metadata systems; the Studio is an evidence-to-type workbench. It can feed catalogs.

**"How does it compare to an operational ontology platform?"**
Upstream bridge, not an operational layer. It produces evidence-backed types and open exports that can inform or seed a platform build — direct ingestion is not claimed.

**"Scale?"**
SQLite local today; Postgres roadmap. The target is 100k spans; pagination and virtualization are roadmap, and should be stated honestly.

**"Integrations?"**
File bundles today; no connectors by design. Exports to triplestores, Neo4j, dbt, catalogs.

**"Can I trust the LLM?"**
The model proposes, the program commits. Every proposal carries model ID, version, prompt version, and span. Temperature-zero where possible; re-runnable.

**"Can I use my own ontology?"**
Yes — profile registry and adapter manifest. BFO/CCO, domain ontology, or SKOS.

**"Open world vs closed?"**
The Studio does not reason, so it does not close the world. Classification is a claim; absence is not negation.

**"Competency questions?"**
Mined from documents/email, executed against exports; unanswered ones become gap items.

**"What about SHACL?"**
Validation, not truth. A failed shape means non-conformance, not a false source claim.

**"What about OWL domain/range?"**
They are inference mechanisms, not constraints. The Studio treats them accordingly.

### 15.3 Professional ontologists

**"Is this BFO-compliant?"**
No. It supports **declared alignment** to BFO/CCO, not compliance. The distinction is stated openly.

**"Does it conflate taxonomy and ontology?"**
No. It distinguishes lexicon, vocabulary, taxonomy, ontology, profile, and constraint.

**"Does it handle universals vs instances?"**
Types are candidates; instances are claims. A type assignment is a `BE` predication.

**"Does it handle dispositions, roles, qualities?"**
As candidate properties and profile mappings. It does not invent a BFO category for them.

**"Does it handle temporal regions?"**
Time is a role and an interval. BFO's demand for temporal regions as first-class entities is a known alignment gap, recorded rather than papered over.

**"Part-whole?"**
Relations with roles; profile mapping. No automatic transitivity.

**"What is the authority model?"**
Claims with scope, basis, actor, effective date, review date. Not automatic; not a score.

**"Provenance vs ontology?"**
Separate. PROV-O is an optional export vocabulary; it does not define the sense of a term.

**"Ontology versioning?"**
Profile versions and type versions; historical queries carry their version dependency.

**"Reasoner integration?"**
Export and run externally. The Studio does not claim inference.

**"SHACL vs OWL constraints?"**
SHACL validates; OWL infers. The Studio uses SHACL for conformance and treats OWL domain/range as inference.

### 15.4 Security / procurement

- **SSO/RBAC:** roadmap; today reviewer identity is per-event.
- **Audit:** bundle hashes, review events, drift, authority decisions.
- **Encryption:** disk today; bundle encryption/signing roadmap.
- **Deployment:** CLI, local web, Windows exe; Docker/Helm roadmap.
- **Air-gap:** yes.
- **Telemetry:** none.
- **Retention:** customer-controlled; local.
- **Certifications:** none claimed yet.

### 15.5 AI / RAG engineers

**"Is this RAG?"**
No. It produces typed context and claims with provenance. RAG is one projection type; the Studio can feed it.

**"Does it need embeddings?"**
Optional for similarity; not required.

**"Does it fine-tune?"**
No.

**"Does it ground LLM output?"**
It provides typed context and admits model output as a claim with provenance and standing. It does not certify truth.

**"Can it evaluate hallucination?"**
It can compare claims to evidence and surface unsupported claims; it cannot prove truth.

**"Does it replace a vector DB?"**
No. It feeds projections; vector search remains a projection type.

**"Can agents write back?"**
Yes, as claims with provenance; promotion is gated.

---

## 16. Competitive positioning (one line each)

- **Protégé / TopBraid** — authoring and editing; the Studio is ingress and governance, and exports to them.
- **Stardog / GraphDB** — store and reason; the Studio feeds them.
- **Collibra / Alation / DataHub / Purview** — catalogs; the Studio extracts evidence and can feed them.
- **Operational ontology platforms** — operational ontology; the Workbench is the upstream bridge.
- **Neo4j** — graph database; the Studio exports Cypher.
- **dbt** — transformation; the Studio ingests the manifest and adds the type layer.
- **Reltio / Informatica MDM** — golden records; the Studio governs definitions and mappings, not master data.
- **LLM ontology generators** — a competing derivation method, not a downstream consumer; the Studio refuses unprovenanced classes.

### 16.1 Operational ontology platforms: the structural difference

| Axis | Operational platform (typical) | Ledbetter Workbench |
|---|---|---|
| **Where the ontology comes from** | authored in-platform during a paid engagement | extracted from DDL, docs, email, and tickets at day zero |
| **Discovery phase** | the engagement's Phase 0 — billed, human | the product itself — hours, on your laptop |
| **Definition conflicts** | resolved by forward-deployed engineers in spreadsheets and pipelines | first-class: keep-both, holders, dates, six rulings, scope |
| **Type governance** | in-platform type system with platform governance | standing ladder with named actors and append-only events |
| **Portability** | ontology lives in the platform; leaving means rebuilding | open formats + SQLite; the export is the product |
| **Projection honesty** | the platform shows what it holds | declared-loss report mandatory; GapReport for what it could not determine |
| **Deployment** | cloud/VPC platform, security org, contracts | laptop, local-only, air-gap; no credentials at all |
| **Cost shape** | enterprise license + professional services | open core; pilot-first |
| **Maturity** | shipped and battle-tested | workbench-scale, built and tested |

**Are we better?** Not overall. On connectors, actions, apps, RBAC, certifications, and support, the operational platforms are ahead and will be for years. On the axes that define this product — day-zero discovery, definition-conflict governance, typed standing, declared-loss exports, and portability — they do not compete, because their engagement starts where our output begins. **We are not a competitor; we are the prequel.**

**Feeding a platform means design input, not ETL.** The reliable handoff is the register, the definitions, the conflicts, and the alignment pack — the team building a platform ontology uses them to decide what to model and why. Platform-scale buyers get the complement story; workbench-scale buyers get the layer they can afford without a platform program. Direct ingestion by a platform is not claimed.

---

## 17. Glossary

**Candidate** — a proposed type, property, relation, constraint, definition, decision, question, or steward, with evidence.
**Corroborated** — supported by two or more independent source classes.
**Accepted** — ratified by a named human with authority.
**Conflict** — two or more claims that disagree; kept visible, not merged.
**Alignment Pack** — the versioned mapping contract to an ontology profile.
**Projection** — an export that declares what it preserves and loses.
**Loss report** — the declaration of what a projection dropped; must be non-empty.
**Gap item** — something that could not be determined, with a reason.
**Bundle** — the user-supplied corpus plus an optional manifest, artifacts, and checksums.
**Authority claim** — a scoped decision about which claim governs, with actor and dates.
**Standing** — the institutional status of a claim.
**Span** — the source range that supports a claim.
**Profile** — the declared external ontology and its version.
**Match strength** — exact, close, broader, narrower, related, candidate, rejected.
**Reasoner** — an external engine that computes entailments from OWL axioms; the Workbench exports to it but does not embed one.
**Inference** — a fact a reasoner derives from axioms and assertions; it does not acquire standing or authority.
**Mapping** — a governed claim that a source table/column corresponds to a profile class or property; a mapping is not reasoning.
**Domain** — a scope claim proposed from evidence and ratified by a human; not a folder.
**Scope** — the applicability of a definition: domain, legal entity, jurisdiction, product, channel, process, or population.
**Baseline import** — reconciling an existing glossary/SKOS against candidates; reports new, missing, conflicting; augments, never replaces.
**Bulk review** — accepting or rejecting a class of candidates by rule, with keyboard triage and undo, instead of one-by-one.

---

## Appendix A — Output formats at a glance

| Format | Extension | Use |
|---|---|---|
| SQLite | `.db` | canonical local store / portable typed store |
| JSON | `.json` | automation, bundles, registers |
| YAML | `.yaml` | manifests, alignment packs, config |
| CSV | `.csv` | review packs, triads |
| XLSX | `.xlsx` | business review |
| Markdown | `.md` | reports, briefs, gap reports |
| Turtle | `.ttl` | SKOS, OWL, SHACL |
| JSON-LD | `.jsonld` | web interchange |
| Cypher | `.cypher` | Neo4j DDL + seed |
| Mermaid | `.mmd` | human-readable data shape |
| ZIP | `.zip` | user corpus bundle (optional) |

## Appendix B — Bundle manifest (minimum)

`bundle_schema`, `bundle_id`, `packager` (name, version, prepared_by), `captured_at`, `scope` (source folders, date range, file count), `artifacts[]` (path, kind, system, owner, record_count, bytes, sha256, pii), optional `encryption`, optional `signature`.

## Appendix C — CLI (representative)

```
lb inspect ./dump
lb ingest ./dump --manifest manifest.yaml --dry-run
lb extract --all
lb candidates list --standing candidate --kind class
lb conflicts list --open
lb review --queue out/review.yaml --actor d.okafor
lb align --profile bfo-cco-subset@2.0 --out out/alignment-pack.yaml
lb export --formats skos,owl,shacl,jsonld,cypher,sqlite,xlsx --out dist/
lb validate --shapes dist/shapes.ttl
lb report --audience exec --out out/brief.md
lb diff runs/38 runs/39 --impact
lb ci --fail-on unresolved,unowned,drift
lb serve --port 8765
```