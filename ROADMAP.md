# Roadmap: making Ledbetter useful and usable

**Status:** current · **Audience:** product/engineering · **Last revised:** 2026-11-11

This is the working plan after the domain/alignment work. It separates what is
built from what is missing, ranks the candidates by their effect on the
conglomerate goal, and sequences the next four milestones.

The ranking criterion is specific: **does it move the product from "extract and
prove local meaning" to "compare meaning across units, defensibly"?** Effort is
secondary but real; a cheap item that does not move that goal ranks below an
expensive one that does.

---

## A. Already implemented

### Ingestion and evidence
- Folder and manifest scope: `system` (business unit) + `department` (domain),
  with `systems/<unit>/departments/<dept>/` convention; forgiving manifests.
- Content hashing, immutable revisions, revision chains, captured bytes in
  `evidence/raw/<sha>`; verification reads the capture, not the current file.
- Text sniffing for unknown extensions; explicit gaps for PDF, Office, OLE,
  `.dtsx`; archives bounded; large files capped.
- ETL specifications: XML/JSON source→target declarations from SSIS, ADF,
  Matillion, Informatica, Talend, Pentaho, Airbyte, and unknown vendors, stored
  as `etl:<tool>` candidates.
- SQL lineage from `CREATE TABLE … AS SELECT`, `INSERT … SELECT`,
  `MERGE … USING`, and dbt `ref()`/`source()`; stored in `data_lineage` with a
  `/lineage` page.

### Extraction
- Deterministic parsers: DDL (tables, columns, keys, comments, schema-qualified
  names), email definitions, tickets/JSON, Markdown/HTML.
- Code by shape: Python AST plus a language-agnostic extractor for C, C++, C#,
  Java, Rust, Go, Kotlin, TypeScript/JavaScript, Ruby, PHP, Swift, Scala, Dart,
  Lua, Perl, Zig, F# — types, fields/properties, doc comments.
- LLM extraction in shards: many files per call, per-item file attribution and
  quote repair, `basis`, assertion mode, polarity, conditions, exceptions;
  hypotheticals rejected; invented relation endpoints rejected.
- Failure policy: transient retry with backoff, permanent failures not retried,
  one bounded JSON repair, response cache keyed by lane/model/prompt.
- Table-level domain inference from schema (name, comment, key, columns), with
  multiple domains, confidence and reason; stored in `table_domain`.

### Meaning and matching
- Claim register with locator, exact quotation, standing, and gaps.
- Domain as a hard boundary: no cross-domain candidate pairs, no cross-domain
  links, conflicts require one scope.
- Deterministic candidate generation: abbreviation expansion, token
  containment, definition overlap, same-name/different-definition.
- Batched adjudication with quotes in hand; sweep for semantic clusters.
- Review outcomes: accepted, rejected, distinct, unresolved, each with a review
  event; unresolved becomes an open question.
- Concepts as views: aliases, preferred label, non-equivalence links; column
  candidates included; no merging.
- Cross-unit links, same-domain only, with `closeMatch` and
  `definitionConflict`; per-domain pages and per-domain Markdown documents.

### Governance and output
- PROV-O export: revisions, qualified generation/usage, review activity with
  role and plan, decisions, aboutness, article alternates, and data transfers as
  activities; audit script and a `/provenance` trace page.
- Conflict records classified (scope, time, policy/implementation,
  proposal/current); superseded evidence names its dependents.
- Exports: SKOS, OWL, SHACL, JSON-LD, Cypher, SQLite, CSV, XLSX, `provenance.ttl`,
  `completion.md`.
- Interface: overview, sources, candidates, domains, units, cross-unit,
  concepts, reconciliation, questions, conflicts, lineage, review, export,
  settings, docs (35 in-app documents, plain-language method, two white papers).
- Quality: 466 tests, semantic fixture benchmark, deterministic offline gate.

---

## B. Candidate improvements

Effort: S ≤ a day, M ≤ a week, L multi-week.

