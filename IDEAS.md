# Ledbetter Workbench — idea register

Living decision record. Sources include internal design work and two papers:

- **The Identification Gap** — requirement alignment as a decision protocol (SOAM).
- **The Meaning Compiler** — prose compiled into clause-shaped records, canonical IDs,
  ghosts, coverage, and projection to RDF.

Decision tags:

| Tag | Meaning |
|---|---|
| **ADD NOW** | Fits the product, bounded, and improves the current release |
| **ADD LATER** | Real value, but depends on a missing lane or a customer trigger |
| **CONDITIONAL** | Only with a specific engagement or measured need |
| **DO NOT ADD** | Scope creep, overclaim, or wrong product boundary |
| **ALREADY HAVE** | Present; do not rebuild under a new name |

## Product boundary

Ledbetter is a **local-first ontology recovery and governance workbench**. It recovers
types, terms, definitions, relationships, constraints, domains, and alignment proposals
from customer artifacts, with provenance and conflict handling.

It is **not**:

- an instance database or entity-resolution engine,
- a GraphRAG runtime or graph database,
- a product catalog or requirement-admission system,
- a general prose-to-event compiler.

That boundary decides most of the entries below.

---

## ADD NOW

| # | Idea | Source | Why | Smallest test |
|---|---|---|---|---|
| A1 | **Canonical dictionary IDs** — `{lang}.{lemma}.{microgloss}.{pos}.{namespace}`; public and private namespaces | Meaning Compiler; Synapedia | Gives every term sense an address that can be cited, joined, and exported | A term can link to a public entry or mint a private one; ID round-trips |
| A2 | **Term/mention and alias layer across DDL, code, and prose** — one normalized surface record with source, locator, context | Meaning Compiler; SGF alias map | `cust_nm`, `customerName`, and “customer name” should converge as candidates, not as forced merges | Same term from three lanes appears in one alias group |
| A3 | **ProofTrace for term/dictionary matches** — per-slot `SATISFIED / CONTRADICTED / UNKNOWN / NOT_REQUIRED`, policy, alternatives, next action | Identification Gap | Replaces a bare similarity score with a reviewable decision | A rejected match names the failing slot and nearest alternative |
| A4 | **Four absence states** — omitted source ≠ unknown candidate ≠ explicit negative | Identification Gap | Prevents missing source data from being treated as a mismatch, and missing candidate evidence from being treated as a pass | Fixtures for omitted/required/unknown/negative |
| A5 | **Ghost terms + coverage ratio** — seen but unbound terms stay ghosted; every run reports bound / total | Meaning Compiler | Prevents invented definitions and makes incompleteness explicit | A new acronym produces a ghost, not a private sense |
| A6 | **Scoped domains: business unit × function** — `HR@RIDGE`, `Finance@Group`, shared enterprise domains | Current corpus / domain work | One flat domain list collapses deliberately different local definitions | Two BU-scoped HR domains can coexist without a false conflict |
| A7 | **Code-comment and ticket extraction** — Java/C#/SQL comments, Jira summary/description/comments | Current gap; Meaning Compiler | Definitions often live in comments and tickets, not DDL | A ticket sentence becomes a definition claim with a locator |
| A8 | **Source/system namespace** — do not merge same-named classes across databases | Multi-database analysis | `Customer` in two systems may be two concepts | Two `customer` tables remain distinct candidates |
| A9 | **Evidence classes** — source assertion, measured, certification, human adjudication, model proposal, model inference, unknown | Identification Gap | Model proposals must not satisfy a slot that requires a human ruling | A model-proposed definition is visibly lower evidence than a ratified one |
| A10 | **Dictionary-link status** — proposed, reviewed, accepted, rejected, superseded | Meaning Compiler; governance | A link is a claim, not a merge | Reviewing a link changes status without deleting history |

## ADD LATER

