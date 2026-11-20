# LEDBETTER WORKBENCH — DECISION RECORD
### Locked 2026-11-05

This file exists so the naming, the product boundary, and the semantic boundary do not drift again. If a later document contradicts this record, this record wins until it is explicitly superseded.

---

## D1 — Naming

| Layer | Name |
|---|---|
| **Platform** | **Ledbetter Workbench** |
| **Workspace** | **Ledbetter Studio** — discovery, model, governance |
| **Engine** | **Ledbetter Compiler** — the model compiler |
| **Modes** | **Discover** · **Model** · **Govern** |

**Not used, and why:**

- **Ledbetter Collector** — retired 2026-11-06; the downloader is removed. The customer supplies files.
- **Ontology Studio** — incumbent at ontology-studio.com; exact-string collision.
- **Ledbetter Ontology Studio** — still contains the incumbent string; longer; reads like a university department.
- **SGF Studio / UMS Studio** — acronyms with no search equity; the book's prose suppresses SGF; UMS is overloaded.
- **Groundwork** — already a construction-analytics software brand.

**Tagline:** *The ontology workbench. Files in. Model out.*

---

## D2 — Semantic boundary

**The Workbench is not a reasoner.**

- It produces an OWL 2 module that an external reasoner consumes.
- It does not embed HermiT, ELK, Pellet, GraphDB, Stardog, or RDFox.
- It does not infer into standing, authority, or truth.
- It validates with SHACL; it aligns with SKOS-grade mappings.

**Exports:**

- `ontology-candidate.ttl` — candidate TBox; not operational.
- `ontology-accepted.ttl` — accepted TBox; the operational module.
- `instances-accepted.ttl` — optional accepted ABox.
- `skos.ttl` — concept scheme.
- `shapes.ttl` — SHACL validation.
- `jsonld/` — JSON-LD.
- `rdfxml/`, `owlxml/` — optional legacy formats.
- `graph.cypher` — Neo4j DDL + seed.
- `ontology.db` — portable SQLite typed store.
- `alignment-pack.yaml`, `queries/`, `register.yaml/.json`, `review.xlsx`, `brief.md`, `gap-report.md`, `drift.json`.

**Reasoning rules:**

- OWL domain/range is inference, not validation. SHACL is validation.
- No automatic `owl:sameAs`. Identity is a claim.
- Time and provenance are annotations or reified claims; OWL 2 has no standard temporal semantics.
- BFO/CCO support is **declared alignment**, never compliance.
- A reasoner's inference is not a source assertion; it does not acquire standing.

---

## D2a — The reasoning boundary

The Workbench does not embed a reasoner. It exports an **OWL 2 module** — candidate TBox, accepted TBox, optional ABox — that an external reasoner consumes. The split is deliberate: the Workbench governs which types are accepted; the reasoner computes what follows from the accepted axioms.

- **What a reasoner reads:** Turtle, RDF/XML, or OWL/XML, usually loaded into a triplestore (GraphDB, Stardog, Jena, RDF4J, RDFox) or an OWL API application (HermiT, ELK, Openllet). Neo4j via Neosemantics is a property graph with limited inference, not full OWL DL. Relational data reaches a reasoner through an explicit mapping layer (R2RML, OBDA, ETL); a reasoner does not know which SQL column maps to which ontology property.
- **What it is good for:** classification, subsumption, consistency, transitive and multi-hop entailment, defined-class membership, disjointness, cardinality.
- **What it is not good for:** truth, standing, authority, provenance, time, closed-world absence, transactions, label mapping.
- **Label mapping is not reasoning.** A mapping from `cust_nm` to a profile property is a governed claim; a reasoner reads axioms and instances, not column names. If the problem is "our columns have different names," the answer is a mapping contract, not a reasoner.
- **Sound and complete is relative to the axioms and the profile.** OWL 2 DL is NEXPTIME-complete in the worst case; EL/RL are tractable; OWL Full is undecidable. Determinism is not truth.
- **No automatic promotion.** An inferred classification is a derived fact, not an institutional decision; if it matters, a named ratifier must promote it like any other claim.
- **Use a reasoner only when** the rule requires classification or entailment over a changing axiom set, and a wrong answer has legal or safety consequences. Otherwise use SQL, Cypher, SHACL, or an LLM with tests. Many enterprise "ontology" requests fail this test; say so.

---

## D3 — Store and identifiers

- **Standalone store:** `studio.db` (SQLite).
- **Integrated store:** the UMS ledger, with `ls_`-prefixed tables.
- **Portable export:** `ontology.db` (SQLite).
- **CLI binary:** `lb`.
- **CLI commands:** `lb ingest`, `extract`, `review`, `align`, `export`, `validate`, `report`, `diff`, `ci`, `serve`.
- **No second home:** the Studio does not create a parallel ledger when integrated.

