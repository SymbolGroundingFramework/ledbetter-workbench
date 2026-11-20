# Charter: what Ledbetter is, and how it gets finished

**Status:** current · **Audience:** product, engineering, design · **Owner:** engineering

This charter is the operating contract for the work. It states the product, the
architecture, the experience principles, the quality gates, and the milestone
plan. Every subsequent change is judged against it.

---

## 1. Product

**Ledbetter Workbench reconstructs a business's ontology from the files it
already has, proves each conclusion with a quotation, and lets people decide
what is true.**

It runs locally against a folder of DDL, code, documents, email, tickets, ETL
specifications, and stored procedures. It never asks for database access, never
executes discovered code, and never merges concepts without a recorded decision.

For a conglomerate, it answers two questions that are different by design:

1. **What does this business unit mean by *customer* (or employee, vendor,
   product, order)?** — with evidence, domain, and review state.
2. **How does that compare with the same domain in another unit?** — as
   qualified, purpose-specific mappings, never as a forced single model.

The unit-local model is the product's foundation. Cross-unit alignment is the
premium layer on top, and it is always optional.

### The promise

- Every claim has a file, a locator, and a quotation verified against the
  captured revision.
- Nothing is merged. Distinct, unresolved, and "no counterpart" are valid,
  publishable outcomes.
- Similarity finds candidates; evidence decides relationships.
- A run always states what it covered and what it did not.

### Non-goals

Entity resolution on records; a universal enterprise ontology; automatic
publication of model-inferred equivalence; executing source code; replacing
editors or graph databases; BFO/CCO conformance.

---

## 2. Users and jobs

| User | Job to be done |
|---|---|
| Data architect | Recover the real model from schemas, code, and mail, and prove it |
| Data steward | Decide conflicts and mappings with evidence, not opinion |
| Integration lead | Know which fields move where and which mean the same thing |
| Group data officer | Compare a domain across units before shared services or M&A cutover |
| Reviewer | See one proposal, both sides, evidence, conditions, and decide |

The superpower is **review efficiency**: a person should be able to clear a
proposal in seconds because the evidence is already assembled.

---

## 3. Architecture

```
Evidence layer     files → captured revisions → parsed units → verified quotations
Semantic layer     claims, contexts, domains, concepts (unit-local)
Alignment layer    same-domain candidates → comparison → proposals → decisions
Governance layer   reviews, conflicts, questions, provenance, publication
```

Four layers, one register. Invariants:

- **One decision surface.** Proposals are decided on reconciliation (terms) and
  on alignment (cross-unit links); every other page is inspection.
- **Domain is a boundary.** Tables get inferred domains; matching never crosses
  domains without explicit reason.
- **Deterministic first.** Parsing, normalization, blocking, and structural
  comparison are code. Models interpret and adjudicate.
- **Exports are projections.** SKOS/OWL/SHACL/JSON-LD/Cypher/CSV/SQLite and
  PROV-O never become a second source of truth.
- **Interfaces over dependencies.** Retrieval channels, embedding providers, and
  parsers sit behind seams so they can be added without rewrites.

---

## 4. Experience principles

1. **Two equal modes:** *Explore a business unit* and *Compare units*. Never
   bury one inside the other.
2. **Breadcrumb always names the scope:** group → unit → domain → concept.
3. **Evidence is one click away**, never behind a modal chain.
4. **Status is text, not color.** Proposed, accepted, rejected, distinct,
   unresolved.
5. **Three outcomes stay distinct:** no counterpart, not equivalent, not yet
   analyzed.
6. **No graph-only navigation.** Tables, matrices, and breadcrumbs locate;
   graphs explore.
7. **Every page answers "what do I do next?"** with one primary action.
8. **Density with air.** The workbench is for work; it should look like a tool,
   not a dashboard.

---

## 5. Quality gates

A slice is done only when all of these hold:

- Unit tests for logic, including one error/edge case per feature.
- At least one end-to-end test through the real pipeline or HTTP layer.
- No regression in the full suite (currently 466 tests (at v0.2.0)).
- Deterministic behavior where claimed; LLM paths covered by stubs.
- Documentation updated: changelog, roadmap status, and any user-facing page
  copy that changed.
- Binary rebuilt and the affected pages loaded live (200, correct content).
- Honest gaps recorded when something is not built.

**Edge cases we test by habit:** empty corpus; binary masquerading as text;
domain absent; multi-domain table; same name different domain; same name
different definition; duplicate evidence; interrupted run; oversized file;
malformed spec; unsupported format; unicode identifiers.

---

## 6. Milestones

**M1 — Alignment engine (in progress).** Table summaries, hybrid retrieval,
column-set comparison, LLM adjudication on shortlists, and a review workflow for
cross-unit links so alignment produces decisions, not just proposals.

**M2 — Context and conditions.** Domain sets (multi-domain matching), bounded
contexts within a domain, conditional mappings, definition-grounded adjudication.

**M3 — Deliverables and navigation.** Per-domain SKOS/OWL bundle, compare matrix
with purpose selector, scope-aware search, clearer first-run experience.

**M4 — Corpus breadth.** Deeper language parsing (ASTs), PDF/DOCX extraction,
stored-procedure semantics, near-duplicate evidence.

**M5 — Investigation and revision.** Question queue with targeted retrieval and
budgets; dependency-aware reassessment.

**M6 — Publication maturity.** Versioned published snapshots, per-domain
releases, external crosswalk layer when a customer requires it.

Deferred with triggers: embeddings (measured retrieval gap), BFO/CCO (external
requirement), entity resolution (never).

---

## 7. Definition of done for the program

A new user can point the tool at a mixed corpus and, without reading source
code:

1. see what was ingested and what was not;
2. see the domains and units discovered;
3. drill from unit → domain → concept and read the evidence;
4. compare a domain across units, see qualified proposals, and decide them;
5. export the accepted result with provenance;
6. understand, from the app alone, what the system does not know.
