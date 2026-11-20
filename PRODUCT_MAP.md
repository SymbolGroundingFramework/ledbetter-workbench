# Product map: what exists, what we want, and how to get there

**Status:** current · **Audience:** product/engineering · **Date:** 2026-11-12

Three lists, then the two structural questions: multi-project, and a conglomerate
whose subsidiaries own subsidiaries.

Everything in section 1 is implemented and covered by the test suite unless it is
marked *(LLM-dependent)*. Section 2 is a wishlist, not a promise. Section 3 is the
path, in dependency order.

---

## 1. What the workbench does today

### Ingestion and evidence
- Reads a folder of DDL, code, documents, email, tickets, ETL specs, and SQL.
- Scope from manifests (`scope.yaml`, `corpus.yaml`) or folders:
  `systems/<unit>/departments/<dept>/`, `.../contexts/<context>/`, `domains/<dept>/`.
- Content hashing, immutable revisions, revision chains, captured bytes.
- Quotations are verified against the captured revision, not the current file.
- Archives are expanded with bounds; binary, PDF, Office, and OLE files are named
  gaps rather than silent failures.
- A run reports what it covered and what it skipped.

### Extraction
- DDL: tables, columns, keys, comments, schema-qualified names, views.
- Email: definitions, policies, decisions.
- Tickets/JSON: problem statements, acceptance criteria.
- Markdown/HTML: glossaries and definitions.
- Python: AST classes and properties.
- Other languages by shape: C, C++, C#, Java, Rust, Go, Kotlin, TypeScript/JS,
  Ruby, PHP, Swift, Scala, Dart, Lua, Perl, Zig, F# — types, fields, doc comments.
- ETL specifications: XML/JSON source→target declarations, labelled by tool
  (SSIS, ADF, Matillion, Informatica, Talend, Pentaho, Airbyte, generic).
- SQL lineage: CTAS, INSERT…SELECT, MERGE, dbt `ref()`/`source()`.
- Column lineage: INSERT and CTAS, alias-resolved.

### Meaning
- Claim register: source → span → definition claim, with standing and gaps.
- Table-level domain inference *(LLM-dependent)*: multiple domains, confidence,
  reason; overrides the folder for matching.
- Domain is a boundary: no cross-domain candidate pairs, links, or conflicts.
- Bounded contexts within a unit and domain; cross-context pairs are conditional.
- Conflicts classified: policy vs implementation, proposal vs current, scope,
  time, possible same scope.
- Concepts as views: aliases, preferred label, links; no merging.
- Open questions from unresolved decisions and from superseded evidence.

### Matching and review
- Deterministic blocking: abbreviation expansion, token containment, definition
  overlap, same-name/different-definition.
- Batched LLM adjudication with quotations *(LLM-dependent)*; semantic sweep
  *(LLM-dependent)*; spelling-twin suppression.
- Review outcomes: accepted, rejected, distinct, unresolved; review events.
- Table alignment engine:
  - deterministic summaries (unit, domain, key, comment, columns);
  - four retrieval channels fused by reciprocal rank;
  - column-set comparison with coverage and gaps;
  - LLM adjudication with conditions and differences *(LLM-dependent)*;
  - purpose-scoped proposals, decisions, and per-pair drill-down;
  - multi-domain matching by intersection.
- Same-domain cross-unit links with `closeMatch` and `definitionConflict`;
  decisions recorded.

### Provenance and output
- PROV-O graph: revisions, qualified generation/usage, review activities with
  role and plan, decisions, aboutness, alternates.
- Data lineage as PROV activities: table and column transfers with
  `prov:used`/`prov:generated`.
- Exports: SKOS, OWL, SHACL, JSON-LD, Cypher, SQLite, CSV, XLSX,
  `provenance.ttl`, `completion.md`.
- Per-domain bundles: SKOS Turtle, JSON, README per domain.
- Provenance page tracing a term through inference and lineage.

### Experience
- Two first-class modes: explore a unit; compare units.
- Domain matrix (domains × units), unit pages, domain pages, concept pages.
- Scope-aware search across candidates, definitions, sources, reconciliation,
  table alignment.