---

## D4 — One product, three modes

| Mode | Job | Input | Network |
|---|---|---|---|
| **Discover** | register, parse, extract candidates, conflicts, domains | user-supplied files | no |
| **Model** | compile a draft model, apply patterns, surface exceptions | the register | no |
| **Govern** | standing, authority, scope, version, alignment, export | the register and model | no |

- The customer supplies the corpus; the Workbench never fetches.
- There is no Collector, no downloader, no connector, and no credential store.
- The Workbench never holds a credential or opens a socket to a source.
- A plain folder works; a manifest is optional. The corpus carries files, hashes, scope, capture time, and optional encryption/signature.
- The Workbench verifies the corpus manifest and refuses unknown major schema versions.

---

## D5 — Authority is a claim

- Authority is scoped: `AUTHORITATIVE_FOR(theme, beneficiary, attribute, standing, basis, actor, effective, review)`.
- The system does not auto-rank sources or auto-merge definitions.
- Policies apply at `(domain, predicate, source-class)`; clustering and materiality reduce review volume.
- The losing claim stays visible as `superseded`, `disputed`, or `scoped-out`.
- A decision is recorded with an actor, a basis, an effective date, and a review date.

---

## D6 — Standalone and lock-in

- Standalone mode is **first-class**, not a demo: same bundle, same review, same alignment, same exports.
- UMS is an **optional backend**, not a dependency.
- Without UMS, the Studio loses the cross-lane join with prose and tabular claims; it does not lose the workbench.
- The bundle format is open; the store is SQLite; the exports are standards. The customer leaves with their data.

---

## D7 — What this record forbids

- Calling the platform **Ontology Studio** or **Ledbetter Ontology Studio**.
- Embedding a reasoner in the Studio.
- Implying the Workbench replaces a reasoner.
- Treating an inferred fact as an accepted claim.
- Shipping a downloader, connector, or credential store.
- Connecting to a source at runtime.
- Treating a file corpus as a live system.
- Auto-merging conflicting definitions.
- Claiming BFO/CCO compliance.
- Claiming measured results before a named pilot corpus.
- Printing a single "ontology quality score."
- Emitting an export with an empty loss report.
- Auto-assigning a term to a domain.
- Hard-coding a closed domain enum.

---

## D8 — Open items

1. **Trademark clearance** — Ledbetter Workbench / Studio / Compiler.
2. **Candidate Explorer** — rendered in `screens/v2/06_candidates.png`; not built.
3. **Alignment** — rendered in `screens/v2/08_alignment.png`; not built.
4. **P0 build** — DDL/dbt ingestion → candidate register → Markdown coverage report, span on every row.
5. **P1** — prose/email extractors; conflicts; steward candidates.
6. **P2** — exporters: SKOS/OWL/SHACL/JSON-LD/Cypher/SQLite/XLSX; loss report; conformance.
7. **P3** — GUI, Alignment Pack, diff, RBAC.
8. **P4** — query pack, packaging.
9. **Scale** — Postgres target, pagination/virtualization.
10. **Security** — SSO/RBAC, bundle encryption/signing, Docker/Helm.
11. **Lineage view** (platform borrow) — screen: source → span → candidate → standing event → export run; our twist is lineage back to `message-id`/`file:line`. Specified; not yet wireframed. *(P2)*
12. **Guided mapping wizard** (platform borrow) — alignment UX with profile matches pre-loaded and evidence on screen; governance unchanged. *(P2/P3)*
13. **Ask the Workbench** (platform AI borrow) — LLM translates natural language to SQL/SPARQL, the deterministic store executes; every answer cited or a GapReport; never free-form chat. *(P4, with the query pack)*
14. **Impact preview** (platform borrow) — extend `diff` to list affected claims, mappings, and exports before a definition change is accepted. *(P3)*
15. **Export-back integrations** (platform-actions borrow) — accepted definitions pushed as PRs to DataHub / OpenMetadata / dbt docs; source systems remain read-only by contract. *(P3)*
16. **Gap register** — see SPEC §12.1. The origin session's three must-build items: Sources (covered), Candidates browser with bulk review (bulk review new), baseline glossary import (new). Live DB introspection is out of scope: the input is files only.
17. **Bulk review** — rendered in `screens/v2/07_bulk_review.png`; not built.

---

*If a later document disagrees with D1–D7, this record wins until the author rules otherwise.*

---

## D9 — Consolidation (2026-11-05, author ruling)

