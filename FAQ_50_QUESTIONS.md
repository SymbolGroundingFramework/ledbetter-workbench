# Ledbetter Workbench — 50 anticipated questions

> **Status: answers written 2026-11-05, before v0.2.0.** Some answers are now stale; [CAPABILITIES.md](CAPABILITIES.md) is authoritative where they disagree.


**Status:** v1 · 2026-11-05 · Answers are customer-facing; status labels (built / specified / roadmap) are deliberate — this audience audits claims. Sources: `PRODUCT_DESCRIPTION.md`, `SPEC.md`, `DECISIONS.md` (naming authority), `C:\UMS_book\ontology\00_ONTOLOGY_CATALOG.md`, plus questions harvested from real buyer-side discussions (incl. an OWL-reasoner thread).

---

## A. What it is (1–6)

**1. What is it, in one sentence?**
Ledbetter Workbench turns what a company already has — schemas, documents, email threads, tickets, dashboards — into a governed, evidence-backed ontology candidate register, reviewable by humans and exportable to every standard format, running locally with no lock-in.

**2. What's the split between Discover, Model, and Govern?**
The Workbench is one product with three modes. **Discover** registers a folder of user-supplied files, parses them, and extracts candidates, conflicts, and domains with a span on every row. **Model** compiles a draft model from the register: classes, properties, relations, constraints, patterns, exceptions. **Govern** decides standing, authority, scope, version, alignment, and export. There is no Collector and no downloader; the customer supplies the corpus.

**3. Is it an ontology editor like Protégé?**
No — it's *upstream* of editors. It produces the Turtle/OWL/SKOS files you open in Protégé, TopBraid, or your triplestore. It replaces the blank canvas with a reviewed starting point; it does not replace the canvas.

**4. Is it a knowledge graph database?**
No. It emits graph-shaped outputs (Turtle, Cypher, `ontology.db`) that feed Neo4j, GraphDB, Stardog, or plain SQL. Its internal store is an evidence database, not a queryable enterprise graph.

**5. Do we have to adopt SGF/UMS to use it?**
No. It is fully standalone: files in, standards out. If UMS ledger or dictionary components are present, it auto-detects and integrates deeper (compiled-claim mining, sense tethering, classification-as-claim). SGF is a feature flag, not a foundation.

**6. What does it actually solve?**
Ten pains, but the headline three: the ontology you need already exists *in the wrong places* and nobody can hand it over; "customer" means five things and no one can adjudicate; and hand-authored ontologies take 12–18 months and drift immediately. We start from what exists, surface disagreements with evidence instead of merging them, and make every decision auditable.

---

## B. OWL, reasoners, and reasoning (7–18)

**7. When companies deploy an OWL reasoner, what are they trying to achieve?**
Four things: (a) *automated inference* — deriving facts nobody wrote down (transitivity, classification); (b) *consistency auditing* — catching contradictions (an instance typed as two disjoint classes) before they reach downstream systems; (c) *dynamic classification* — instances slot into the taxonomy as properties change; (d) *semantic interoperability* — querying merged silos as one model. Underneath: replacing scattered hardcoded procedural logic with **one declarative rule** maintained in one place.

**8. What does a reasoner actually read — Turtle, SQL, or a knowledge graph?**
Not SQL, directly. At bootstrap it loads serialized semantic files — **RDF Turtle (.ttl)** most commonly, also RDF/XML, N-Triples, OWL/XML. At runtime it lives *inside* a triplestore (Stardog, GraphDB, RDF4J, Jena) reading its own indices, inferring either **materialized** (written back as new triples) or **virtual** (during SPARQL). Relational data only enters via a virtual mapping layer (Ontop/R2RML). Property-graph shops (Neo4j) import Turtle via **Neosemantics (n10s)** — classes become labels, properties become edges — and use n10s rule propagation or recursive Cypher rather than a full DL reasoner.

