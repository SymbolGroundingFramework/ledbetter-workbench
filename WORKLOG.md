# Worklog

Append-only record of execution rounds. The goal drives continuation, the
roadmap sets milestones, this file records what actually happened, and TODO.md
holds the next concrete queue.

**Rules:** one vertical slice per round; code + tests + docs + rebuilt binary +
live page; defects fixed in the same round; evidence, not claims.

---

## Operating model

| Layer | Artifact | Changes |
|---|---|---|
| Driver | harness goal | rarely; outcome-level |
| Plan | `ROADMAP.md` | at milestone boundaries |
| Ledger | this file | every round, append-only |
| Queue | `TODO.md` | every round, ≤10 items |

Definition of done for a slice: unit tests (including an edge case), one
end-to-end test, full suite green, docs updated, binary rebuilt, affected pages
loaded live, gaps recorded.

---

## Round log

### 2026-11-11 — charter and alignment decisions

- Wrote `CHARTER.md`: product, architecture invariants, UX principles, quality
  gates, M1–M6.
- Cross-unit alignment became decidable: `systems.decide`, four outcomes,
  review events, HTTP route, buttons on the domain page.
- Tests: 303. Pages: `/docs/charter`, `/cross-unit`, `/domains`, `/` all 200.

### 2026-11-11 — unified provenance

- Data transfers (SQL and ETL) are PROV activities: `prov:used` source table,
  `prov:generated` target table, associated with the declaring tool.
- New `/provenance` page traces a term through inference provenance and business
  lineage; links to `provenance.ttl`.
- Tests: 305. Verified export contains a transfer activity; page 200.

### 2026-11-11 — ETL specifications, not just SSIS

- Generic XML/JSON ETL extractor: source→target declarations, tool labels
  (SSIS, ADF, Matillion, Informatica, Talend, Pentaho, Airbyte, generic).
- Wired into discovery; stored as `etl:<tool>` candidates on `/lineage`.
- Defect found and fixed: Talend mislabeled Informatica by a generic `<MAPPING`
  marker.
- Tests: 295 at the time; three formats verified in one corpus.

### 2026-11-11 — code by shape, not by language

- Language-agnostic extractor: types, fields/properties, doc comments across C,
  C++, C#, Java, Rust, Go, Kotlin, TS/JS, Ruby, PHP, Swift, Scala, Dart, Lua,
  Perl, Zig, F#; Python keeps its AST.
- Defects found and fixed: reversed field groups for Go and `name: type`
  languages; optional visibility prefix; `std::` types.
- Tests: 301; four languages verified in one corpus.

### 2026-11-11 — domain boundaries

- Table-level domain inference (multi-domain, confidence, reason) gates matching.
- Domain is a hard boundary in blocking, sweep, conflicts, and cross-unit links.
- Same-domain cross-unit links with `closeMatch` and `definitionConflict`.
- Tests: 289 at the time; `email_address` Customer vs Employee produces no pair.

---


### 2026-11-11 — round 1: table alignment engine (first half)

- `tablematch.py`: table summaries, four retrieval channels, reciprocal rank
  fusion, column-set comparison, `suggest()`.
- New `/table-alignment` page: same-domain pairs, matched columns, coverage, gaps.
- Tests: 4 engine + 1 web. Full suite green at 310.


### 2026-11-11 — round 2: table proposals and decisions

- `tablematch.adjudicate`: LLM on shortlists; stores table_match proposals with
  relationship, confidence, rationale; conditions kept in the prompt contract.
- `/table-alignment` shows proposals with the four decision actions; decisions
  write review events.
- Defect fixed: re-adjudication overwrote a decided row; match ids are now
  key-sorted and decided rows are preserved.
- Tests: 3 engine + 1 web. Full suite at 315.


### 2026-11-11 — round 3: pair drill-down

- Conditions and differences stored on `table_match` (with migration for
  existing stores).
- `/table-alignment/<id>`: side-by-side columns, matched pairs, conditions,
  differences, decision actions, review history; linked from the list.
- Defect fixed: INSERT placeholder count after the two new columns (caught by
  every table test failing).
- Tests: 4 engine, 1 web. Full suite at 317.


### 2026-11-11 — round 4: column-level lineage

- `lineage.extract_columns`: INSERT…SELECT and CTAS, alias-resolved.
- Stored in `data_lineage_column`; rendered on `/lineage`; exported as PROV
  column-transfer activities.
- Defect fixed: aliased columns resolved to the alias (`c`) instead of the table.
- Tests: 3 new. Full suite at 319.


### 2026-11-11 — round 5: multi-domain matching

- Terms carry a domain set; blocking, sweep, and table retrieval gate on
  intersection instead of equality.
- A Customer+Supplier roll-up matches either side; an unrelated domain still
  cannot pair.
- Defect in test fixtures (no lexical signal) corrected; engine behavior
  confirmed unchanged for single-domain terms.
- Tests: 2 new. Full suite at 321.


### 2026-11-11 — round 6: purpose and conditions

- `table_match.purpose` with migration; match identity includes purpose, so one
  pair can hold distinct mappings for distinct questions.
- Judge prompt is purpose-aware; list shows conditions and purpose; detail shows
  purpose.
- Tests: purpose stored and scoped (two purposes → two proposals). Full suite
  at 322.


### 2026-11-11 — round 7: conditional term mappings

- New `conditional` relation with stored conditions on reconcile proposals;
  concepts treat it as a link, never a union.
- Reconciliation list shows conditions inline.
- Defects fixed: the schema patch duplicated `conditions` in `table_match` and
  omitted it from `reconcile_proposal`; fresh-database creation was verified.
- Tests: 1 new. Full suite at 323.


### 2026-11-11 — round 8: per-domain bundles

