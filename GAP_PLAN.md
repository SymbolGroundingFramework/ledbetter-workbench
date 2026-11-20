# Gap plan: from reconciliation workbench to ontology workbench

**Status:** current · **Audience:** engineering/product · **Date:** 2026-11-19

## The mission (unchanged)

Harvest knowledge from the company's real artifacts — schema DDL, application
code (Java, Python, C#, HTML/CSS/JS), Jira tickets, emails, documentation — and
turn it into a **governed, enforceable ontology** the business can use. Local-first,
file-in, no database access, every claim backed by evidence.

## The reframe

```
Today:    harvest → match → reconcile → (ontology is implied)
Target:   harvest → infer → GOVERN THE ONTOLOGY → (matching feeds it)
                                 ↓
                  concepts · predicates · rules · instances
                                 ↓
                  enforce (SHACL / guardrails) → export
```

Matching and reconciliation become a **source of candidate assertions** into the
ontology, not the destination. The ontology becomes the center of the product.

## The six gaps (from the sufficiency review)

1. **No concept-centric ontology model.** The accepted, named concepts with
   canonical definitions and typed relationships are a byproduct, not the center.
2. **Relationships/rules are computed views**, not stored, reviewable, typed,
   versioned assertions.
3. **No constraint enforcement / guardrail loop.** We export SHACL but never run
   it to validate data or agent output ("model proposes, constraint disposes" —
   no dispose step).
4. **No instance (ABox) layer.** Types but no individuals (Acme is a Customer;
   Acme places Order-123).
5. **No off-the-shelf vocabulary import.** No schema.org / industry ontology
   bootstrap ("pick and roll").
6. **LLM does not mine rules/predicates from prose.** `business_rules.md` exists
   but the extraction prompt does not target rules and named relationships.

## Guiding invariants (do not break)

- Two layers stay separate: structural evidence (FK/CHECK) vs. semantic
  assertions (predicates/rules). Never present an FK as a relationship.
- Nothing is merged; every assertion is a reviewable proposal with evidence.
- Provenance is mandatory: source → span → claim → decision.
- Deterministic first, LLM for interpretation; tests + rebuilt binary + live
  pages verify every slice.

---

## Milestones

### M-A — The ontology becomes a stored, governed object (the center)

**Goal:** a canonical registry of concepts, predicates, and rules that persists,
is reviewable, and is versioned. This is the centerpiece.

- **A1. Canonical schema.** New tables:
  - `concept(concept_id, label, definition, domain, status, source, created_at, updated_at)`
  - `predicate(predicate_id, label, subject_concept, object_concept, evidence, status, created_at)`
  - `rule(rule_id, statement, kind, subject_concept, expression, evidence, status, created_at)`
  All with `status ∈ {proposed, accepted, rejected, deprecated}` and review events.
- **A2. Promote inferred → stored.** One action turns a `/relationships` or
  `/rules` candidate into a stored `predicate`/`rule` proposal carrying its
  evidence (FK, CHECK, file/line).
- **A3. Ontology screen.** `/ontology` is the home of accepted concepts,
  predicates, and rules — not a log of matches. Editable labels/definitions,
  accept/reject/deprecate, and the evidence one click away.
- **A4. Versioning.** Concepts/predicates/rules carry versions; a change is a new
  version linked to the old, never an overwrite.

**Acceptance:** an inferred `order_line → placedBy → sales_order` becomes a stored,
accepted predicate visible on `/ontology` with its FK evidence; editing its name
creates a new version; the old one is preserved.

### M-B — LLM mines rules and predicates from prose

**Goal:** the LLM reads `business_rules.md`, notes, emails, and tickets and
proposes stored predicates and rules, not just term definitions.

- **B1. Rule/predicate extraction prompt.** Targeted prompt returning structured
  predicates (`subject, predicate, object`) and rules (cardinality, conditional,
  derivation, temporal) with a cited quote.
- **B2. Evidence repair.** Each proposal carries the exact sentence; quote-verify
  against the captured revision.
- **B3. Into the registry.** LLM proposals land in `predicate`/`rule` as
  `proposed`, entering the same review flow as deterministic ones.
- **B4. Test fixture.** `business_rules.md` yields `Customer places Order`,
  `Employee reportsTo Manager`, and the cardinality/conditional rules as stored
  proposals.

**Acceptance:** running discovery on the enriched corpus produces stored,
quoted predicate and rule proposals from prose, distinct from FK-derived ones.

### M-C — Guardrail validation (the "dispose" step)

**Goal:** run SHACL/OWL constraints against the asserted ontology and report
pass/fail — enforce, not just export.

- **C1. Constraint generation.** Accepted rules compile to SHACL shapes
  (allowed-values, required, type, cardinality where expressible).
- **C2. Validator.** Run pyshacl over the ontology graph (+ sample data where
  present) and record `conformance_result` rows.
- **C3. Guardrail screen.** `/guardrails` shows each rule, its SHACL, and its
  pass/fail with the offending nodes. This is the agentic-AI guardrail story:
  model proposes, constraint disposes.
- **C4. CI hook.** A report that fails when a constraint is violated.

**Acceptance:** an accepted "status must be one of …" rule becomes a SHACL shape;
the validator flags a violating value; `/guardrails` shows the failure with the node.

### M-D — Instance (ABox) layer

**Goal:** the ontology can hold individuals, not just types.

- **D1. Instance model.** `instance(instance_id, concept_id, label, source, ...)`
  and `instance_edge(instance_id, predicate_id, target_instance_id, evidence)`.
- **D2. Population.** From sample CSVs and DDL-scoped rows where safe; flagged as
  observed instances, never as definitions.
- **D3. Instance browser.** A concept page shows its instances and their edges.

**Acceptance:** `Customer` shows real instances from a sample CSV; `places` edges
link a customer instance to an order instance with evidence.

### M-E — Vocabulary import ("pick")

**Goal:** bootstrap from standard vocabularies instead of reinventing.

- **E1. schema.org subset import.** Load a curated schema.org slice (Person,
  Organization, Order, Invoice, Product, PostalAddress) as reference concepts.
- **E2. Crosswalk proposals.** Map harvested concepts to schema.org types as
  reviewable `closeMatch`/`exactMatch` proposals.
- **E3. Overlay, don't merge.** Imported vocabulary is a reference layer; local
  meaning stays primary.

**Acceptance:** `Customer` carries a reviewable `exactMatch → schema:Person/
Organization` proposal; the import is read-only reference.

### M-F — Query and reasoning surface

**Goal:** the ontology is queryable and can infer.

- **F1. SPARQL endpoint/page** over the RDF export.
- **F2. RDFS inference.** Domain/range and subProperty inference surfaced as
  derived facts, clearly marked as inferred.
- **F3. Competency questions.** The existing `competency_question` table drives
  "can the ontology answer X?" checks.

**Acceptance:** a stored competency question ("which customers have unresolved
incidents?") is answered by a SPARQL query over the ontology with results shown.

---

## Sequencing and dependencies

```
M-A (ontology registry)  ──►  M-B (LLM mining)  ──►  M-C (guardrails)
      │                          │                      │
      └────────►  M-D (instances)  ──►  M-E (vocabulary)  ──►  M-F (query/reasoning)
```

- **M-A first** — everything else writes into the registry.
- **M-B and M-C** are the highest user-visible value after M-A.
- **M-D/E/F** are valuable but depend on a stable registry.

## Effort and risk

| Milestone | Effort | Main risk |
|---|---|---|
| M-A | 1–2 weeks | Scope creep; keep registry minimal |
| M-B | 1 week | LLM proposes wrong predicates; mitigate with quotes + review |
| M-C | 1 week | Cardinality/temporal rules not all SHACL-expressible; mark partial |
| M-D | 1 week | Instance volume; sample-bounded only |
| M-E | 3–4 days | Choosing a defensible schema.org subset |
| M-F | 1 week | Inference surprises; label derived facts |

## What we are NOT doing (and why)

- Not a public multi-tenant server — local-first stands.
- Not BFO/CCO upper-ontology conformance — no consumer; adds ceremony.
- Not entity resolution on live records — separate problem.
- Not a graph drawing tool before the lists/registries are trusted.

## Definition of done for the program

A user can point the workbench at a mixed corpus and, without reading source
code: see the ontology of accepted concepts, predicates, and rules; review and
name candidates from both DDL and prose; validate the ontology with SHACL and see
pass/fail with offending nodes; browse instances; and export the governed result
with provenance.
