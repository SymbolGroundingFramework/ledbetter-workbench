# Test data and the UMS: a decision document

**Status:** for discussion · **Date:** 2026-11-19

This answers: is our sample data sufficient, what should we build, and how does
the workbench relate to the SGF/UMS architecture. It is grounded in an inventory
of `demo_corpus/`, a read of `UMS_Core_0_2_Schema_White_Paper.md`, and
`TABULAR_PIPELINE_SPEC.md`.

---

## 1. Inventory: what we actually have today

| Corpus | Files | What it is | Gap |
|---|---|---|---|
| `easy` | 7 | three-table demo (customer/order/product), 1 email, 1 code | trivially small; smoke test only |
| `complex` | 38 | "Atlas" — 9 domains, DDL, code (py/cs/java), docs, emails, tickets, glossary, 3 sample CSVs (~200 rows each) | good for extraction, but one company, and CSVs are tiny |
| `multi_unit` | 69 | "Vantora" — 6 sibling units × departments, manifests, schemas, emails, tickets | units are flat siblings (no nesting); schemas thin (1 FK, 0 CHECKs); no transactional data |

**Two structural facts:**
- **No nested subsidiaries.** The org is a flat sibling list. Your point stands: a
  child can own a child, and we cannot represent it.
- **Transactional data is ~600 rows total.** Three CSVs. Not "thousands and
  thousands of rows across several OLTP systems." We cannot demo a real pipeline
  into a downstream graph on this.

**Type-1 (ontology-derivation) data is decent; type-2 (transactional) data is
inadequate; the nested-hierarchy case is absent.**

---

## 2. The two data types, confirmed

You are right that we need both, and they are different things:

**Type 1 — ontology-derivation corpora.** DDL, application code, stored
procedures (T-SQL/PL-SQL), Jira tickets, emails, docs. The clues are *structural*
(FK, CHECK, enum) and *semantic* (prose rules, named relationships). We harvest
concepts, predicates, and rules from these. **We have this, and should grow it.**

**Type 2 — transactional data.** Thousands of rows across several OLTP systems
(inventory, ordering, cost-estimation). This is **not** for deriving the ontology
— it is for **populating instances and proving the pipeline** into the UMS and a
downstream knowledge graph. **We do not have this at scale.**

The mistake to avoid is using Type 2 to derive meaning. The SGF spec is blunt
about this: *"It must not flatten a row into a fact. A row's value is a report."*
Type 2 rows are evidence of instances and events, with provenance — never
definitions.

---

## 3. Three companies — yes, still agree, with one correction

Small / medium / conglomerate is the right spread, and matches how the product is
actually used:

| Company | Purpose | Data profile |
|---|---|---|
| **Small** | first-run experience, smoke tests, "does it work at all" | a handful of tables, one domain, one conflict |
| **Medium** | the realistic single-company case; the "complex" Atlas corpus grown up | 8–10 domains, real DDL+code+prose, genuine ambiguity |
| **Conglomerate** | the differentiating case: multi-unit, cross-unit alignment | several units, **nested**, shared and divergent vocabularies |

**The correction:** the conglomerate must be a **tree, not a flat list**. A
parent with children, where at least one child has children of its own. Otherwise
we have built a demo for a structure that does not exist in the real world. This
also forces the `org_unit` hierarchy work we already started to be exercised
properly (parent↔child↔grandchild comparisons, rollups at the right ancestor).

---

## 4. What to generate (the build list)

**A. Transactional fixtures at scale (Type 2), for the medium + conglomerate
companies.** Real OLTP systems with referential integrity:

- **ordering** (customers, orders, order_lines, products)
- **inventory** (warehouses, stock_levels, parts, suppliers)
- **cost-estimation** (estimates, estimate_lines, rate_cards, projects)
- optionally **finance** (invoices, payments) and **hr** (employees, payroll)