**9. Does the Workbench use an OWL reasoner?**
No — deliberately. We don't ship inference. We validate our *output* with external tools (rdflib/owlready2 consistency checks, ROBOT-style reports) and run on *your* store and *your* reasoner if you have one. Position: we provide the port, not a competing engine. (Why: inference is not a path to standing — see Q13.)

**10. What does it export for reasoners?**
**Turtle** carrying two things: a **SKOS concept scheme** (labels, broader/narrower, source-cited scope notes) and an **OWL module** (classes, subClassOf, object/data properties with domain/range, annotations carrying provenance) — with **accepted candidates in a separate file from candidates**. Plus **SHACL shapes**, **JSON-LD**, **Cypher DDL**, **`ontology.db`** (single-file SQLite), YAML/JSON register, CSV, Markdown reports.

**11. How would OWL reason over our output?**
Load the accepted OWL module into Protégé or a triplestore with HermiT/Pellet/ELK/Openllet. The reasoner: classifies the subClassOf hierarchy (taxonomy closure); checks consistency (disjointness violations, domain/range type errors, unsatisfiable classes); and — if you also load instance projection — classifies individuals via `rdf:type`. Queries run as SPARQL with entailment or against materialized inferences.

**12. What would we *want* a reasoner to do with our output?**
Five things: (a) **subsumption closure** over the IS_A lattice — retrieve "all vehicles" when you ask for "trucks"; (b) **retrieval expansion / rollups** for search and reporting; (c) **consistency-gate the extracted module itself** — disjoint enum-derived subclasses catch a row typed both `Active` and `Dormant`, and an unsatisfiable class exposes a naming bug at extraction time; (d) **property characterization** — transitive/inverse/functional declarations turn completeness questions into violations the reasoner finds; (e) **answer the competency questions** we mined, under declared reasoning.

**13. What must OWL *never* reason over, in our system?**
Standing (candidate vs accepted), authority, conflict resolution, and truth-about-the-world. *A reasoner reports what follows from axioms; it does not certify the world.* There is also no entailment table for commitment — how a claim was said does not behave like a type hierarchy. Inference that wants to become a finding needs profile permission and evidence, full stop.

**14. How do you stop a reasoner from "laundering" a candidate into an asserted fact?**
Separate files by default: the accepted-only module is what you load for conformance; the candidate graph is annotated with status for exploration and never merges into it. Acceptance happens through review (actor + rationale, append-only), never through reasoning.

**15. Why won't the reasoner complain about missing data?**
Because OWL is **open-world**: absence of a statement is not its negation. The reasoner finds *inconsistencies in what's asserted*; it cannot notice what's absent. Completeness is a different job — that's what SHACL shapes and our GapReport are for. This distinction (reasoner vs validator vs gap-report) is the honest division of labor.

**16. Isn't this just renaming `cust_nm` to a friendly label? Do we need a reasoner for that?**
No — and we agree. Label mapping, glossaries, and column standardization need a data dictionary and views, not description logic. That's precisely the *ingress* work we do. A reasoner earns its keep only when rules become combinatorial or dynamic: transitive propagation across deep structures, mutually-exclusive compliance classes, definitions that change and must re-evaluate millions of instances. Our position: do the mapping honestly (evidence-backed), and hand a clean module to whoever genuinely needs inference.

**17. Can't an LLM just write the SQL/Cypher for this instead of an ontology?**
Partly — and the industry answer is the **hybrid**: the LLM translates natural language into query structures; the deterministic layer enforces rules and returns guaranteed results. That's also our architecture (models assist; programs commit) — but note what the LLM can't do: guarantee edge-case correctness over a schema that doesn't fit its context, at SAP-scale column counts, with stable results run-to-run. LLMs generate; reasoners *entail*; extraction needs *evidence* — three different jobs.