| # | Improvement | Why it matters | Effort |
|---|---|---|---|
| B1 | Cross-unit **table alignment engine**: deterministic table summaries (purpose, grain, domain, key, relationships, columns) | Labels only match `Customer`↔`Customer`; real alignment needs what the table *is* | M |
| B2 | **Column-set comparison** on a table pair: 1:1, 1:n, transformation, none, unresolved | Table similarity hides column reality; unlike names can still correspond | M |
| B3 | **Hybrid retrieval**: exact, tokenized BM25, character n-grams, reciprocal rank fusion | Recall for abbreviations and spelling variants without a model dependency | S–M |
| B4 | **Review workflow for cross-unit links** (reuse four outcomes) | Alignment is currently read-only proposals; decisions are the product | S |
| B5 | **Multi-domain matching**: terms carry a domain *set*; pair on intersection, flag mixed | Roll-ups are stored as multi-domain but matched on the top domain only | M |
| B6 | **Definition-grounded equivalence** in the sweep/adjudicator; stop confirming surface variants | 33 sameConcept rows collapse to ~3 clusters; noise erodes trust | S |
| B7 | **Bounded context** records within a domain (sales-customer vs billing-customer) | Domain alone is insufficient; DDD's actual unit is the context | M |
| B8 | **Conditional mapping** records (condition, purpose, reviewer) | "Equivalent after excluding contractors" cannot be expressed today | M |
| B9 | **Claim-level context** | Scope is per source; a document can describe two applications | L |
| B10 | **Per-domain ontology export** (SKOS/OWL bundle per domain) | Today only Markdown per domain; no machine-readable domain package | S–M |
| B11 | **Compare UI**: purpose selector, domain × unit matrix, per-concept compare action | Navigation exists; the comparison *task* is not yet front-and-center | M |
| B12 | **Row-grain inference** as a first-class field | Grain decides whether two tables mean the same thing | S |
| B13 | **Deeper language parsing** (ASTs where available) and PDF/DOCX extraction | Shape-based extraction is broad but shallow; real ASTs add hierarchy and types | M–L |
| B14 | **Stored-procedure semantics**: reads/writes/conditions/joins | SQL lineage gives movement, not rules | M–L |
| B15 | **Investigation loop**: question → targeted retrieval → reassessment, budgeted | The "spend hours" capability; currently questions are listed only | L |
| B16 | **Dependency-aware revision** (justifications, alternative support) | Belief revision beyond one-hop `affected()` | L |
| B17 | **Near-duplicate evidence detection**; `wasQuotedFrom` | Ten copies still count as ten quotations | M |
| B18 | **Scope-aware search** | With 35 docs and dozens of pages, finding is manual | S–M |
| B19 | **Versioned published snapshots** | Exports carry a manifest, not comparable releases | M |
| B20 | **Embedding channel** behind the retrieval interface | Semantic recall when vocabulary is disjoint | M (plus model decision) |
| B21 | External crosswalk layer (e.g., FIBO) | Reference alignment for finance only; not core | L |
| B22 | BFO/CCO alignment | Optional formalism; no consumer today | L |
| B23 | Entity resolution on records | Distinct problem; out of scope | L |

---

## C. Ranking

Ranked by effect on the conglomerate goal, with dependencies and effort folded
in. Score = value 1–5 minus effort penalty 0–2, floored.