- `domainexport.py`: one directory per domain with concepts.json, SKOS
  concepts.ttl, README; wired into every export; counted in the manifest.
- Tests: bundle written, Turtle parses, labels present, manifest count,
  inferred-domain layout. Full suite at 325.


### 2026-11-11 — round 9: scope-aware search

- `search.py` and `/search`: five result groups, unit and domain filters.
- Tests: candidate/definition hit, scope exclusion, empty query, page renders.
  Full suite at 329.


### 2026-11-11 — round 10: domain matrix

- `systems.matrix`: units × domains with class counts and match counts; rendered
  on `/cross-unit`.
- Tests: unit/domain presence, cell counts, link count. Full suite at 330.


### 2026-11-11 — round 11: bounded contexts

- `contexts/<name>/` and manifest `context:` flow to sources and candidates;
  candidate identity includes context; cross-context pairs are conditional.
- Defects fixed: pipeline dedupe ignored context (one candidate swallowed) and
  the conflict check ran before the context check.
- Tests: propagation, conditional gating, domain page display. Full suite at 333.


### 2026-11-11 — round 12: close-out verification

- Edge tests: empty corpus end to end, hostile search queries, manifest context
  override.
- Full sweep of 18 pages: 0 failures. Deterministic easy-corpus run: 5 claims,
  3 classes, export writes.
- Final suite: 336 tests. Binary rebuilt.

## Program close (12 rounds)

Delivered: charter; M1 alignment engine (summaries, four-channel retrieval with
rank fusion, column comparison, adjudication, proposals, decisions, purpose,
conditions); M2 (domain sets, conditional mappings, bounded contexts);
M3 in part (per-domain SKOS bundles, scope-aware search, domain matrix);
unified PROV including data and column lineage; generic ETL and language-agnostic
code extraction; 336 tests with edge cases; in-app documentation kept current.

Not delivered, documented as roadmap: matrix purpose selector; definition-grounded
noise tuning; Java/C# AST depth, PDF/DOCX; investigation loop; published snapshots.


### 2026-11-12 — review at scale, slice 1

- `calibration.py`: bins, thresholds, policy plan; refuses to act without a
  measured threshold and enough decisions.
- `review_ops.py`: filtered preview and bulk accept/reject, actor `bulk:pattern`.
- `/calibration` page; pattern-review panel on `/reconciliation`.
- Tests: calibration bins, disabled policy without evidence, threshold +
  eligibility, pattern filtering. Full suite at 342.


### 2026-11-12 — review at scale, slice 2

- Provisional decisions: `calibration.apply` with calibrated gates, status
  `provisional`, policy actor recorded, excluded from concept merging.
- `calibration.revoke` returns them to the queue; human decisions clear the flag
  and feed the agreement metric (`audit_metrics`).
- `/calibration` gains Apply / Revoke, provisional count, audit sample.
- Tests: 2 new (provisional + non-merging + revocation; audit agreement).
  Full suite at 345.


### 2026-11-12 — review at scale, slice 3

- `audit_status` per policy version; below target → demoted; `enforce` reopens
  provisional decisions; `apply` refuses when demoted.
- `audit_sample` is proportional (rate, minimum, most-uncertain first).
- `/calibration`: audit status, enforce action, versioned metrics.
- Tests: 3 new. Full suite at 349.


### 2026-11-12 — review at scale, slice 4

- Proposals store both bounded contexts; cross-context pairs are escalations,
  never eligible for the policy.
- Domain bundles mark table mappings with review status, provisional flag,
  policy, and policy decision.
- Tests: escalation exclusion and provisional bundle flags. Full suite at 351.


### 2026-11-12 — review at scale, slice 5

- Provisional rejection: same_entity with coverage < 40% → status provisional,
  policy_decision rejected, review event.
- `review_ops.queue`: uncertainty × consequence ranking; Priority queue on
  `/reconciliation` with inline decisions.
- Defects fixed: rejection tier wrongly required an acceptance threshold; route
  import name collision with an existing handler.
- Tests: 3 new. Full suite at 354.


### 2026-11-12 — review at scale, slice 6: org hierarchy

- `org_unit` overlay with `/org`: tree, parent assignment, cycle rejection,
  ancestors/subtree/relationship.
- Same-domain links annotated with parent/child/sibling/cousin; domain table
  shows the column.
- Scope remains artifact-derived; org chart is presentation/relationship only.
- Tests: relationships, cycle, subtree, page. Full suite at 358.


### 2026-11-12 — review at scale, slice 7

- `org.tier`; links sorted by closeness; table suggestions and prompts carry the
  relationship; page shows it.
- Tests: sibling suggestion, prompt contract. Full suite at 360.


### 2026-11-12 — review at scale, slice 8: releases

- `releases.create`: frozen export + manifest (counts, domains, hashes);
  `snapshots`/`diff`.
- `/releases`: publish with a label, list, latest-change panel.
- Tests: manifest hashes, two-release diff, page + publish. Full suite at 363.


### 2026-11-12 — review at scale, slice 9: extraction breadth

- DOCX paragraphs, PDF text (pypdf), blank/scanned PDFs as named gaps.
- Prose: `Term: definition` glossary form.
- Protobuf `message` as a type.
- Defect fixed: the ZIP guard ran after DOCX handling and vetoed it.
- Tests: 3 new. Full suite at 366.


### 2026-11-12 — review at scale, slice 10: interface schemas

- `schemas.parse_schema`: OpenAPI components/definitions and Avro records →
  class/property candidates with descriptions; `.avsc` mapped to catalog.
- Catalog branch parses schemas, else names a specific gap.
- Tests: OpenAPI, Avro, unrelated JSON, pipeline storage. Full suite at 370.