**18. Who actually insists on OWL reasoners — and why should we care?**
Regulated domains where a **proof trace is the deliverable**: defense/aerospace (formal methods in certification), pharma (drug-interaction safety), finance (auditable rule application), plus standards mandates (BFO/CCO baseline adoption). Yes, there's legacy inertia too — some of the tooling exists because it always did. But for *your* buyers, "the classification was derived under declared axioms and here is the trace" is a compliance artifact, not dogmatism. Our stance sells to both camps: **conformance, not truth; evidence first; reasoning optional and downstream.**

---

## C. Inputs & extraction (19–26)

**19. What can it ingest?**
A folder of exports: DDL (Postgres/MySQL/SQLite/SQL Server), YAML (dbt, ORMs), schema snapshots, EML/MBOX/MSG, DOCX/PDF/HTML/Markdown, JSON/JSONL/CSV/XML, Jira/Azure DevOps exports, Confluence exports, LookML/dbt metrics, ETL code, repository folders (docs, ADRs, tests, proto/GraphQL), XLSX glossaries, and optional CSV/JSON samples. There are no live connections; the customer supplies the files.

**20. How does it know what kind of file it's looking at?**
Layered detection: magic bytes (ZIP/OLE/PDF) → charset (UTF-8/BOM/UTF-16) → structural probes (JSON vs JSONL, mbox, EML, XML dialects, SQL DDL, CSV dialects, YAML, Markdown) → **dialect detection** (is this JSON Jira, Graph-mail, or a catalog export?) → extractor routing. Precedence: explicit `--kind` → manifest declaration → sniffing → extension → unknown (registered + GapReport, never a crash).

**21. Do we need a connector or downloader?**
No. Ledbetter is file-in only. Export from your systems, put the files in a folder, and point the Workbench at it. There is no agent to install and no credentials to provide.

**22. What if our exports are lossy (Jira CSV without comments)?**
We accept it and declare the degradation: *"source lacks changelog fields — authority signals degraded"* lands in the GapReport. Playbooks tell you which export preserves what. L6 applied to inputs: a hole is reportable, a silent gap is not acceptable.

**23. Does it use LLMs?**
Optionally, behind a wrapper, off by default (`--no-llm`). Deterministic extraction is the baseline; LLM suggestions enter as *candidates with evidence and a recorded provenance tag* (rule / embedding / model id — shown in the UI). Models assist; programs commit.