| Rank | Item | Score | Why this position |
|---|---|---|---|
| 1 | ~~B1 Table alignment engine~~ **first half built** | 5 | Summaries + hybrid retrieval + column compare shipped |
| 2 | ~~B2 Column-set comparison~~ **built** | 5 | Matched/unmatched columns, coverage, relationship hint |
| 3 | ~~B4 Review for cross-unit links~~ **built** | 5 | Proposals without decisions are not a product |
| 4 | ~~B3 Hybrid retrieval (RRF)~~ **built** | 4.5 | Four channels, reciprocal rank fusion |
| 5 | ~~B5 Multi-domain matching~~ **built** | 4.5 | Domain-set intersection, not equality |
| 6 | B6 Definition-grounded equivalence | 4.5 | Removes the noise that makes the concept layer look unreliable |
| 7 | B12 Row-grain inference | 4 | Cheap, and grain is the strongest table-equivalence signal |
| 8 | ~~B7 Bounded context records~~ **built** | 4 | contexts/ or manifest; gates matching |
| 9 | ~~B8 Conditional mappings~~ **built** (terms + tables) | 4 | Condition stored, never an unconditional merge |
| 10 | ~~B10 Per-domain export~~ **built** | 3.5 | SKOS bundle + JSON + README per domain |
| 11 | B11 Compare UI — pair detail, conditions, purpose filter built | 3.5 | Usability of the thing built in B1–B4 |
| 12 | ~~B18 Scope-aware search~~ **built** | 3 | Five groups, unit/domain filters |
| 13 | B17 Near-duplicate evidence | 3 | Trust in corroboration |
| 14 | B13 Java/C#/PDF | 3 | Necessary for real corpora, not for the core scenario |
| 15 | B14 Stored-procedure semantics — table/column SQL lineage shipped | 3 | Rules and conditions still missing |
| 16 | B9 Claim-level context | 2.5 | Important, but large; bounded context (B7) covers most of the need |
| 17 | B19 Published snapshots | 2.5 | Governance maturity, not capability |
| 18 | B15 Investigation loop | 2 | High value, high cost, blocked by B1–B8 being stable |
| 19 | B20 Embeddings | 2 | Trigger-gated: measured retrieval gap, not speculation |
| 20 | B16 Justification engine | 1.5 | Correct, but a subsystem; needs B7/B8 first |
| 21 | B21 FIBO crosswalk | 1 | Finance-only, external dependency |
| 22 | B22 BFO/CCO | 1 | No consumer |
| 23 | B23 Entity resolution | 0 | Different problem |
| 24 | Calibration + gated policy dry run | 4.5 | **built**: measured agreement, threshold, eligibility |
| 25 | Pattern/bulk review | 4 | **built**: filtered preview + bulk decision, actor recorded |
| 27 | Org-unit hierarchy + relationship labels | 5 | **built**: tree, cycles, parent/child/sibling |
| 26 | ~~Auto-apply with sampling, audit demotion, revocation~~ **built** | 4.5 | Provisional, sampled, versioned, revocable |


---

## D. Sequence

**M1 — Alignment engine (B1, B2, B3, B4, B12).**
Two units, one domain, real tables. Build table summaries from DDL, hybrid
retrieval with rank fusion, explicit column-set comparison, LLM adjudication on
the shortlist, review outcomes stored.
*Acceptance:* `client`/`customer` tables with disjoint names are retrieved and
reviewed; `email_address` in Employee vs Customer is never proposed; every
proposal carries both table summaries, the column mapping, and a decision.

**M2 — Context and conditions (B5, B7, B8, B6).**
Domain sets, bounded-context records, conditional mappings, sweep grounded in
definitions.
*Acceptance:* a roll-up table matches on either domain; a mapping that holds only
after excluding contractors is stored as conditional, not equivalent; surface
variants stop entering the queue.

**M3 — Deliverables and navigation (B10, B11, B18).**
Per-domain SKOS/OWL bundle, compare matrix with purpose selector, scope-aware
search.
*Acceptance:* a domain exports as a package; a user reaches a domain comparison
in two clicks; search can be scoped to a unit or a domain.

**M4 — Corpus breadth (B13, B14, B17).**
Java/C#, PDF/DOCX, procedure semantics, near-duplicate detection.
*Acceptance:* a real mixed corpus produces gaps only for genuinely unsupported
constructs, and duplicated evidence is flagged rather than counted.

**Deferred with triggers.** B15 when M1–M2 decisions are stable; B20 when a
measured retrieval gap exists; B16 after B7/B8; B21/B22 on an external
requirement; B23 never in this product.

---


---


## Review-at-scale program (complete, 2026-11-12)

- Calibration, thresholds, policy dry run, provisional apply.
- Auto-reject tier; escalations excluded; ranked queue.
- Proportional audit sampling, demotion, revocation; versioned metrics.
- Pattern/bulk review with recorded actor.
- Org hierarchy, relationship-aware prompting; rollup proposals.
- DOCX, PDF, OpenAPI, Avro, protobuf extraction.
- Concept-level release snapshots and diffs.
- Remaining: OCR, XLSX prose, policy settings UI, broader links, live LLM validation.

## Program status (end of 12-round goal)

- **M1 — complete.**
- **M2 — complete.**
- **M3 — most of it:** per-domain bundles, scope-aware search, domain matrix.
  Remaining: purpose selector on the compare view.
- **M4–M6 — not started:** format breadth, investigation loop, publication
  maturity.
- **Deferred with triggers:** embeddings (measured retrieval gap), justification
  engine, external crosswalks, entity resolution (never).

## E. What not to do now

- A new architecture document in place of B1–B4.
- Embeddings before the retrieval benchmark exists.
- BFO/CCO, FIBO, or a graph UI as prerequisites.
- More demo corpora before the alignment engine is exercised on one.
- Autonomic investigation before the review loop for alignments exists.
