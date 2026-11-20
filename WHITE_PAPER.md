# LEDBETTER WORKBENCH — WHITE PAPER
### The ontology already exists. The work is making it explicit, governed, and portable.

> **Status: design-era white paper (2026-11-06).** The argument still holds; the capability list does not. See [CAPABILITIES.md](CAPABILITIES.md) for what exists.


**Version:** 1.0 · 2026-11-06
**Companion documents:** `PRODUCT_DESCRIPTION.md` v2 (design detail) · `SPEC.md` (technical contract) · `DECISIONS.md` (authority record) · `FAQ_50_QUESTIONS.md` (quick answers).
**Status:** a designed product, not yet shipped. Every claim in this paper is labeled **built**, **specified**, or **roadmap**. Nothing is claimed as measured unless a named corpus is cited.

---

## Executive summary

Every enterprise already has an ontology. It is distributed across database schemas, dbt models, ETL jobs, dashboards, Confluence pages, Jira tickets, application code, and years of email between architects and subject-matter experts. It is implicit, inconsistent, undocumented, and frequently contradictory. The work that consultancies bill eighteen months for is not authoring it from a blank canvas. It is **archaeology, reconciliation, and governance**.

**Ledbetter Workbench** is a local-first, **file-based** workbench for that work. The customer supplies a folder of exports — DDL, dbt YAML, JSON, XML, CSV, documents, email, tickets, code, glossaries. The Workbench never fetches, connects, or holds a credential. It turns the corpus into a governed type layer: candidate classes, properties, relations, constraints, definitions, disagreements, and authority decisions — each with a source span, a standing, an author, and a time.

It is not an ontology editor, not a graph database, not a data catalog, and not a reasoner. It is the layer **before** those. It finds the ontology a company already has, shows where its teams disagree, records which claim governs, and exports the result in open standards — plus an honest report of everything it could not settle.

**One line:** *Find the ontology already in your data — then govern it.*

**The bet that makes it different:** a type is a **claim**. It can be challenged, corroborated, superseded, and scoped. That makes the type layer auditable by the same machinery as the prose and the tables, instead of a diagram that drifts from operations.

**Status, stated plainly:** the SGF prose pipeline behind the optional integration lane is measured — 10/10 fixtures, 0.9943 round-trip composite. The Workbench itself is at P0: its first slice (DDL/dbt file ingestion → candidate register) is specified and is the next build. Its extractors, authority model, bundle contract, and exporters are specified. The GUI, Alignment Pack emit, diff/CI, bulk review, baseline glossary import, and multi-user support are roadmap. This paper does not upgrade those labels.

---

## 1. The thesis: the ontology already exists

A relational schema is a shadow of an ontology. Tables are classes, columns are properties, foreign keys are relationships, check constraints are constraints, and comments are definitions — when they exist. A dbt model, a LookML view, a Power BI dataset, an ETL job, and a Confluence page each carry another partial copy of the same conceptual model. An email thread from 2023 carries a decision that never reached any of them.

The company does not lack an ontology. It lacks an **explicit, governed, evidence-backed** one.

That distinction matters because it changes the work:

- The question is not "what should our ontology be?" It is "what does our organization already commit to, where does it disagree, and which claim is in force?"
- The deliverable is not a beautiful diagram. It is a **register** of types, definitions, relations, and decisions — with provenance and standing.
- The measure is not class count. It is whether a business question can be answered with a defensible, cited definition.

This is the layer the ontology market assumes is already done. It is the layer nobody sells.

---

## 2. Why now

Four pressures have made implicit ontology a board-level problem.

**AI needs typed context, not just embeddings.** Retrieval-augmented generation and agents can retrieve text, but they cannot tell whether a definition is current, who ratified it, or which department's meaning applies. Feeding unprovenanced types into a model makes hallucination structural. A typed, versioned, evidence-backed context layer is the missing grounding.

**Standards have arrived without operationalization.** Defense, intelligence, and regulated industries have adopted upper ontologies such as BFO and CCO as baselines. The mandate creates funded ontology roles, but adoption does not tell a company where its own `Customer`, `Loan`, or `WorkOrder` comes from. Alignment is declared; it is not compliance.