- Reconciliation queue, conflict list, open questions, lineage, export.
- Themes, in-app documentation (charter, roadmap, white paper, method, guides).

### Quality
- 466 tests, including edge cases (empty corpus, hostile search input, unknown
  pair 404, cross-domain non-pairing, cross-context non-merging, decision
  preservation).
- Deterministic offline gate; semantic benchmark fixture.
- Live page sweep of 18 routes with zero failures after the final build.

---

## 2. Wishlist

### 2.1 Finish what is started
- Purpose selector on the compare view (table alignment has it; cross-unit does not).
- Definition-grounded adjudication tuning; measure false-merge rate on a gold set.
- Column-level alignment *inside* table matching (currently column names, not
  column meanings).
- Alignment benchmark with reviewed gold pairs; precision/recall per domain.
- Per-concept "compare across units" action carrying scope into the compare mode.

### 2.2 Extraction breadth (highest user-visible gap)
- PDF and DOCX text extraction; OCR later.
- OpenAPI / JSON Schema / Avro / Protobuf: the real interface contracts.
- dbt: models, sources, tests, docs as first-class artifacts.
- BI semantics: Looker/Tableau/Power BI measures and definitions — often where
  the business definition actually lives.
- Stored-procedure semantics: reads, writes, filters, conditions, not just edges.
- More ETL tools and **column-level** mappings from specs.
- Confluence/Notion exports, SharePoint/M365 mail exports.
- Java/C#/Go AST depth: inheritance, generics, annotations, call graphs.

### 2.3 Semantics
- Temporal meaning: effective dates on definitions; "what did customer mean in 2023?"
- Negative evidence: "we no longer use X", deprecations, migrations.
- Near-duplicate detection with `prov:wasQuotedFrom` so ten copies are not ten
  independent confirmations.
- SHACL authoring from observed constraints (not only export).
- Unit harmonization: propose a group-level concept from several unit concepts,
  reviewed, never automatic.
- External crosswalk layer (FIBO, industry models) when a customer needs it.
- Language/localization: labels and definitions in more than one language.

### 2.4 Workflow and governance
- Stewardship: assign owner, due date, comments, bulk decisions, saved views.
- Impact analysis UI: "this file changed; these decisions need review."
- Approval policies per domain/unit; group vs unit authority.
- PII/sensitivity classification overlay; redaction on export.
- Published snapshots: versioned releases with a manifest and diff.
- Multi-user auth and role-based access; audit-log export.

### 2.5 Operations
- Incremental re-index: only changed sources and their dependents.
- Performance budget at 10k files / 1M columns; parallel extraction.
- Resumable jobs; crash-safe queue.
- Scheduled runs and drift detection in CI.
- Backup/restore of the whole project, including captures.
- Plugin boundary for parsers so vendors can be added without a release.

### 2.6 Integrations and deliverables
- OpenLineage export for data catalogs.
- Atlas/Collibra/DataHub import/export.
- Git integration: corpus as a repository, runs as commits.
- HTTP API and CLI for automation.
- Data contracts generated per domain bundle.
- Glossary portal for business readers (read-only, no register complexity).

### 2.7 Ideas not previously discussed
- **"Explain this" Q&A** over the register, grounded in claims and quotations only.
- **Confidence calibration dashboard**: model confidence versus reviewer agreement.
- **Alignment drift monitor**: re-run a domain and show what changed.
- **Definition diffing**: side-by-side definitions with word-level changes.
- **Synthetic corpus generator** for scale and edge-case testing (we have small
  fixtures; not a generator).
- **Ontology linting**: orphan classes, undefined properties, cyclic broader links.
- **Cost estimator** before a Deep run (files × shards × expected calls).
- **"No model" mode** guarantee: every deterministic path auditable without an API key.
- **Reviewer workload view**: unassigned proposals by domain and age.
- **Onboarding wizard** that builds a sample project from the user's own files.

---

## 3. From here to there