| # | Idea | Source | Trigger / dependency |
|---|---|---|---|
| L1 | **SOAM requirement-alignment module** — source requirement vs candidate, policy tiers, ProofTrace/GapReport | Identification Gap | A client RFP/spec/product-matching engagement; separate module, not core ontology build |
| L2 | **SHACL shape generation from a sparse requirement** | Identification Gap | After L1; useful for verification, not ontology recovery |
| L3 | **Instance/entity resolution lane** — records, blocking, keys, adjudication | SGF alias map; Identification Gap | A GraphRAG or master-data engagement; requires instance extraction |
| L4 | **Full clause/Synapse compiler for prose** — verb hub, closed roles, groups, links | Meaning Compiler | A prose-heavy GraphRAG engagement; not needed to build the type map |
| L5 | **Round-trip/rehydration fidelity test** — independent model reconstructs claims from stored records | Meaning Compiler | After a stable claim ledger exists; measures fidelity, not truth |
| L6 | **Private microgloss generation** — deterministic tokens + optional LLM proposal, human review | Meaning Compiler; Synapedia | After A1/A5; needs a private dictionary |
| L7 | **Entity alias map for prose** — SGF-style mention grouping, shared-alias collisions, ambiguity as gap | SGF pipeline | After L3; do not conflate with term aliases |
| L8 | **GraphRAG evaluation harness** — RAG vs graph, citation/faithfulness metrics | Prior strategy | A PoC with a graph consumer |

## CONDITIONAL

| # | Idea | Condition |
|---|---|---|
| C1 | **Graph database/SPARQL endpoint** | Only if a client requires serving queries; exports remain the product |
| C2 | **Instance graph export** | Only when the instance lane exists and a consumer needs nodes/edges |
| C3 | **Construction/industry starter ontology** | Only with an SME-reviewed vertical pack; not generic auto-generation |
| C4 | **SharePoint/Confluence connector** | Only if file-in-only is relaxed by the engagement |

## DO NOT ADD

| # | Idea | Why not |
|---|---|---|
| D1 | **18-slot SOAM schema as the core ontology model** | Ledbetter sources are partial; forcing the schema creates invented slots and gaps |
| D2 | **Mandatory NSM prime decomposition** | A speculative floor; adds authoring cost without a demonstrated customer decision |
| D3 | **Graph database, vector store, or GraphRAG runtime** | Different product; exports and adapters are the boundary |
| D4 | **Bundling the 30 GB Synapedia DB** | Optional read-only external reference, not a dependency |
| D5 | **Automatic alias/entity merging** | Similarity is not identity; ambiguity must be a gap |
| D6 | **Ranking/embedding score as admission** | A nearby candidate is not a satisfied requirement |
| D7 | **Model-minted canonical IDs outside the format** | A namespace that a model can regenerate is not a namespace |
| D8 | **Full prose-to-event compilation as the core pipeline** | Ledbetter recovers the type/term map; event compilation is a separate lane |
| D9 | **Product/SKU catalog matching** | Domain-specific SOAM use case, not ontology workbench functionality |
| D10 | **Claiming “deterministic” means “true”** | Determinism is relative to inputs, extraction, lexicon, and policy |
| D11 | **Requirement-level admission for schema decisions** | A schema change needs human governance, not a policy verdict |

## ALREADY HAVE — do not rebuild

| Capability | Notes |
|---|---|
| Source, locator, exact quote per candidate | Provenance gate and `--strict` |
| Standing ladder | candidate → corroborated → accepted; needs receipt/append-only work |
| Conflict preservation and six rulings | Nothing deleted; scope partitions |
| Declared-loss export report | SKOS/OWL/SHACL/Cypher/SQLite/JSON-LD |
| Identifier-variant matcher | `cust_nm`/`customer_name`, `job_no`/`project_number` |
| Column-purpose semantics | Whole-table LLM proposals |
| SHACL conformance run | Metadata graph; not instance truth |
| Offline RDF/SPARQL checks | rdflib, no triplestore |

## The three questions this settles

**1. Does SOAM belong in Ledbetter?**
Not as the core. Borrow **ProofTrace, absence states, directional policy, evidence classes,
and the symmetry test**. Keep requirement alignment as an optional module (L1) for a
client that actually has requirements and candidates.

**2. Is Ledbetter doing entity matching?**
No. It does **type/term recovery and term-level candidate matching**. It does not resolve
instances across systems, and it does not decide that two records denote one entity.
An instance/entity lane is L3/L7, not a rename of the current product.

**3. Domains per business unit or global?**
Both, as two axes. Model **organizational scope** (enterprise → segment → business unit)
and **functional domain** (HR, Finance, IT, Warehouse, Project Controls). Create scoped
domain instances such as `HR@RIDGE` only when evidence exists; allow shared enterprise
domains and inheritance. Do not create the full cross-product, and do not collapse all
units into one global `HR`.

## Next three

1. **A1/A2/A10** — canonical dictionary IDs, cross-lane alias/mention map, link status.
2. **A3/A4/A5** — ProofTrace, absence states, ghost + coverage in the matcher.
3. **A6/A8** — scoped domains and source/system namespaces before adding more corpora.

The rest waits for a customer trigger or a measured failure.