**Acquisitions and data mesh multiply schemas.** A company that has acquired a hundred companies has a hundred conceptual models. The integration response is usually N² mappings in spreadsheets and ETL code. The mappings die with the project, and the next integration rediscovers them badly.

**LLM-generated ontologies have made provenance the differentiator.** A model can produce a plausible class hierarchy in seconds. It cannot say which sentence in which document justified each class, which department disagrees, or who has authority to settle it. Plausibility is cheap; evidence is not.

The market is real, and it is mixed with hype. The useful question is not "do we need ontology?" It is "where does our ontology come from, who stands behind it, and what happens when two versions conflict?" That is the question this workbench answers.

---

## 3. The problem, as the customer lives it

| The pain | What it looks like |
|---|---|
| **The invisible ontology** | Every integration project re-does schema archaeology. Nobody knows what types already exist, or which are current. |
| **The definition civil war** | "Customer" means five things. The merge is forced, or the last writer wins, and the evidence disappears. |
| **The greenfield trap** | A twelve-to-eighteen-month authoring project in Protégé that drifts from operations before it ships. |
| **Ontology theater** | LLM-generated classes with confidence and no origin. |
| **Conformity theater** | Spreadsheet alignment; claimed conformance; nothing demonstrable. |
| **Silent drift** | The schema changed, the types froze, and nothing records when a classification changed or who changed it. |
| **AI amplification** | Unprovenanced types fed to RAG and agents make hallucination structural. |
| **Mappings die in the ETL** | The real integration knowledge sits in code nobody documents, and is re-derived badly on every new project. |
| **Lock-in anxiety** | Every ontology tool wants to become the place the knowledge lives. Leaving means rebuilding. |

The hard problem underneath the list is **authority at scale**. When thousands of fine-grained claims disagree, the question is not "which database is authoritative?" It is: how do you decide which claim is in force without a standing review team?

The answer is not a per-claim judgment. It is a decision system: policies at the level of `(domain, predicate, source-class)`, claim clustering, materiality tests, confidence bands, a learned reliability prior corrected for source dependency, and a recorded decision with a scope, a basis, an actor, and a review date.

### 3.1 Who it is for

| Role | Job to be done | What they get |
|---|---|---|
| **Data architect** | "Show me the type system my schemas already encode, and where they disagree." | candidate register + coverage report |
| **Ontology steward** | "Give me a review queue I can defend, with evidence for every accept." | conflict rows, evidence, standing ladder |
| **CDO / executive** | "Tell me what our data says, and what it cannot answer." | Executive Brief, authority debt |
| **AI / RAG lead** | "Give me typed context with provenance, not another embedding index." | JSON-LD/context bundle, GapReport |
| **Auditor / regulator** | "Show me when this classification changed and who decided it." | review events, drift report |
| **Security / procurement** | "Does it hold credentials? Does it phone home?" | no credentials; no network; local-first |

---

## 4. The approach

### 4.1 Evidence first

Nothing exists in the system without an origin. Every candidate cites a span: `table.column`, `file:line`, `message-id`, or `page/paragraph`. The customer supplies the corpus; the Workbench registers it, hashes it, and records what it actually read. A manifest is optional; a plain folder works.

The order is deliberate: **deterministic first, model-assisted only where language requires it.** Structural extraction from DDL, dbt YAML, and code is cheap, reproducible, and auditable. The model is used for prose, email, tickets, and transcripts — and even there it proposes, never asserts. Every model output carries a model ID, a version, a prompt version, and the span it read.

### 4.2 A type is a claim

A candidate moves through a standing ladder:

**candidate → corroborated (two or more independent source classes) → accepted (a named ratifier).**

Corroboration counts independent source classes, not rows. Two tables in the same database are one source class. Two business units whose schemas feed each other through ETL are correlated, not independent. The ladder records who accepted, when, on what basis, and when the decision should be reviewed.

The losing claim never disappears. It stays visible as `superseded`, `disputed`, or `scoped-out`.

### 4.3 Six rulings for a definition conflict

When two definitions disagree, the reviewer does not get a free-text box. They get six structured rulings:

| Ruling | Meaning |
|---|---|
| **A governs** | Definition A is in force. |
| **B governs** | Definition B is in force. |
| **Split** | The definitions refer to different concepts; separate candidates. |
| **Supersede** | The later ruling wins; the earlier keeps a valid-until date. |
| **Scope-partition** | Both are right, in different domains; each definition is assigned its scope, optionally with a global default. |
| **Defer / escalate** | The decision goes to a named decider with a dossier. |

Every ruling writes a review event with an actor, a rationale, and a scope. **Scope must survive export, or the loss report declares that it was dropped.** Flattening a domain-scoped definition into a global one at export time is a silent promotion, and it fails the build.

### 4.4 Domains and scope

"Which department does this definition belong to?" is itself an authority question. The Workbench proposes candidate domains from evidence — org data, catalog assignments, schema names, document ownership, email participants, ticket projects, BI ownership, regulatory boundaries — and a named human ratifies, renames, merges, splits, or rejects them. It never auto-assigns a term to a department.

**Scope is the primitive; domain is one kind of scope.** A definition may be scoped by business domain, legal entity, jurisdiction, product line, channel, process, or population. "Finance," "marketing," and "call center" are one dimension, not the only one. A term may belong to several domains; "no domain" is a valid answer.

The five-customer case is the test. Five definitions are not five domains. Diagnose first: same concept with different scope, different concepts sharing a word, subtype, supersession, contradiction, synonym, or error. If the concept is shared, use a core definition plus scoped profiles. If the referents differ, split the type. Domains scope the answer; they do not replace the diagnosis.

---

## 5. Architecture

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

**One product, three modes.** The customer supplies the corpus. Discover parses it; Model compiles a draft; Govern decides standing, authority, scope, version, alignment, and export.

**No downloader, no credentials, no network.** The Workbench reads a folder on disk. Its only optional network call is a local LLM endpoint.

**Standalone is first-class.** The Workbench runs against its own `studio.db`. If the customer also runs the UMS claim ledger, the type claims live inside it, share standing and provenance with prose and tabular claims, and there is no second home. If the customer does not, the Workbench still works; it loses the cross-lane join, not the workbench.

**Synapedia is read-only.** Terms tether to canonical senses, or stay explicitly unresolved. The Workbench never writes the public dictionary and never mints a public ID.

---

## 6. What it produces

| Output | Format | Audience |
|---|---|---|
| Candidate register | YAML / JSON + Markdown | governance, automation |
| SME review pack | CSV / XLSX | reviewers who live in Excel |
| Concept scheme | SKOS Turtle + JSON-LD | vocabulary, Protégé, PoolParty |
| Ontology module | OWL Turtle (candidate/accepted split) | external reasoner, standards |
| Shapes | SHACL Turtle | validation without inference |
| Graph DDL + seed | Cypher | Neo4j, property graph |
| Typed store | SQLite `ontology.db` | plain SQL, portable |
| Alignment Pack | YAML / JSON | interoperability contract |
| Query pack | SPARQL + Cypher | day-one usefulness |
| GapReport + declared loss | Markdown | honesty, audit |
| Executive Brief | Markdown / PDF | CDO, executive |
| Drift / impact | Markdown + JSON | CI |
| Evidence bundle | ZIP (manifest + artifacts + checksums) | customer corpus → Workbench; optional |

**The loss report is mandatory and must be non-empty.** Every projection drops something: standing, bitemporal time, holder identities, provenance annotations, scope. An export with an empty loss report is evidence that the exporter is not reporting, and it fails the build.

**No single ontology quality score.** The product reports a vector: coverage, unresolved rate, conflict count, review throughput, authority debt, drift. A scalar hides which field moved.

---

## 7. What it is not

- **Not a downloader or connector.** The customer supplies the files; the Workbench never fetches, connects, or holds a credential.
- **Not a reasoner.** It exports an OWL module for an external reasoner. It does not infer into standing, authority, or truth.
- **Not an ontology editor.** Protégé and TopBraid edit; the Workbench finds, reconciles, governs, and projects.
- **Not a graph database.** It exports Cypher and SQLite; it does not store the graph.
- **Not a data catalog.** It reads catalogs and can feed them.
- **Not master data management.** It governs definitions and mappings, not golden records.
- **Not an operational ontology platform.** Those platforms author an operational ontology inside the platform, usually with forward-deployed engineers. The Workbench extracts the ontology a company already has, governs the definitions, and exports in open formats. It is the upstream bridge; their engagement starts where its output begins.
- **Not a truth machine.** Every export is a projection with declared loss.