### 2026-11-12 — review at scale, slice 11: concept-level diffs

- Release manifests carry classes and links; `diff` reports added/removed
  classes, added/removed links, and status changes.
- Test fixture corrected: a duplicate link key legitimately produced no change.
- Tests: 2 new. Full suite at 372.


### 2026-11-12 — review at scale, slice 12: rollups

- `rollups.propose`: shared label across child units → proposal at the lowest
  common ancestor; idempotent.
- Accept creates a parent-scope class, children unchanged; reject creates none.
- `/rollups` page with decisions.
- Tests: proposal, accept/no-merge, reject. Full suite at 375.


### 2026-11-12 — round 12: final verification

- 23-page live sweep, 0 failures (adds /calibration, /org, /rollups, /releases).
- Final release published; concept-level diff rendered.
- Full suite 375; binary rebuilt at the end of round 11.

## Review-at-scale program (complete)

Delivered: calibration by bin/relation/version; pattern and bulk decisions;
provisional accept and reject; escalation exclusion; proportional audit sampling;
demotion with automatic reopening; revocation; policy actions in the UI.
Product map in scope: org tree and relationship-aware comparison; DOCX, PDF,
OpenAPI, Avro, protobuf extraction; concept-level release snapshots and diffs.

Not delivered, documented: OCR, XLSX-as-prose, policy settings UI, `broader`
links from rollups, semantic (not label-based) rollup heuristic, and live LLM
validation of the final engine state.


### 2026-11-16 — automatic triage and UI clarity

- `triage.classify`: green/yellow/red with explicit reasons for tables, links,
  and term proposals; `auto_apply` accepts green pending items as `auto:triage`.
- `/matches`: one review table, colour summary, one-action green acceptance.
- Navigation renamed to tasks; "Start here" panel with the legend.
- Ran the multi-unit corpus: 152 proposals triaged (52 green, 67 yellow,
  33 red); 51 green accepted automatically.
- Full suite 378; binary rebuilt.


### 2026-11-16 — match filters and search

- Colour tabs with counts, substring search, kind/status filters on `/matches`;
  "showing X of Y"; clear action; empty-filter state.
- Global search field in the header (all pages) to `/search`.
- Decisions return to `/matches` (local-only destination check).
- Tests: filter composition, safe return. Full suite at 380.


### 2026-11-16 — UI/UX restructure

- Grouped nav (6 sections), scrollable sidebar, single-column links.
- Color-coded action buttons (accept/reject/primary), compact in table rows.
- Sticky table headers, zebra rows, tighter header.
- Fixed footer mojibake; "Accept all green" and "Analyze" are green (not red).
- Verified via headless screenshots (matches, home, cross-unit) across themes.
- Full suite 380; binary rebuilt.


### 2026-11-16 — table bug fix + usability features

- Fixed sticky-header overlap duplicating the first row on all table pages.
- Source file viewer (textual kinds), per-file table/candidate summary.
- Domain "What it holds" column; colored SHOW filter buttons.
- State-aware "Accept all green" (pending count, disabled when none).
- Verified via screenshots; full suite 380; binary rebuilt.


### 2026-11-16 — relationships & rules, two layers

- `relrules.structure`: FK edges, hubs, orphans (structural evidence).
- `relrules.infer_relationships`: named predicates (placedBy, worksIn, billedTo)
  from FK + naming, each citing evidence; undeclared refs = weak candidates.
- `relrules.rules`: enums/checks/integrity + candidate business-rule statements;
  enum conflicts and rule gaps.
- `/relationships` and `/rules` screens keep the layers visually apart.
- Fixed Jinja dict-method collisions (.items, .values) in templates.
- Tests: 4 new. Full suite 384; binary rebuilt.


### 2026-11-16 — sample data for rules & relationships

- Added business_rules.md (prose rules + named predicates) for LLM mining.
- Named relationships + rules in CRM notes; richer CHECKs in two multi_unit
  operations schemas -> a genuine cross-unit `status` conflict.
- Ingested: business_rules.md parsed; 3 conflicts, 103 candidate rules surface.
- Full suite 384; server verified.


### 2026-11-19 — M-A: ontology registry

- `concept`/`predicate`/`rule` tables + migration; `ontology.py` (add, promote,
  decide, revise with versioning).
- `/ontology` page: proposed vs accepted, promote action, accept/reject.
- Tests: promote idempotent, promote rules, decide+event, revise versions.
  Full suite 388; binary rebuilt; promote→page verified live.


### 2026-11-19 — M-B: LLM mining from prose

- `mine.py`: targeted prompt for predicates and rules; quote-verified; unverifiable
  dropped; errors as gaps. Stored via `ontology.add_predicate/add_rule`.
- `/ontology/mine` action + button.
- Tests: quote-verified proposals (2 rules, 1 predicate, 1 dropped), error-as-gap.
  Full suite 390; binary rebuilt; button live.


### 2026-11-19 — M-C: guardrail validation

- `guardrails.py`: compile accepted rules to SHACL; pyshacl validate the instance
  graph; record conformance_result (with a projection_run to satisfy the FK).
- `/guardrails` page: conforms / violated / not-expressible.
- Tests: enum→sh:in, required→minCount, prose-only not expressible, validate
  records, empty honest note. Full suite 395; binary rebuilt; page live.


### 2026-11-19 — M-D: instance layer

- `instances.py`: populate typed instances from CSV samples; idempotent count
  fix; instance/instance_edge at store init.
- `/instances` page with concept filter + counts.
- Tests: populate+labels+idempotent, counts. Full suite 397; binary rebuilt;
  real customer/order/inventory instances live.


### 2026-11-19 — M-E: vocabulary import