Two parallel workstreams were merged into one canonical set in this folder. **Structure V2 (superseded by D12):** Ledbetter (company) → **Ledbetter Workbench** (platform) → **Ledbetter Collector** + **Ledbetter Studio**. **D12 removes the Collector:** Workbench → Studio (Discover · Model · Govern) + Compiler engine. Closed and superseded: V1 (Studio + Collector with no platform), V3 (the analysis tool itself named Workbench), and the PySide6 GUI preference (superseded by §12's local-web decision). Retired drafts live in `_superseded/`. The *book-workstream* decisions (stance, chapter placement, white-paper scope) live in `C:\UMS_book\ontology\00_ONTOLOGY_CATALOG.md` §5 (D1–D6) and do not conflict with this record.

## D10 — Alternate line

"evidence in, governed types out" (from the earlier draft set) is recorded as an **alternate**, not the tagline. The tagline of record is D12's: *The ontology workbench. Files in. Model out.*

---

## D11 — Domains and scope (2026-11-05, author ruling)

**A domain is a scope claim, not a folder.**

The Studio **proposes** candidate domains and scopes from evidence. A named human **ratifies, renames, merges, splits, or rejects** them. The Studio never auto-assigns a term to a domain.

**Scope is the primitive; domain is one kind of scope.** A definition may be scoped by business domain, legal entity, jurisdiction, product line, channel, process, or population — or a combination. Department names are one dimension, not the only one.

**Workflow — propose, confirm, refine:**

1. **Extract signals deterministically:** org chart/HR data; catalog domain assignments; schema and database names; document ownership (Confluence spaces, SharePoint sites); email participants and distribution lists; ticket projects and components; BI folder ownership; glossary categories; source-system boundaries; regulatory and legal boundaries; process boundaries.
2. **Corroborate.** Require at least two independent signal classes. One table prefix is not a domain. Emit candidate scopes with evidence, boundaries (which sources and terms belong), an owner candidate, and parent/child.
3. **Propose** candidate domains and candidate term-domain memberships. Membership is many-to-many; a term may belong to several domains. No auto-assignment.
4. **Review** in the Studio or CLI: accept, rename, merge, split, reject, defer. On rejection, the Studio offers at most two alternates (next-best signal cluster; "no domain / unscoped"; "create new"), then falls back to free-form user definition. "No domain" is a valid answer.
5. **Record as claims.** A domain is a claim: candidate → corroborated → accepted, with owner, definition, boundaries, version, effective date, and review date. Term-domain membership is also a claim, with a basis and a status.
6. **Use as a filter and a scope, not a partition.** Candidate Explorer filters by domain; Conflict Explorer shows scope; authority policies key on scope; a semantic layer or API must declare a scope for an ambiguous term. Cross-domain conflicts are first-class.
7. **Version and drift.** Domains change with the organization. Re-run signal extraction when the org chart or source ownership changes; version the domain and its boundaries.

**The five-customer case.** Five definitions of "customer" are not five domains. First diagnose the disagreement: same concept with different scope; different concepts conflated by vocabulary; subtype/specialization; temporal supersession; genuine contradiction; synonym; error. If the concept is shared, use a core definition plus scoped profiles. If the referents differ, split the type into distinct types and relate them to a core. Domains are one way to scope; they are not a substitute for diagnosis.

**Forbidden:** a hard-coded closed domain enum; auto-assigning terms to domains; forcing one domain per term; a domain without an owner; using a department name when the real boundary is a legal entity, product line, or jurisdiction.

---

## D12 — File-in only (2026-11-06, author ruling)

**There is no downloader.** The Collector (fetchers for email, Confluence, Jira, databases, chat) is withdrawn from the product. Ledbetter is **file-in only**: the customer supplies a folder or ZIP of exports — DDL, JSON, XML, CSV, TXT, DOCX, MBOX, code, XLSX, glossaries, optional samples — and the Workbench never fetches, connects, schedules, or holds credentials. The only socket in the product is the opt-in local LLM endpoint.

- **Supersedes:** the Collector halves of D1 and D4 and the two-part half of D9. The structure now reads: **Ledbetter → Ledbetter Workbench → Studio (workspace) + Compiler (engine), with three modes: Discover · Model · Govern.** The `lb` CLI is unchanged.
- **The contract got stronger, not weaker:** D4's *"the Collector never sees the analysis; the Studio never sees a credential"* collapses into **nothing in the product is capable of handling a credential** — there is no code path that could leak one.
- **The input contract lives in `DISCOVER.md`** (folder layout, optional manifest, format detection, refusal path, acceptance tests). `PRODUCT_DESCRIPTION.md` v4 carries the product-level statement.
- **Read-only live-DB introspection leaves P1** — it requires a connection, which the contract forbids. The sanctioned substitute is a user-supplied dictionary/stats export (`information_schema` dump, `pg_stats` CSV) feeding the optional profiling layer.
- **Roadmap/licensing consequences:** Collector adapters are struck from the roadmap and from the commercial-tier description; P4 becomes packaging only.
- **Tagline:** *The ontology workbench. Files in. Model out.* D10 is amended accordingly; the two-part tagline is retired.