### 7.1 Operational ontology platforms, specifically

| Axis | Operational platform (typical) | Ledbetter Workbench |
|---|---|---|
| **Where the ontology comes from** | authored in-platform during a paid engagement | extracted from DDL, docs, email, and tickets at day zero |
| **Discovery phase** | the engagement's Phase 0 — billed, human | the product itself — hours, on your laptop |
| **Definition conflicts** | resolved by forward-deployed engineers in spreadsheets and pipelines | first-class: keep-both, holders, dates, six rulings, scope |
| **Portability** | ontology lives in the platform; leaving means rebuilding | open formats + SQLite; the export is the product |
| **Maturity** | shipped and battle-tested | workbench-scale, built and tested |

The honest position: on connectors, actions, apps, RBAC, certifications, and support, the operational platforms are ahead and will be for years. On day-zero discovery, definition governance, portability, and declared loss, it is a different product. **We are not a competitor; we are the prequel.**

**On reasoning, specifically:** label mapping is not reasoning. Renaming columns, aligning synonyms, and reconciling definitions is semantic-layer and governance work. A reasoner reads axioms and instances, not column names. If the problem is classification or consistency over changing axioms, and a wrong answer has legal or safety consequences, a reasoner may earn its place. If the problem is naming consistency, mapping, or definition reconciliation, you need a semantic layer and governance, not a reasoner.

---

## 8. Use cases

### 8.1 M&A schema alignment

A CRM platform has acquired roughly a hundred companies. The CRM, a collaboration tool, and an analytics platform each model the organization differently. `Account`, `Workspace`, and `Site` are not three names for one thing; they are three concepts with overlapping roles.

The Workbench ingests each schema, extracts candidate types and relations, and proposes a correspondence contract. It does not force `Account equivalentTo Workspace`. It diagnoses same concept/different scope, different concept/same word, subtype, and containment; it keeps the differences visible; it records which definition governs for which purpose. The output is an Alignment Pack, not a merged model.

### 8.2 AI grounding

A RAG pipeline retrieves documents and answers questions. It cannot tell whether "active customer" means 90 days or 180, which department's definition applies, or who ratified it.

The Workbench produces a typed context layer with standing, scope, and spans. The model gets definitions it can cite, or a GapReport that says the definition is unresolved. Hallucination at the type layer becomes structurally harder, because there is no unprovenanced type to retrieve.

### 8.3 The definition civil war

Five departments define "customer" differently. The Workbench classifies the disagreement, clusters it, and presents one conflict row with holders, dates, evidence tiers, and the domains the sources came from. The reviewer picks one of six rulings. If the right answer is "both are valid in different domains," scope-partition records both, with a scope that survives export. Nothing is silently merged.

### 8.4 Glossary reconciliation

An enterprise has a 200-row glossary from 2019. It is stale, partially wrong, and politically protected. The Workbench imports it as a baseline, matches it against the candidate register, and reports what is new, missing, and conflicting. It augments the glossary; it does not replace it. This is the difference between a tool that demands a clean start and one that meets an enterprise where it already is.

### 8.5 BFO/CCO alignment

A customer has adopted BFO or CCO as a baseline. The Workbench registers the profile with its version, IRI, license, and reasoning profile, then maps domain candidates to profile types with SKOS-grade match strength: exact, close, broader, narrower, related, candidate, rejected. It declares what the projection preserves, what it loses, and what remains unresolved. It does **not** claim compliance. BFO is an upper ontology; the company's domain ontology is separate; alignment is a declared, partial contract.

### 8.6 ETL archaeology

The real integration knowledge lives in ETL code that nobody documents. The Workbench reads the code, extracts mapping candidates with spans, and turns them into a reusable correspondence contract. The next integration starts from the contract, not from a blank page.

---

## 9. ROI and metrics

The ROI is not a class count. It is the cost of the work the product removes:

- **Avoided mappings:** N systems with N² pairwise mappings become N alignments against a pivot.
- **Avoided review:** clustering and materiality turn thousands of claims into hundreds of decisions.
- **Avoided rework:** drift is caught at build time instead of after a dashboard is wrong.
- **Avoided audit cost:** authority chains and spans answer questions that otherwise take analyst-weeks.
- **Break-even at the second integration:** the first failed integration pays for the tool; the second is profit.

A pilot measures: time to first candidate register, conflicts found and resolved, authority debt (unresolved claims × downstream dependents), coverage, review throughput, time to a defensible answer, and mappings avoided. It does not measure a single "ontology quality score," because that score would hide which field moved.

---

## 10. The pilot

A bounded pilot is **30–60 days**, with one corpus, one profile, and one review group.

**Bring:** a DDL or dbt dump, a folder of documents (Confluence exports, white papers, data-dictionary spreadsheets), and an email or ticket export covering a known period. If a glossary exists, bring it; baseline reconciliation is part of the pilot.

**Get:** a candidate register with a span on every row; a conflict report with holders and dates; an Alignment Pack against one profile; a GapReport; an Executive Brief where every sentence is cited; and a review-event audit trail.

**Success looks like:** a business question answered with a defensible, cited definition; a conflict resolved by a named decider; a definition change caught by `diff` before it reached a dashboard; and a reviewer who can defend every accept.

---

## 11. Status and honesty

This is a designed product, not a shipped one. The labels matter.

| Claim | Status |
|---|---|
| SGF prose pipeline: 10/10 fixtures, 0.9943 round-trip composite | **measured** |
| Workbench P0: DDL/dbt ingestion → candidate register → coverage report | **specified; next build** |
| Extractors, authority model, bundle contract, exporters, standing ladder | **specified** |
| GUI, Alignment Pack emit, diff/CI, bulk review, baseline import, live DB introspection, multi-user | **roadmap** |
| Workbench accuracy on a named corpus | **not yet measured** |
| BFO/CCO compliance | **not claimed** — declared alignment only |
| Security certifications | **none claimed** |

The mockups in the design package are illustrative. The numbers in them are not measurements. The first honest artifact is the P0 register on a named corpus, and it is the artifact a pilot should inspect.

---

## 12. Call to action

If two or more systems, teams, or documents disagree about what a term means — and the disagreement has consequences — you have the problem this workbench solves.

Bring one corpus. We will return a candidate register, a conflict report, an Alignment Pack, a GapReport, and an Executive Brief. You will know, in weeks rather than quarters, what ontology you already have, where it disagrees, and which claims are defensible.

**Find the ontology already in your data. Then govern it.**

---

## Appendix A — What we mean by "ontology"

In this paper, an ontology is an **explicit, evidence-backed type layer**: classes, properties, relations, constraints, definitions, and the standing of each claim. It is not a diagram, not a reasoner, and not a compliance certificate.

An upper ontology such as BFO or CCO supplies general categories. The company's ontology supplies its domain terms. The two are connected by declared alignment, not identity.

## Appendix B — Glossary

**Candidate** — a proposed type, property, relation, constraint, definition, decision, question, or steward, with evidence.
**Corroborated** — supported by two or more independent source classes.
**Accepted** — ratified by a named human with authority.
**Conflict** — two or more claims that disagree; kept visible, not merged.
**Standing** — the institutional status of a claim.
**Span** — the source range that supports a claim.
**Domain** — a scope claim proposed from evidence and ratified by a human; not a folder.
**Scope** — the applicability of a definition: domain, legal entity, jurisdiction, product, channel, process, or population.
**Alignment Pack** — the versioned mapping contract to an ontology profile.
**Loss report** — the declaration of what a projection dropped; must be non-empty.
**GapReport** — what could not be determined, and why.
**Baseline import** — reconciling an existing glossary/SKOS against candidates; reports new, missing, conflicting; augments, never replaces.
**Bulk review** — accepting or rejecting a class of candidates by rule, with keyboard triage and undo, instead of one-by-one.

---

*Ledbetter Workbench · White Paper v1.0 · 2026-11-06. This document is a companion to the design package; `DECISIONS.md` wins on any conflict.*
