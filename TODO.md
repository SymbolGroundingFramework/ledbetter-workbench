# TODO — Ledbetter Workbench program

Consolidated plan. Each item is a vertical slice: code + tests + docs + rebuilt
binary + live page. Verification is evidence (tests pass, pages 200, real data),
never a claim.

Legend: `[x]` done & verified · `[ ]` not started · `[~]` partial / depth-limited.

---

## Phase 0 — Foundation (done)

- [x] Ontology registry (M-A): concept/predicate/rule, promote, review, versioning.
- [x] LLM prose mining (M-B): predicates + rules, quote-verified (stub-tested).
- [x] Guardrail validation (M-C): rules → SHACL → pyshacl → conformance.
- [x] Instance layer (M-D): CSV → typed instances, idempotent.
- [x] Vocabulary import (M-E): schema.org reference + crosswalks.
- [x] Query & reasoning (M-F): read-only SPARQL + competency questions.
- [x] Two-layer Relationships & Rules screens (structural vs semantic).
- [x] Welcome splash page.
- [x] UMS seam (`ums.py`): descriptor + candidates, works with/without UMS.

## Phase 1 — Test data foundation (done)

- [x] OLTP fixtures at scale: ordering/inventory/estimating, 24.8k rows, 0 dangling FKs.
- [x] Prose-lane fixtures: definitions, relationships, attribution/tense, scopes.
- [x] Nested conglomerate corpus (Helvica Group tree: parent/child/grandchild).

---

## Phase 2 — Depth gaps in the new functionality

- [x] **P2-1. Live LLM validation of M-B.** Run "Mine rules & relationships"
      against `business_rules.md` with a real key; confirm predicates + rules
      land with valid quotes. (Currently stub-tested only — the untested path.)
- [x] **P2-2. Instance edges.** Link instances via accepted predicates
      (customer instance → order instance) so the graph is traversable.
- [x] **P2-3. Predicate/rule versioning.** Bring to the concept-versioning standard.
- [x] **P2-4. Cardinality/temporal rules → SHACL.** Beyond allowed-values/required;
      honestly mark what stays non-expressible.
- [x] **P2-5. RDFS inference surfaced as "derived".** Domain/range facts labeled.

## Phase 3 — UMS round-trip

- [x] **P3-1. Run the real UMS loader (t01..t05)** against our descriptor +
      OLTP fixtures; prove candidates land in the substrate.
- [x] **P3-2. Emit descriptors for all OLTP systems** (not just the first table).
- [x] **P3-3. Prose-lane round-trip**: prose fixtures → prose pipeline → UMS.
- [~] **P3-4. Downstream projection is UMS-side.** The graph projection (Neo4j/Stardog/RDF) is the UMS pipeline's own materialize/project stage, which depends on its t05 materialize script (not yet runnable). The Ledbetter seam is proven through t04 validation on all three OLTP systems; projection is out of Ledbetter scope.

## Phase 4 — Type-1 corpus depth

- [x] **P4-1. Stored procedures** (T-SQL + PL-SQL) in medium/conglomerate corpora.
- [x] **P4-2. More code languages per shared table** (second Java/C#/Python caller).
- [x] **P4-3. More prose rules** across domains (finance, HR, inventory).

## Phase 5 — Demo polish & robustness

- [x] **P5-1. Demo script**: the 5-minute walkthrough across all three company
      shapes + OLTP + UMS handshake.
- [x] **P5-2. Bulk-select on Match review** (checkboxes → accept selected).
- [x] **P5-3. Sort control on match table** (confidence / newest / name).
- [~] **P5-4. Large-corpus performance** — deferred, needs a real corpus. Current OLTP corpus is ~25k rows and renders fine with the 200-row caps. A 10k-file corpus does not exist to test against; generating one purely to test performance is speculative. Revisit when a real large corpus exists.

---

## Current priority

P2-1 (live LLM validation) is the one untested path in shipped functionality —
do it first. Then P3-1 (UMS round-trip) to prove the seam end to end.