Target **~5,000–50,000 rows per system**, deterministic and referentially
integral (every FK resolves). Not random noise: plausible names, dates, amounts,
and realistic distributions so demos look real and guardrail rules actually
engage (e.g., some orders whose status violates "shipped requires settled
invoice").

**B. Richer Type-1 artifacts, especially the mediums we are thin on:**
- **stored procedures** (T-SQL and PL-SQL) — currently zero; they carry
  transformation rules and derived-column logic.
- **more prose rules** across domains (we have one `business_rules.md`).
- **code in more languages** calling the same tables (we have py/cs/java; add a
  second of each and a T-SQL caller).

**C. The nested conglomerate tree.** Restructure `multi_unit` (or add
`conglomerate`) so units have parents and at least one grandchild, with the
manifest/org tree to match. Same domains repeated across levels so cross-unit
alignment and rollups have something to bite on.

**D. A YAML descriptor per OLTP source** (see §5) so the transactional data is
pipeline-ready, not just present.

---

## 5. The UMS question — the important architectural decision

This section is based on the UMS Core 0.2 white paper and the tabular pipeline
specification. It states the relationship between the two systems and the
recommendation.

### What UMS is (and is not)

UMS is a **claim-centered, 3NF relational substrate** with a strong, opinionated
contract:
- **Three kinds of identity** — dictionary canonical IDs, definition revisions,
  occurrence/binding IDs. Display names are none of these.
- **Provisional-first grounding** — provisional and established dictionaries are
  separate; reconciliation is optional and never destructive.
- **No fabricated structure** — the tabular lane's predicate is the
  *human-stated* verb in the descriptor; the loader never invents a lemma from an
  FK.
- **Rows are reports, not facts** — a tabular row compiles to a source_record +
  candidates with provenance, never a bare assertion.
- **Evidence is interpretation-local** — frozen supporting edges, not live global
  reads.
- Downstream it **projects** to knowledge graphs (Neo4j, Stardog, RDF).

### Where Ledbetter and UMS meet — and where they differ

They are **philosophically aligned and architecturally complementary**:

| Shared principle | Ledbetter | UMS |
|---|---|---|
| Evidence with provenance | file/line/quote, revision-safe | source_span, interpretation-local evidence |
| Nothing merges silently | review decisions, no auto-merge | provisional vs established dictionaries |
| Candidates, not facts | proposed until reviewed | candidates, not ledger writes |
| FK ≠ relationship | structural evidence vs named predicate | no fabricated lemma from FK |
| Downstream graph | SKOS/OWL/SHACL/Cypher export | declared graph projections |

**The key difference is the center of gravity.** Ledbetter today is strongest at
*harvest and governance of the ontology* (concepts, predicates, rules, matching).
UMS is strongest at *claim-centered grounding and the substrate into which both
prose and tabular meaning flow*. They are not competitors; one feeds the other.

### Recommendation: make Ledbetter a **producer for** the UMS, via the descriptor contract

Do not re-implement UMS inside Ledbetter, and do not make Ledbetter depend on a
running UMS. Instead:

1. **Adopt the YAML source descriptor as the handshake.** The SGF tabular lane
   already defines a descriptor (`source/connection/snapshot/tables` with
   `grain`, `participants`, `predicate`, `entity_class` from the declared five:
   `parties · accounts · agreements · events · statuses`). Ledbetter's
   **discovered ontology should *emit* these descriptors** — the tables, their
   grain (PK), the FK participants (roles), the human-stated predicate, and the
   entity class — rather than inventing a second pipeline.
   - This is exactly the "one description, two consumers" idea: the descriptor
     drives both fixture generation *and* the UMS loader. Ledbetter becomes the
     thing that **produces a correct descriptor from real artifacts** — which is
     the hard, valuable part.
2. **Emit UMS-shaped candidates where we can.** Our `predicate` proposals
   (subject/predicate/object + evidence) and our instance rows map naturally onto
   the UMS hub/spoke candidate model. A first, honest integration is a
   **descriptor + candidate export** the SGF loader can consume, verified
   round-trip.
3. **Keep the two-layer rule on both sides.** Ledbetter's structural-evidence vs
   semantic-assertion split is the same discipline as UMS's no-fabricated-lemma.
   Do not let either side collapse it.
4. **Project downstream from the UMS, not from Ledbetter**, for the graph stores
   (Neo4j/Stardog) — that is UMS's stated job. Ledbetter exports SKOS/OWL/SHACL
   for ontology consumers; UMS projects the grounded substrate. Two outputs, two
   purposes, no conflict.

### What we should NOT do

- Not flatten transactional rows into ontology facts (both architectures forbid it).
- Not build a second UMS inside Ledbetter.
- Not make the demo depend on a live database connection — fixtures and CSVs keep
  it local-first.

---

## 6. Proposed sequencing

**Phase 1 — data foundation (this is the immediate ask).**
1. Build the transactional fixture generator (deterministic, referentially
   integral, ~5–50k rows/system) for ordering, inventory, cost-estimation.
2. Restructure the conglomerate into a true tree (parent → child → grandchild)
   with manifests.
3. Add stored procedures (T-SQL + PL-SQL) and more prose rules to the medium
   company.

**Phase 2 — descriptor handshake.**
4. Emit a YAML source descriptor per OLTP source from the discovered ontology
   (grain, participants, predicate, entity_class).
5. Round-trip: descriptor → fixture generator → UMS loader → candidates, with a
   test proving the FK chain resolves and no lemma is fabricated.

**Phase 3 — downstream.**
6. UMS projects to a graph store; Ledbetter exports the ontology; show both.

## 7. Open questions

1. **Entity classes** — UMS declares five (`parties · accounts · agreements ·
   events · statuses`). Should Ledbetter infer `entity_class` from the table role
   (entity/event), or always require a human declaration? UMS requires a
   human-stated value; the proposal is to infer-and-flag-for-review, defaulting to
   the declared five.
2. **Scale target** — is ~5–50k rows per system the right demo size, or is a
   larger stress target (100k+) needed for performance work?
3. **Which OLTP systems first** — ordering, inventory, and cost estimation, or
   finance and HR in the first cut too?
4. **The conglomerate name/theme** — keep Vantora, or a fresh tree (parent,
   children, grandchild) themed for the demo?