Order is by dependency and by what unlocks the most value per unit of work.

**Phase A — Trust the current engine (1–2 weeks).**
1. Live Deep run on a real corpus with a key; compare output to the stubbed tests.
2. Gold-set benchmark for alignment: 50–100 reviewed pairs across two domains.
3. Measure false merges, missed synonyms, abstention quality.
4. Fix what the benchmark proves, not what the roadmap guesses.

**Phase B — Close the semantic gaps (3–5 weeks).**
5. Definition grounding and temporal definitions.
6. Column-level alignment and column purpose in table matching.
7. OpenAPI/Avro/Protobuf and dbt extraction.
8. PDF/DOCX; then stored-procedure semantics.

**Phase C — Structure (2–3 weeks).**
9. Org-unit tree (section 5) with parent/child, effective dates, rollups.
10. Multi-project workspaces (section 4), then an optional group layer.

**Phase D — Deliver and govern (3–4 weeks).**
11. Published snapshots and diffs.
12. OpenLineage/catalog export; API/CLI.
13. Stewardship, RBAC, redaction.

**Phase E — Intelligence (later).**
14. Investigation loop, grounded Q&A, embedding retrieval behind the existing
    interface, external crosswalks.

---

## 4. Multi-project: pros and cons

### What "multi-project" means here

Three different things are often conflated:

1. **Workspaces** — unrelated corpora (different clients, divisions, demos), each
   with its own register and exports. No shared semantics.
2. **A conglomerate project** — one register, many units, one hierarchy, cross-unit
   alignment. This is what the current `system`/`department` model approximates.
3. **A group layer** — cross-*project* alignment, where two separately governed
   registers are compared without merging.

The current product is (2), with a flat unit list. (1) and (3) do not exist.

### Pros of multi-project

- **Isolation**: one client's definitions cannot leak into another's register or
  exports. This is decisive for consulting and for regulated units.
- **Cleaner exports**: a bundle per project, not one giant graph.
- **Different settings**: model, budget, themes, domains, review policy per project.
- **Parallel work**: two analyses at once, separate databases, no contention.
- **Lifecycle**: archive a finished project; keep the demo pristine.
- **Onboarding**: a new project starts empty instead of inheriting history.
- **Permissions**: project-level access is simpler to reason about than row-level.

### Cons of multi-project

- **No cross-project questions** unless a group layer exists; three copies of a
  "customer" definition with no way to compare them.
- **Duplication**: the same shared corpus (group policies) copied into every project.
- **UI and mental model**: a project switcher, per-project settings, "where am I?"
- **Migrations**: schema changes must run per database; version skew is real.
- **Global search** becomes project-scoped or needs federation.
- **Storage**: captured bytes duplicated across projects (content-addressed per
  project, so no dedupe across projects).
- **Provenance** across projects needs explicit cross-project identifiers.

### Recommendation

Implement **workspaces** as the unit of isolation, and keep the conglomerate as a
*workspace with a hierarchy* — not as many projects.

- A workspace = one SQLite database + captures + settings + out directory.
- A registry file (or `dbs/` folder) lists workspaces; the UI gets a switcher.
- The conglomerate remains one workspace with `org_unit` rows.
- Build the **group layer** only when a customer actually needs to compare two
  independently governed registers. Model it as a read-only alignment database
  referencing `workspace_id:concept_id`, never as a merge.

This keeps today's strongest property — one register, one provenance trail — while
giving isolation where it matters.

---

## 5. The conglomerate with nested subsidiaries

### The modeling gap

Today a unit is a flat string (`system`). That is enough for siblings, and the
multi-unit demo is siblings. It is wrong for:

- a subsidiary that owns another subsidiary (parent → child → grandchild);
- a division that contains legal entities;
- a joint venture owned by two groups;
- a shared-service entity that serves several units;
- reorganizations, where the tree changes over time.

Flat sibling treatment would compare a parent's HR with a grandchild's HR as
peers, when the parent's definition is often the group standard and the
grandchild's is a local implementation. That is a different question.