- `vocab.py`: curated schema.org reference import; crosswalk proposals
  (exact/close match by label heuristic); reference stays read-only.
- `/vocabulary` page: import action, reference concepts, crosswalk table.
- Tests: import loads reference, crosswalk maps local→standard. Full suite 399;
  binary rebuilt; import+crosswalk live.


### 2026-11-19 — M-F: query and reasoning

- `reasoning.py`: build RDF graph from registry + instances; read-only SPARQL
  (updates rejected); sample queries; competency-question checks; prefix binding.
- `/query` page.
- Tests: concept/predicate/instance queries, update rejected, competency answers.
  Full suite 403; binary rebuilt; page + sample query live.

All six gap milestones (M-A..M-F) built and verified this session.


### 2026-11-19 — welcome splash page

- `/welcome`: what it is, the pain, harvest/prove/govern, capabilities table,
  start-here, what-it-is-not. Top of Start nav.
- Test: page renders with content. Full suite 404; binary rebuilt; screenshot
  verified.


### 2026-11-19 — UMS seam + fixtures + prose lane

- `ums.py`: descriptor (contract-shaped, legal roles, human predicate) + JSONL
  candidates; works with or without UMS. `/export/ums` action on Ontology page.
- `scripts/gen_oltp_fixtures.py`: ordering/inventory/estimating, 24,757 rows,
  0 dangling FKs, 66 deliberate violations; matching DDL schemas.
- `demo_corpus/prose_lane/`: 4 documents for the prose-to-UMS lane.
- Tests: descriptor contract, write files. Full suite 406; binary rebuilt;
  end-to-end descriptor verified.


### 2026-11-19 — nested conglomerate corpus

- `demo_corpus/conglomerate/`: Helvica Group tree (parent, 2 children, 1
  grandchild), fictitious names, divergent vocab, real constraints, org.yaml +
  group_rules.md.
- Verified: relationship classification (parent/child/sibling/cousin), 33
  cross-unit links (closeMatch + definitionConflict).
- Decision: demo quality over stress; fresh tree over retrofitting Vantora.


### 2026-11-19 — live LLM validation + instance edges

- Live OpenRouter mine of business_rules.md: 5 predicates, 11 typed rules,
  0 dropped, all quote-verified. M-B proven against a real model.
- `link_instances`: order→customer edges from shared references; skips dangling;
  idempotent. Edges table on /instances.
- Key sourced from Machine env (sandbox process does not inherit it).
- Full suite 407; binary rebuilt; edges live.


### 2026-11-19 — UMS round-trip proven

- describe_source made contract-exact: CSV-header column order, AGENT→synapse for
  FK-to-event, theme for FK-to-entity, ATTRIBUTE→literal for event measures only,
  entity numerics stay attributes, human predicates on every attribute.
- Real UMS lane on a fresh db: t01 PASS, t02 14,519 rows frozen FK-clean, t03
  15,719 hub + 37,317 spoke candidates (no fabricated lemma, ledger untouched),
  t04 7/7 guards PASS on all 4 tables.
- Earlier t04 failure was a stale db, not a descriptor bug.
- Full suite: ums tests pass. Round-trip = validated handshake.


### 2026-11-19 — UI/UX + remaining P2/P3 items

- UI/UX: `/demo` 5-minute walkthrough, Welcome first-ten-minutes trail,
  `/demo-data` catalog. 
- P3-2: inventory + estimating descriptors round-trip (7/7 guards); ordering
  already proven. Column order = grain→participants→attributes.
- P3-3: prose fixtures ingest through UMS prose stage 02 (all 4, hash-verified).
- P2-3: predicate/rule revise → new version, old deprecated.
- P2-4: cardinality → SHACL min/maxCount; temporal marked non-expressible.
- P2-5: RDFS derived facts on /query, labeled.
- Full suite 413; binary rebuilt; 16-page sweep 0 failures.


### 2026-11-19 — round 1: stored procedures + UX polish

- `procs.py`: T-SQL/PL-SQL split + parse (reads, writes, guards); lineage edges
  and conditional rule candidates; wired into the DDL branch.
- Fixtures: settle_invoice.sql (T-SQL), assign_manager.sql (PL-SQL) in complex.
- Ontology buttons grouped (green promote, no red); Concepts Source column;
  semantic status badges; scannable matches lede.
- Tests: split/parse both dialects, pipeline lineage+rules. Full suite 416.


### 2026-11-19 — P4-2 code languages + P4-3 prose rules

- order_api.ts (TypeScript) and inventory_sync.go (Go) calling shared tables;
  both parse via the generic code extractor.
- finance_rules.md, hr_rules.md, inventory_rules.md with named relationships and
  rules; all parse as documents.
- Full suite 416.


### 2026-11-19 — P5-2/P5-3 + P5-4 assessed

- P5-2: bulk-select on Match review (checkboxes, select-all, Accept/Reject
  selected via /matches/bulk, actor bulk:selected).
- P5-3: sort control (severity/confidence/name/status) on Match review.
- P5-4: large-corpus performance deferred — no 10k-file corpus exists to test
  against; revisit with a real one.
- Full suite 416; binary rebuilt; live verified.


### 2026-11-19 — workspaces (which corpus am I on)

- `workspaces.py`: derive workspace from source URI; current/set_current; counts.
- Header switcher (name + source count); Sources page scoped to the active
  workspace; switch changes the data, not just the label.
- Full suite 416; binary rebuilt; scoping verified (multi_unit only in dropdown).


### 2026-11-19 — red team exercise

- Attacked extraction (adversarial inputs), domain boundary (false-merge), registry
  integrity, UI injection, decision endpoints, promote idempotency.