**24. How accurate is extraction?**
Measured on **planted-defect fixtures**: every extractor must find the planted definition and must NOT promote the planted non-definition; coverage numbers are hand-verified. We publish measured numbers with the run — never hoped-for numbers. (The underlying SGF prose pipeline is separately measured: 10/10 fixtures, 0.9943 round-trip composite — that's the integration lane, attributed to its own README.)

**25. Languages and encodings?**
UTF-8/BOM/UTF-16 handled; no hard-coded language content in the engine (structural patterns only); per-language extraction models are staged work — flag non-English sources early and we'll tell you what's supported today.

**26. Scale?**
Chunked, resumable extraction with progress output; the honest performance profile gets published with the P0/P1 fixtures (10k-table schemas and 100k-message mailboxes are the targets we're designing for — measure first, claim second).

---

## D. Governance, authority & review (27–34)

**27. What is "standing"?**
A candidate's governance state: `candidate → corroborated (≥2 independent source classes) → accepted (named ratifier, dated, rationale)`. It's a ladder, not a flag; every transition is an append-only event with actor and rationale — never a bare click.

**28. Who accepts things?**
A named human ratifier, per your configured roles (single-user locally; roles and shared workspaces in the multi-user phase). The system records *who* decided *what* and *why*, forever.

**29. What happens when two sources disagree — say, five definitions of "customer"?**
Five definitions of *customer* are rarely five candidates for one slot. The tool **classifies first**: genuine contradictions (90 vs 180 days), different questions (lending's contract party vs marketing's audience), supersessions (2021 rule vs 2023 ruling), aliases ("client") — then surfaces **one cluster** with each holder, date, and the domains the sources came from. Never merged. Six rulings: **A governs** · **B governs** · **split** (different senses → separate candidates) · **supersede** (later ruling wins; loser keeps valid-until) · **scope-partition** (both valid — each definition assigned its domains, optionally with a global default) · **defer/escalate** (dossier to data governance). Domains come from the domain registry: declared ones outrank clusters inferred from Jira projects, namespaces, dashboards — but five definitions are not five domains. Diagnosis comes first (same concept different scope? conflated vocabulary? subtype? temporal supersession? contradiction? synonym? error?): domains are one scoping tool, not the answer. Overwrite is not an option; falsification is rare; supersession keeps history; an undecided conflict stays open and visible forever.

**30. How does it decide which source is more authoritative?**
It doesn't auto-decide — it computes an authority dossier: claim-type × source-class **competence** (schema is structural truth but not meaning; a decision email beats a stale glossary for definitions), **evidence tiers** (declared policy > contract > implemented decision > enforced schema > lineage > contemporaneous email > derived > folklore), **temporal rules** (decided vs effective vs implemented timestamps; supersession; recency only within tier), and corroboration by independent source class. Declared system-of-record policy (a versioned, owned config) resolves the majority automatically.

**31. Can it resolve thousands of fine-grained conflicts automatically?**
Three bands: independent corroboration → auto-corroborated (sampled audit); clearly one-sided evidence → **consent queue** (steward bulk-approves ranked recommendations); balanced or high-consequence claims → escalated with a dossier. Plus root-cause clustering: 1,200 leaf conflicts usually collapse to ~8 governance rulings, propagated with *visible, revocable* derived-rulings.

**32. What's a "steward signal"?**
Mined authority: the person who answers definition questions in email and resolves domain tickets is your de facto ontology owner. The tool surfaces them as reviewer candidates — authority discovered from evidence, not org-chart guesswork.

**33. Can reviewers undo mistakes?**
Yes — as **compensating events**. The audit trail stays append-only; corrections append, history never rewrites.

**34. How does this fit our CI/CD?**
`diff` mode compares runs: schema v2 in → drift report out (which types affected, which claims impacted). Exit codes are pipeline-friendly: `0` ok, `2` gate failure (coverage threshold), `3` gap-by-design (partial is a reportable state). The register is YAML — put it in git; ontology changes become pull requests.

---

## E. Outputs & formats (35–41)

**35. What exactly comes out?**
Candidate register (YAML/JSON/Markdown) · CSV triads for Excel review · **SKOS** (Turtle + JSON-LD) · **OWL module** (Turtle, accepted/candidate separated) · **SHACL shapes** · **Cypher DDL + seed** · **`ontology.db`** (single-file SQLite) · **Alignment Pack** (versioned YAML/JSON mapping contract) · query pack (SPARQL + Cypher from mined competency questions) · declared-loss report · GapReport · coverage report · auto-written "state of your ontology" essay · drift report.

**36. Why both SQLite and Turtle — isn't one enough?**
Different audiences, different truths. The RDF/Turtle path feeds reasoners, SPARQL, and standards tooling — but an encoding can't hold everything (standing, bitemporal time, holders), which is why every export ships a **declared-loss report**. The SQLite path (`ontology.db`, evidence store) serves the SQL world and keeps full fidelity. You choose the consumer; we declare what each choice costs.

**37. Can it export XLSX or PDF?**
CSV (opens natively in Excel) today; native `.xlsx` and report-to-PDF are P2 roadmap. Everything else listed above is P0–P2 per the roadmap.

**38. What is the Alignment Pack?**
A versioned, reviewed mapping contract to a target profile: target profile + version, source ID, target IRI, match strength (exact/close/broader/related/candidate — never auto-identity), evidence, reviewer, status, effective date. Mappings without reviewer and evidence cannot be emitted.

**39. What's the "query pack"?**
Your competency questions — mined from real questions in tickets and email — shipped as runnable SPARQL and Cypher so the ontology proves useful on day one, before anyone learns the query language.

**40. What's in the declared-loss report?**
Every field the target encoding cannot hold, with counts: standing dropped by plain RDF, bitemporal time dropped by OWL class membership, annotation provenance lost in nesting, holder identity replaced by IRIs. **A non-empty loss report is mandatory** — an empty one means the exporter isn't reporting.

**41. Can I query it without RDF tooling at all?**
Yes — `ontology.db` is plain SQLite: `SELECT` your classes, mappings, and evidence with whatever SQL you already have. No triplestore, no SPARQL, no new skills required for the first question.

---

## F. SGF/UMS integration and lock-in (42–45)

**42. How does it integrate with the SGF/UMS pipeline?**
Four optional hooks, auto-detected: **read** the UMS ledger (prose + tabular lanes) to mine candidates from compiled claims; **read** the dictionary for sense-matching and IS_A tethering (never write the public floor); **write** classification-as-claim (an instance→class assignment enters as a predication with source span, standing, time); **write** the Ontology Alignment Pack in the corpus's format. Present → deeper integration; absent → the GapReport says exactly what the integration would have added.

**43. What do we lose by NOT using SGF/UMS?**
Compiled-claim provenance, dictionary tethering, classification-as-claim writes, and the round-trip verification loop. You keep everything else: extraction with file-level provenance, conflicts, standing, authority model, all exports, all reports. The architecture's *opinions* (evidence, standing, declared loss) are built into the product, not the ecosystem.

**44. What's the lock-in story?**
Open formats in, open formats out; the evidence store is a plain SQLite file; core planned Apache-2.0; no license server, no phone-home. The export is the product. If you stop using it, your artifacts remain valid and readable forever.

**45. Does it work with our Neo4j / GraphDB / Protégé setup?**
Yes: Cypher DDL + seed for Neo4j (and Turtle via Neosemantics if you prefer the standard route); Turtle loads into GraphDB/Stardog/Jena with your choice of reasoner; Turtle/SKOS opens in Protégé or TopBraid. We feed the tools you already standardized on.

---

## G. Security, deployment & business (46–50)

**46. Does any of our data leave our network?**
No. The Workbench is local-only with no telemetry and makes no network calls (an optional local LLM endpoint is the only exception, and it's off by default). There are no credentials because there is no connection. Email evidence can carry PII — a redaction pass runs before anything leaves in an export or report. Air-gap installable.

**47. What does it cost / how is it licensed?**
Core planned Apache-2.0 (open formats, no lock-in); commercial support/enterprise options are an open pricing decision, not yet published. (Status: roadmap — no number will be invented here.)

**48. How is this different from operational ontology platforms, MDM platforms, LLM ontology generators, and ontology editors?**
Operational platforms sell the destination (platform + services); we sell the bridge from the swamp you're in, in open formats. MDM administers golden records; we extract the types and definitions those systems presuppose. LLM generators emit classes with confidence and no origin; we emit classes with origin and no confidence until reviewed. Editors draw the canvas; we produce the starting drawing, evidenced. We feed the platforms and editors; we compete with the prompt-only generators — and we can ingest their output only as unprovenanced candidates.

**49. What's built vs promised?**
Measured: the underlying SGF prose pipeline (10/10 fixtures, 0.9943 round-trip). In build: Workbench P0 (DDL+docs → register with gates). Specified: full extractor set, authority model, exports, bundle contract. Roadmap: GUI review, Alignment Pack emit, diff/CI, Query Lab, xlsx/PDF, multi-user. Every document carries these labels; we don't upgrade a label early.

**50. What happens if we stop using it?**
Nothing breaks. The bundle format is open, the store is SQLite, the exports are standards. A customer can leave with every artifact and open them in Protégé, Neo4j, or a text editor. The tool's exit strategy is written into the file formats, not the contract.