### Design

**Data model (additive):**

```
org_unit
  unit_id, name, kind (group | division | subsidiary | legal_entity | jv | shared_service)
  parent_id -> org_unit.unit_id            -- tree, not a string
  valid_from, valid_to                      -- reorganizations are temporal
  ownership_pct, consolidation (full | equity | none)
  external_id, notes

artifact_scope
  source_id, unit_id, role (owns | describes | shared)
  declared_by, assigned_at
```

- Keep `source.system` for compatibility, but treat `org_unit` as authoritative
  once a tree exists; migration writes a root unit for each existing `system`.
- A source may have **many** scopes. A payroll system owned by group HR describes
  five subsidiaries; forcing it into one folder is the current limitation.
- Concepts inherit the scope of their sources; a concept can exist in several
  units.

**Processing:**

1. Extract per unit (unchanged), with the unit's own model.
2. Build the tree, including effective dates.
3. Generate comparison candidates **by relationship**, not all pairs:
   - parent ↔ child (policy vs implementation),
   - sibling ↔ sibling (peer units),
   - same division (shared standards),
   - opt-in global scan for a domain.
4. Adjudicate with the relationship in the prompt: "parent standard vs local
   implementation" is a different question from "two peers".
5. Store the mapping with its **scope relationship** and purpose.
6. Rollups are explicit: a group-level concept is proposed from child concepts,
   reviewed, and linked — never computed by union.

**Why relationship-aware matters:**

- `O(n²)` domain comparisons explode: 100 units × 10 domains ≈ 45,000 pairs per
  purpose. Relationship-aware candidate generation reduces this to the edges of
  the tree plus selected peers.
- Parent-child differences are often **intended** (local law, local payroll).
  Recording them as `definitionConflict` would be wrong; they are
  `conditional`/`narrower` with a reason.
- Sibling differences are more likely accidental and worth harmonizing.

**UX:**

- Tree view of the group, with unit detail and a breadcrumb that shows the path
  (`Group > Division > Subsidiary > Domain > Concept`).
- Comparison view defaults to "parent vs this unit" and "siblings", with a global
  option.
- A mapping badge says which relationship it was judged under.
- Rollup page: group concept, contributing units, status, and the open differences.

**Risks and decisions:**

- **Ownership does not imply sameness.** A 100%-owned subsidiary can still have a
  legitimately different customer definition.
- **JV and shared services break the tree.** Model them as units with multiple
  `artifact_scope` rows and an explicit `jv` kind; do not force a single parent.
- **Reorganizations** require temporal edges; a mapping must record which tree it
  was judged under, or history becomes unexplainable.
- **Group authority** is a policy, not a graph property: who may approve a
  group-level mapping is a governance setting.

### Recommendation

Build the `org_unit` tree and multi-scope `artifact_scope` **before**
multi-project workspaces. Hierarchy is a property of one conglomerate register;
workspaces are an isolation feature. Doing hierarchy first avoids building a
project switcher around a model that cannot represent the customer's org chart.

---

## 6. Next 30 / 60 / 90

**30 days**
- Live validation run and an alignment gold set; fix measured defects.
- Purpose selector on compare; per-concept compare action.
- `org_unit` schema and migration from `system`; tree UI read-only.

**60 days**
- Multi-scope artifacts; relationship-aware candidate generation and prompts.
- Rollup proposals; hierarchy-aware candidate limits.
- Workspaces (registry + switcher) if isolation is a real need.

**90 days**
- OpenAPI/Avro/Protobuf and dbt extraction; PDF/DOCX.
- Published snapshots and diffs; OpenLineage export.
- Stewardship and RBAC scoped by workspace/unit.

---

## 7. What not to do

- Do not merge units into one ontology to make comparison easy.
- Do not infer ownership from folder names.
- Do not build a graph UI before the lists and matrices are trusted.
- Do not add embeddings before the retrieval benchmark exists.
- Do not build multi-tenant server infrastructure for a local-first product.
- Do not treat a subsidiary tree as a permission model; it is a semantic model.