- HELD: adversarial inputs, cross-domain false-merge (0), self-match (0), dedupe,
  versioning, invalid status (400), UI injection (no reflection), idempotency.
- FOUND: phantom review events for nonexistent IDs; decision endpoints didn't
  verify the target exists; demo runs wide-open as demo·admin.
- FIXED: decide() now refuses unknown targets before writing any review event.
- Full suite 425; binary rebuilt.


### 2026-11-19 — ontology lint + taxonomy

- `lint.py`: tautology, undefined, univocity, class-vs-instance, is-a overload,
  orphan — severity + evidence, no auto-fix. `/lint` page.
- `taxonomy.py`: is-a from prose (article-stripped) and code inheritance; negated
  is-a as findings. `/taxonomy` page.
- Tests: 5 new. Full suite 430; binary rebuilt; both pages live.


### 2026-11-19 — closing the table-dump gap (P1–P5)

- P1: prose mining extended to definitions, taxonomy (isA), mereology (partOf).
- P2: `decisions.py` — decision/rationale claims from tickets and emails.
- P3: `extract_guards` in generic_code — business-logic guards from method bodies
  (Java/C#/Python) as conditional rule candidates.
- P4: taxonomy/mereology as explicit layers (isA/partOf predicates).
- P5: source mix + strength badge on the concept detail page.
- Enriched conglomerate now yields DDL + docs + code + email + proc rules.
- Full suite 431; binary rebuilt.


### 2026-11-19 — export content completeness

- SKOS: altLabel (aliases) + broader (is-a).
- OWL/RDFS: subClassOf (taxonomy) + NamedIndividual (instances/ABox).
- SHACL: sh:in allowed-values from accepted rules.
- Verified: SKOS Concept/prefLabel/altLabel/definition/broader; OWL Class/
  ObjectProperty/subClassOf/NamedIndividual; SHACL NodeShape/minCount/sh:in.
- Full suite 434; binary rebuilt.


### 2026-11-19 — concept typing + rule corroboration

- `concept_kind` + `type_concepts`: entity/event/role/value for all 56 concepts;
  kind badge on the ontology page.
- `corroboration`: stated (prose) rules matched to enforcement (schema/code) by
  shared subject + terms; mined business_rules.md so corroboration has material.
- Honest finding: rules were single-source (104/106 inferred); corroboration
  requires stated prose rules, which must be mined.
- Full suite 434; binary rebuilt.


### 2026-11-19 — blind spot: acceptance provenance

- FOUND: 55/56 "accepted" concepts were auto-promoted and never human-reviewed;
  the "accepted" badge was misleading. 0/53 predicates accepted either.
- The demo register is also a multi-corpus blend, not one coherent company.
- BUILT: `acceptance_provenance` (human / auto / unreviewed) shown on the concept
  detail page; Ontology page now states that "accepted" includes unreviewed
  auto-promotions.
- The honest fix is provenance visibility, not hiding it.


### 2026-11-19 — methodology + competency questions

- `methodology.py`: Ontology 101 stages with status; competency questions
  (add + coverage check with singular normalization).
- `/methodology` page: stage rail + CQ authoring + check.
- Tests: covered question, gap question, empty rejected, stage counts.
  Full suite 438; binary rebuilt; page + add verified live.


### 2026-11-19 — OWL coverage

- AUDIT: export had classes/properties/individuals/subclass only; no axioms a
  reasoner uses.
- ADDED: owl:equivalentClass (accepted sameConcept), owl:disjointWith (negated
  is-a, exclusivity), owl:FunctionalProperty (single-valued rules),
  owl:DeprecatedClass/owl:deprecated, rdfs:comment, owl:versionIRI, skos:altLabel.
- FIX: governed concepts now export as classes with definitions; annotations no
  longer skipped when a candidate already declared the class.
- Declared loss reports axioms that cannot be stated (endpoint not a class).
- Tests: 4 new (test_owl_axioms). Full suite 444; binary rebuilt.


### 2026-11-19 — SHACL coverage

- AUDIT: 58 shapes, only minCount/maxCount/sh:in; no messages, severity,
  datatypes, class constraints, or numeric bounds.
- ADDED: 457 shapes. Enforced shapes compiled once (same as validation) plus
  candidate shapes from enums/CHECKs/types/predicate ranges, marked Warning.
  sh:message + sh:severity everywhere; sh:datatype; sh:class + sh:nodeKind;
  sh:min/maxInclusive. Temporal rules compile to sh:lessThan.
- FIXED: sh:in now an RDF list (was invalid); shapes pass SHACL-SHACL meta-check.
- FIXED: frozen exe failed on /guardrails — owlrl lacks bundled metadata;
  build_exe.ps1 now copies metadata for owlrl/pyshacl/rdflib.
- Tests: 4 new + temporal test updated. Full suite 449; exe rebuilt and verified.


### 2026-11-19 — RDFS coverage

- AUDIT: rdfs.ttl had classes, labels, domain/range — but no rdfs:subClassOf,
  no governed concepts, no isDefinedBy. The defining RDFS axiom was missing.
- ADDED: subClassOf from the taxonomy (case-insensitive endpoint resolution),
  governed concepts/predicates, isDefinedBy, typed object properties.
- FIXED: prose taxonomy asserted nonsense ("Customer is a cust_id", "X is a
  fictional company"); code inheritance read the first field after a Python
  class colon as a parent. Links now assert only between known kinds; the rest
  are reported as unresolved on /taxonomy.
- FIXED: OWL subClassOf dropped on case mismatch (manager vs Manager).
- Tests: 4 new (test_rdfs, test_taxonomy_build). Full suite 454; exe rebuilt.


### 2026-11-19 — SKOS coverage

- AUDIT: every concept was marked topConceptOf (56/56), so the scheme had no
  roots; no mapping properties, collections, narrower, or history notes.
- ADDED: correct top concepts (roots only), skos:broader + skos:narrower,
  skos:exactMatch for accepted cross-vocabulary equivalence, skos:Collection per
  domain with members, skos:historyNote for superseded concepts, governed
  concepts alongside candidate classes.
- KEPT: lb:evidenceQuote / lb:evidenceSelector provenance (regression caught by
  test_export and restored).
- Tests: 4 new (test_skos). Full suite 458; exe rebuilt and verified.


### 2026-11-19 — metadata vocabularies (dcterms, DCAT, VoID)

- AUDIT: JSON-LD valid (97 nodes, parses), N-Triples fine, but no Dublin Core,
  no dataset description, no conformance statement anywhere.
- ADDED: dcterms title/description/created/modified/publisher/license +
  conformsTo on the SKOS scheme, OWL ontology, RDFS model, and SHACL shapes.
- ADDED: dataset.ttl — dcat:Dataset + void:Dataset with void:classes/properties/
  triples and a dcat:Distribution per artifact (media type, download URL).
- FIXED: rdflib Namespace attribute collision (DCTERMS.format); use subscript.
- Tests: 2 new (test_metadata). Full suite 460; exe rebuilt and verified.


### 2026-11-19 — deployment + discovery docs made current

- Both were the last "needs review" docs and both documented commands that fail:
  `lb init --db` (global flag order), `ingest --manifest`, `discover --profile`,
  `report --audience`. Rewritten against the shipped CLI.
- DEPLOYMENT: correct first-run sequence, OPENROUTER_KEY and the default
  model-assisted analysis, --no-llm air gap, build metadata requirement,
  smoke-test pages, upgrade steps, honest limitations.
- DISCOVER: rewritten as the input contract — folder layout, what each format
  contributes, commands that exist, refusals, privacy, and stated scale limits.
- docs index: 36 current, 6 historical, 0 needs review.
- Full suite 460; exe rebuilt; both pages verified live.


### 2026-11-19 — LLM awareness and wiring

- AUDIT: settings already had provider/key/model fields, but no way to test the
  wiring, no awareness outside settings, and two real bugs.
- FIXED: ontology "Mine" built LLMOptions(enabled=True) with no provider/key.
- FIXED: `lb start` ignored --db and always served the demo workspace.
- ADDED: settings.llm_status (provider, model, key origin, reason); Analysis
  model panel with Test connection; /settings/test-llm; dismissible banner in
  the shell; `lb model status|test`.
- Consistent default: unset toggle = model when a key resolves; no key = run
  deterministically rather than wait on a call that cannot work.
- Verified: real test call answered in 593 ms; banner renders on an unconfigured
  store; 6 new tests.


### 2026-11-19 — reviewer workflow UX

- AUDIT: relationships had no forms at all (53 predicates, no way to act);
  concept detail could curate but not accept/reject; run page said nothing about
  the model at the point of action.
- ADDED: /relationships status filters + per-row decisions + multi-select bulk
  (POST /ontology/bulk, one review event per item, stale ids skipped); concept
  detail decision panel; run-page model notice for both configured and
  unconfigured states.
- FIXED: concept_detail_page used the store after close() — every concept page
  was a 500. Caught by the new page test.
- Tests: 4 new (bulk accept, stale-id safety, relationships page, concept page).
  Full suite 470; exe rebuilt and both model branches verified live.


### 2026-11-19 — bug sweep

- Static: no use of a store after close; no unclosed stores outside the factory.
- Dynamic GET sweep over all 61 routes with real ids: no 5xx.
- Dynamic POST sweep with empty bodies: one 500 (methodology check, unknown id).
- Found and fixed: methodology 500 -> 404; workspace switch accepted any name
  (now ignored unless known); connection test inherited a 90s timeout (now 15s,
  no retries); stray decorator made the welcome page also a POST endpoint.
- Empty-register paths (export, reports, taxonomy, lint, methodology,
  calibration, instances, synonyms, corroboration) all clean.
- Path traversal on file routes: 404, nothing leaked. CLI bad input: no
  tracebacks.
- Tests: 4 new (test_robustness). Full suite 474; exe rebuilt; sweep clean.


### 2026-11-19 — happy path, edge cases, coverage

- Coverage: 87% of statements. Engine modules >90%; cli.py was 51%, start.py 60%.
- HAPPY PATH (new test_journey.py) found: concepts were never promoted at all
  (fresh register had predicates/rules, zero concepts), and the job status word
  was completed, not done.
- Added: promote_concepts + lb promote (CLI parity with the UI).
- Prose: "A customer is a party that buys…" now becomes a definition; taxonomy
  and negated forms excluded.
- Store: 30s busy timeout so job + reviewer writes do not 500.
- New suites: test_journey, test_edge_cases_more, test_security_edges,
  test_cli_commands, test_registry_lifecycle. TESTING.md written and indexed.
- Frozen exe smoke: init→ingest→discover→promote→export→validate, exit 0,
  17 artifacts, conforms: yes.


### 2026-11-19 — backlog, bulk for all kinds, benchmark command

- Wrote BACKLOG.md: fixed list, open credibility/product/polish items, and the
  definition of done. Indexed at /docs/backlog.
- Ontology page: bulk accept/reject for concepts, predicates, and rules using
  form="" association (no nested forms).
- lb benchmark: exposes the semantic fixture (6 cases, exit 1 on failure); it now
  uses its own store because the caller's store was locked.
- test_returning_reviewer: decisions survive restart and re-analysis; deprecated
  concept appears as a SKOS history note after export.
- CI matrix: windows-latest + ubuntu-latest, fail-fast false.
- Full suite 498; exe rebuilt.


### 2026-11-19 — OWL depth: cardinality, identity

- AUDIT: candidate OWL still lacked Restriction/min-max cardinality and
  InverseFunctionalProperty although the DDL supplies both.
- ADDED: maxQualifiedCardinality 1 per FK; min 1 when the FK is NOT NULL (only
  where a declared relationship exists); FunctionalProperty per column;
  InverseFunctionalProperty for PK and UNIQUE columns.
- Demo export: 3878 triples, 297 functional, 28 identity, 26 hasKey, 3
  restrictions; OWL-RL closure clean.
- Tests: 3 new in test_owl_axioms (nullability cardinality, identity, functional).
  Full suite 501; exe rebuilt.


### 2026-11-19 — SHACL per-column paths

- FOUND: candidate shapes used one path per table, so column datatype shapes
  contradicted each other and enum shapes matched nothing. Also shapes were
  created before their path resolved, producing 16 pathless shapes on the demo
  register (caught by SHACL-SHACL meta-validation).
- FIXED: per-column property paths, case-insensitive table/column resolution
  (slug preserves case, so Invoice != invoice), and path resolved before the
  shape is created.
- Demo: 257 property shapes, 0 without sh:path, 195 warnings, meta-valid.
  Enforcement proven: bogus enum value rejected, allowed value conforms.
- Tests: 3 new/updated (per-column paths, enforcement, snake_case labels).
  Full suite 504; exe rebuilt.


### 2026-11-19 — quick start and version truth

- AUDIT: README had a bare install snippet, no prerequisites, no venv, no
  dependency explanation, and a stale test count.
- ADDED: QUICKSTART.md (prereqs, venv on both shells, dependency table, six-step
  first run, UI order, model setup, troubleshooting table, uninstall), indexed
  and linked from README.
- FIXED: lb --version said 0.1.1; __version__ was hard-coded. Now read from
  package metadata, with a test that compares it to pyproject.
- Verified: editable install creates the lb entry point; the quickstart sequence
  runs end to end (init/ingest/discover/report/promote/export, exit 0, all
  reports written); counts made drift-proof.
- Suite 511; exe rebuilt, reports 0.2.0.


### 2026-11-19 — documentation accuracy pass

- Mechanical audit (commands, flags, routes, paths, versions, counts): clean
  except false positives; `lb graph` remains labelled not-implemented.
- Feature-coverage matrix found gaps: README missing KG/benchmark/model/lint/
  workspaces; CAPABILITIES missing promotion, decision panels, benchmark, KG,
  loss report; QUICKSTART/DEPLOYMENT missing `lb instances`.
- FOUND behind the docs: the ABox was UI-only. Added `lb instances`
  (populate + link, --json, --max-sources).
- FOUND by running the README verbatim: the first run called the cloud model
  (minutes, cost). First runs in README and DEPLOYMENT are now --no-llm;
  verified 10.3s, 795 instances, 600 edges, all exports.
- Suite 512; exe rebuilt.


### 2026-11-20 — demo switching and scope honesty

- AUDIT: the switcher filtered only Sources, defaulted to the largest corpus (so
  most files were hidden on first view), and there was no way to pick a different
  demo set from the UI.
- FIXED: default is now "All corpora"; the selector lists company labels and
  counts; a scoped Sources page shows "Showing N of M ... the ontology pages
  report the whole register" with a "Show all corpora" action.
- ADDED: /demo-data cards have Analyze fresh (clean run on that corpus) and Show
  its sources.
- Tests: 5 new (default all, scoping filter + banner, reset, unknown ignored,
  demo actions). Suite 517.


### 2026-11-20 — seam probes

- Probed the classes of bug the earlier work missed: encoding/paths, export
  determinism, spreadsheet injection, concurrency, fault handling.
- FOUND (security): a definition beginning with "=" became a live formula cell in
  review.xlsx and verbatim in review.csv. Neutralized with a leading apostrophe;
  test asserts no data_type='f' survives.
- FOUND (reproducibility): two exports differed. Model metadata carried the run
  timestamp; N-Triples order came from the serializer. Timestamps moved to
  dataset.ttl, bnodes canonicalized, statements sorted; exports now byte-stable.
- CLEAN: unicode/CRLF/BOM corpus with spaces in the path; 60 concurrent requests
  during a running job (only 200/303); a simulated pipeline failure ended the job
  as "failed" with the error recorded.
- Suite 525.


### 2026-11-20 — OWL deep pass

- Built an invariant auditor over the exported OWL: dangling domain/range,
  subClassOf, hasKey class and items, disjointWith, restriction targets, declared
  individual types, and class-as-individual punning.
- FOUND 5 defects: hasKey on snake_case non-classes; prose-name domain/range;
  governed predicates asserted between classes; individuals typed with undeclared
  classes; cardinality restrictions on an undeclared property (a dedup had
  removed the predicate declaration block).
- FIXED: shared `_resolve_in` resolver (case/underscore/plural), governed
  predicate declarations restored with resolved endpoints, individual types
  resolved (or the class declared from observation for CSV-only corpora), hasKey
  limited to exported classes and actual key properties, onClass resolved.
- RESULT: candidate 26 hasKey, accepted 24, zero dangling references in both;
  OWL-RL closure clean.
- Tests: test_owl_invariants (2). Suite 527.


### 2026-11-20 — the four leverage items

- EVALUATION: gold files for easy and conglomerate, `evaluation.py`, `lb evaluate`.
  easy 1.00/0.75 concepts (prose-only term missed), 1.00 relations; conglomerate
  1.00/1.00 concepts and relations; taxonomy proposed 1.00, asserted 0.00 (gated).
- TYPING: kind_basis column, set_concept_kind, concept-page selector, criteria
  documented. Heuristic proposes; reviewer decides; basis recorded.
- CQ BY QUERY: answer_with_query resolves terms, runs SPARQL, stores query and
  row count; unresolvable questions are gaps naming the missing terms.
- AXIOMS: OWL 2 RL construct check + claim, unqualified cardinality, transitive
  parthood, inverse only when evidenced.
- Fixed: schema copy drift; "is a" definitions read as taxonomy (weak filter).
- Tests: 13 new. Suite 539.


### 2026-11-20 — concept promotion, completed

- VERIFIED the earlier fix: fresh register 0 concepts -> promote creates 33.
- FOUND the remaining half: prose-defined terms were still not promoted, so
  "active customer" never became a concept; and the button reported nothing.
- ADDED: promotion from definition_claim terms (source defined:prose), label
  cleaning (articles, punctuation, sentence-like), case-insensitive dedupe,
  conflicting definitions left empty.
- ADDED: redirect carries counts; page shows what was promoted and that nothing
  is accepted yet.
- Evaluation now promotes before measuring: easy 1.00/1.00 concepts and
  relations, conglomerate 1.00/1.00, taxonomy proposed 1.00 (asserted 0, gated).
- Tests: 4 new. Suite 543.


### 2026-11-20 — LLM effectiveness audit

- AUDIT: demo register showed semantics dominated by structure (47 concepts,
  43 predicates, 103 rules structural; 1, 6, 11 from the model). Taxonomy and
  mereology were only mined by a manual button; kinds were pure suffix heuristics.
- FOUND: LLM relation candidates were never promoted (promotion read FK inference
  only), and model kind hints were dropped — model output was partly dead letters.
- FIXED: schema asks for taxonomy/mereology/kind; candidates carry kind_hint;
  promotion promotes LLM relations (source llm:prose, quote evidence) and records
  kind basis model; isA/partOf reach the registry.
- DOCS: CAPABILITIES gains the deterministic-vs-model division and the three
  honesty rules.
- Tests: 3 new. Suite 557.


### 2026-11-20 — model predicate labels normalized

- Verified the gap with a live model call on paraphrase-heavy prose: deterministic
  lane produced 0 concepts and 0 predicates; the model produced 3 definitions
  (concepts), 3 relations ("owe", "reverses", "belongs to"), and 1 taxonomy.
- Normalized predicate labels to camelCase at extraction and promotion, so
  "belongs to" -> belongsTo and "has_status" -> hasStatus.
- Suite 557; exe rebuilt.


### 2026-11-20 — axioms vs rules, LLM-first semantics

- CONCEPT: axioms are true of the domain and reason over; rules constrain data
  and validate. Built a separate `axiom` registry with evidence, review, and
  status; `/axioms` page; only accepted axioms export, and never dangling.
- CAPTURE: both LLM lanes (analysis extraction and deep mining) now ask for
  axioms (subsumption, disjointness, cardinality, domainRange, identity) with
  quotations; quotes are verified before storage.
- DISTINGUISH: `rule_target` classifies each rule as axiom, shape, derivation, or
  human, shown on the Rules page.
- FOUNDATIONAL: kinds are now OWL classes (Entity/Event/Role/Value), pairwise
  disjoint; concepts are subsumed by their kind; closure stays consistent.
- EVALUATION: added benchmarks/hostile (paraphrase, no DDL). Deterministic 0.00 on
  concepts/relations/taxonomy; model 1.00/1.00 concepts and taxonomy, relations
  recall 1.00 at precision 0.40. README reports both lanes.
- Tests: 4 axiom tests + 3 kind tests + evaluation tick. Suite 565.


### 2026-11-20 — unprompted audit (no user hint)

- Ran five probes: route authorization coverage, route fuzzing with bogus ids,
  database invariants, export invariants (SKOS/SHACL/XLSX/CSV), and packaging.
- FOUND: anonymous POST /workspace (state mutation without require); review-pack
  silent loss of 283/872 candidates (constraint/definition/value_set omitted from
  CSV+XLSX); review events mislabelled (concept/rule decisions stored as
  "candidate"); re-analysis orphaned events for cleared entities; 5 predicates
  with endpoints that never resolved (resolver only looked at accepted concepts).
- FIXED all five; added `lb doctor [--fix]` to institutionalize the checks,
  with tests for dangling edges, orphan events, retired history, credential
  persistence, and export completeness.
- CAUGHT A SELF-INFLICTED REGRESSION: FK cardinality matched resolved labels by
  string and lost every restriction; now compared in normalized form.
- Suite 572.


### 2026-11-20 — TBox vs ABox

- FOUND: "Mount Everest is a mountain" was classified as is-a and would emit
  rdfs:subClassOf. The two relations were conflated at the prose parser.
- FIXED: strong forms stay is-a; weak "is a" is instance_of for a named
  individual (all words capitalized) or a label that already names an instance.
  Individuals are created in the ABox, typed by their class, shown separately on
  the Taxonomy page; OWL exports rdf:type only; SKOS gains no broader link.
- Model prompt distinguishes them and accepts an individuals list; doctor flags
  individuals whose type is not a concept.
- Tests: 4 new. Suite 576.

## Next queue (M1)

M1 complete. Next: M2 — bounded contexts within a domain, conditional mapping records, definition-grounded adjudication.
4. Column-level lineage into the provenance graph.
5. Compare UI: matrix, purpose selector, per-concept compare action.
6. Column-level lineage into the provenance graph.

## Deferred with triggers

- Embeddings: measured retrieval gap.
- Investigation loop: after M1–M2 decisions are stable.
- Justification engine: after bounded contexts and conditional mappings.
- BFO/CCO, FIBO: external requirement.
- Entity resolution: not this product.
