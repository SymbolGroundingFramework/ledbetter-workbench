# Changelog

## 0.2.0 — 2026-11-19

The ontology becomes the product: a governed registry, multi-source meaning,
reasoning-tool QA, and interoperable exports.

### Added
- **Ontology registry** (`/ontology`): concepts, predicates, and rules as
  first-class, reviewable, versioned objects. Promote structural inference into
  proposals; accept/reject/deprecate; edits are new versions, never overwrites.
- **Concept detail page** (`/ontology/concept/<id>`): definition, relationships,
  instances, evidence, version history, and a source-mix strength badge.
- **Concept typing**: every concept classified entity / event / role / value.
- **Concept curation**: harvested vs. curated badge; write-definition action.
- **Predicate quality**: named verbs (belongsTo, targetedBy, partOf, worksIn)
  replace the `references` catch-all.
- **Taxonomy** (`/taxonomy`): the is-a hierarchy from prose and code inheritance,
  with transitive closure, cycle detection, and negated is-a as findings.
- **Ontology lint** (`/lint`): automated anti-pattern QA — tautology, undefined,
  univocity, class-vs-instance, is-a overload, orphan, is-a cycle.
- **Synonym-aware matching**: cross-unit, same-domain concept pairs matched on
  structure and domain, not name (Ingredient ↔ Part).
- **External vocabulary anchoring** (`/code-systems`): register a code system,
  load values, anchor a column (industry-neutral).
- **Rule corroboration**: rules stated in prose matched to enforcement in schema
  or code, with shared terms as evidence.
- **Multi-source extraction**: prose mining for definitions/taxonomy/mereology;
  code method-body guards; ticket/email decision and rationale claims.
- **Stored-procedure extraction**: T-SQL and PL-SQL reads/writes and guard rules.
- **Instance layer**: typed instances from CSV with instance edges (the ABox).
- **Export completeness**: SKOS altLabel + broader; OWL/RDFS subClassOf +
  NamedIndividual; SHACL sh:in allowed-values.
- **Workspaces**: a header switcher names the active corpus; Sources is scoped.
- **UMS seam**: descriptor + candidates for the SGF/UMS tabular lane, proven
  through t01–t04 on three OLTP systems.
- **UI/UX**: grouped navigation, semantic status colors, scannable legends,
  welcome page, demo walkthrough, demo-data catalog.

### Fixed
- Phantom review events for nonexistent decision targets.
- Table sticky-header overlap duplicating the first row.
- Decision endpoints now verify the target exists.


## 0.1.2 — 2026-11-11

Analysis at corpus scale, and a published concept layer.

### Added
- **Sharded extraction.** Files are cut into structure-sized units (DDL statement,
  email message, ticket record, code symbol, or line-bounded prose) and packed
  into shards of about 18,000 characters, so one call covers many files. A
  2,000-file corpus no longer costs 2,000 calls, and a shard beyond the declared
  call budget is reported rather than silently skipped.
- **Deterministic candidate pairs.** Abbreviation expansion (`cust_nm` →
  `customer name`), token containment, and same-name/different-definition
  conflict detection run in Python with no model call.
- **Batched adjudication.** The model rules on 18 pairs per call, each with the
  verbatim quote that defines both sides. Cost follows candidate pairs, not
  files. A cluster sweep over term lists (120 terms per call) recovers synonyms
  whose names share no words.
- **Concepts page** (`/concepts`): terms grouped where the evidence says they
  denote one thing, with a preferred label, aliases, files, quotes, and
  non-equivalence links (broader, narrower, overlapping, conflict) kept apart.
- **Response cache** keyed by lane, model, temperature, and prompt: re-running
  over unchanged files replays stored answers instead of paying again.
- Prompts now treat file contents as untrusted data, require a `basis` of
  `explicit` or `inferred`, and forbid turning questions, negations, or plans
  into current facts.
- Removed a narrative paragraph from PRODUCT_DESCRIPTION and an opinionated
  Q&A from APP_CONCEPT; the technical content around them is retained.
- Removed two superseded planning documents, an internal renderer, and their
  screenshots from the repository; no index links to them.
- **Roadmap: `ROADMAP.md`.** Implemented capabilities, 23 candidate
  improvements, a ranked table, four milestones with acceptance criteria, and an
  explicit do-not-do list.
- **White paper: `DOMAIN_ALIGNMENT_WHITEPAPER.md`.** Why strings lie (type versus
  domain), why domain is context rather than a label, the two-layer unit/alignment
  architecture, the case for same-domain cross-unit alignment (and when it is
  busywork), what the implementation does today, and how the interface should
  present both views.
- **Table domain is inferred, not assumed from the folder.** Tables are sent to
  the model with name, comment, keys, and columns, and may return more than one
  domain for a denormalized roll-up. Those inferred domains now gate matching:
  `email_address` in a customer table cannot pair with `email_address` in an
  employee table. Folder scope is the fallback when inference is unavailable.
- **Domain is a boundary.** Terminology is no longer paired across domains:
  `email_address` in HR and in Customer are the same type of attribute, not the
  same property. Blocking, the semantic sweep, conflict detection, and
  cross-unit linking all respect the department boundary; a same-name
  cross-domain pair is a name collision and is not proposed as equivalence.
- **Same-domain cross-unit alignment.** For a conglomerate, every business
  unit's department is its own scope, and links are now classified: the Domains
  page lists each domain with its systems and same-domain match count, and
  `/domains/<name>` shows the per-unit classes side by side. Discovery also
  writes one document per domain to `out/domains/<name>.md`. Cross-domain links
  stay on Systems.
- **Build noise removed.** Spelling variants of one term are no longer proposed
  as equivalences (only a differing definition under one name is), proposals are
  deduplicated by normalized pair rather than raw text, and every table name is
  a concept alias even without a comment. A Deep run on the complex corpus went
  from 132 proposals to 47, with the same 2 real concept clusters and 3 conflicts.
- **Model predicate labels are normalized.** A model answering "belongs to" or
  "has_status" now produces `belongsTo` and `hasStatus`, so one relationship does
  not appear under three spellings.
- **A published API schema, and a stated prompt-injection posture.** The FastAPI
  OpenAPI document is now served at `/openapi.json` with interactive docs at
  `/api/docs` (product docs stay at `/docs`). SECURITY.md now states that corpus
  text is untrusted model input, what mitigates it (verified quotations,
  candidate-only output, no execution), and what remains (a crafted document can
  still bias proposals).
- **Packaging and portability fixed for a clean install.** `owlrl` (required by
  the consistency check) and `pypdf` (PDF ingestion) were imported but not
  declared in `pyproject.toml`; a clean `pip install` could pass tests locally and
  fail elsewhere. Browse tests hardcoded `C:\` and would fail on the Ubuntu CI
  runner; they are platform-aware now. The CI workflow gains an import/CLI smoke
  step, the Windows launcher explains a missing Python or missing dependencies
  instead of failing with a shell error, and a failed export removes its staging
  directory.
- **Exports are atomic; the SQLite projection is complete; standing is honest.**
  A failed export used to leave a partial bundle; now all formats stage into a
  hidden directory and publish only on success. `ontology.db` gains concepts,
  predicates, rules, instances, instance edges, and axioms (previously candidates
  only). Individuals record `observed` vs `inferred` standing, and guardrail
  shapes target the ontology's own class IRIs (they used a second namespace and
  could never constrain the exported individuals). SKOS label collisions are
  declared in the manifest, not silently dropped. New cross-artifact agreement
  tests assert OWL/SKOS/SHACL/Cypher/SQLite/CSV consistency.
- **is-a and instance-of are now distinguished.** The prose extractor treated
  "Mount Everest is a mountain" as subsumption, which would have emitted
  `MountEverest rdfs:subClassOf Mountain` and a SKOS broader link. Strong forms
  ("is a kind of") remain is-a; plain "is a" is is-a only for a common noun. A
  named individual becomes an ABox assertion (`NamedIndividual` typed by its
  class), is listed on the Taxonomy page under "Individuals, not subclasses", and
  is checked by `lb doctor`. The model lane is instructed to keep proper names out
  of taxonomy and to return individuals separately.
- **Self-audit (`lb doctor`) found and fixed five defects nobody pointed at.**
  (1) `POST /workspace` mutated the corpus with no authorization — any anonymous
  request could switch what everyone sees; (2) banner dismissal had the same gap.
  (3) The review pack silently omitted `constraint`, `definition`, and
  `value_set` candidates — 283 of 872 rows on the demo register never reached
  CSV/XLSX, the exact silent-loss failure the project forbids. (4) Concept,
  predicate, and rule decisions were recorded as `subject_kind='candidate'`, so
  the audit trail mislabelled what was decided; the event vocabulary and every
  call site now use the real kind. (5) Re-analysis cleared derived entities while
  leaving review events pointing at them; history is now marked `retired_at`
  instead of silently orphaned. `lb doctor [--fix]` checks these invariants,
  reports retired history, and repairs endpoints only where resolution proves
  them — never invents one.
- **Regression found by the suite and fixed:** resolving endpoints against
  proposed concepts exposed a string comparison in FK cardinality (resolved
  `Customers` vs raw `customer`), which had silently dropped every relationship
  restriction.
- **Wording: a model is required; a key is not.** The README, Quickstart,
  Deployment, Troubleshooting, Capabilities, the app banner, the run page, and the
  CLI all said or implied that a "model key is optional" — which reads as if the
  ontology work were optional. It is not: the model supplies concepts,
  relationships, taxonomy, mereology, and prose rules. OpenRouter needs a key;
  Ollama is local and needs none. Structure-only runs are now labelled as a
  degraded schema profile, "not an ontology".
- **Axioms are a first-class layer, separate from rules.** A new `axiom` registry
  (`/axioms`) holds subsumption, disjointness, cardinality, domain/range, and
  identity proposals with evidence, review, and status. Both model lanes now ask
  for axioms (the schema and the deep mining prompt), and only accepted axioms
  export — as `rdfs:subClassOf`, `owl:disjointWith`, cardinality restrictions, or
  domain/range, and only when both endpoints are declared terms. The Rules page
  states what each rule becomes: axiom, shape, derivation, or human policy.
- **Foundational kinds are ontology, not metadata.** `Entity`, `Event`, `Role`,
  and `Value` are declared classes, pairwise disjoint, and each concept is a
  subclass of its kind, so disjointness has consequences the consistency check
  can see.
- **Evaluation measures both lanes.** `benchmarks/hostile` is paraphrase-heavy
  prose with no DDL: the deterministic lane scores 0.00 across concepts,
  relations, and taxonomy; the model lane scores 1.00/1.00 on concepts and
  taxonomy, with relations fully recalled and noisy precision. The README carries
  both columns.
- **The model's output now reaches the registry.** Two integration gaps closed:
  relations the model proposed (including `isA` and `partOf`) were extracted but
  never promoted, because promotion only read foreign-key inference; and a
  model-proposed concept kind was discarded. The extraction schema now asks for
  taxonomy, mereology, and a kind per concept; promotion carries them in, records
  the kind basis as `model`, and keeps the quotation as evidence.
- **Documented division of labour.** CAPABILITIES states which work is
  deterministic, which is model-assisted, and the three rules that keep the model
  honest (quote required, candidate status, deterministic fallback).
- **Concept promotion now includes prose-defined terms.** The earlier fix made
  the button promote table classes; it still ignored terms the documents define,
  which is why "active customer" was missing from the proposal surface. Promotion
  now also creates concepts from `definition_claim` terms, cleans the label
  (articles, punctuation, sentence-like entries), dedupes case-insensitively, and
  leaves the definition empty where holders disagree rather than picking one.
  The button reports counts (`promoted=N concepts, M predicates, K rules`) instead
  of redirecting silently.
- **Evaluation against hand-curated gold ontologies (`lb evaluate`).**
  `benchmarks/gold/{easy,conglomerate}.json` are written by hand from the corpus
  files; the command reports precision, recall, F1, misses, and extras per
  category. The README now carries the numbers, including the misses:
  `easy` concepts 1.00 / 0.75 (a prose-only term is missed without the model),
  `conglomerate` concepts and relations 1.00 / 1.00, taxonomy proposed 1.00 but
  asserted 0.00 because an endpoint is not a known kind.
- **Foundational kinds with criteria, and a reviewer override.** Entity, event,
  role, and value each have a stated criterion; the analysis records its basis as
  `label heuristic`, a reviewer's choice records `reviewer` plus a review event,
  and the concept page shows and edits both.
- **Competency questions answered by query.** The question's terms resolve to
  concepts, a real query runs over the graph, and the query text and row count
  are stored. An unresolvable question is a gap that names the missing terms.
- **OWL 2 RL claim, transitivity, and evidenced inverses.** Cardinality moved to
  unqualified `maxCardinality`/`minCardinality` so the module stays in the
  profile; the claim is written only when a construct-level check passes.
  Parthood predicates are `owl:TransitiveProperty`; `owl:inverseOf` appears only
  where both directions are evidenced.
- **OWL axioms now resolve to declared terms — five defects fixed in one pass.**
  A careful audit of both modules found: `owl:hasKey` attached to snake_case
  table names that were never classes; domain/range built from prose names
  (`contractor`, `Order_Line`); governed predicates asserted **between classes**
  (OWL punning) instead of only via domain/range; individuals typed with
  undeclared classes (`customer` rather than `Customers`); and cardinality
  restrictions pointing at a property the module no longer declared. Every name
  now resolves case-, underscore-, and plural-insensitively, a class is declared
  from the observation when a CSV-only corpus has no DDL, and identity survives
  in the accepted module (24 `owl:hasKey`, key columns exported with their
  class). A new invariant test states the rule once: every IRI an axiom uses must
  be a term the module declares.
- **Fixed: spreadsheet formula injection.** A corpus definition beginning with
  `=` was written as a **live formula** in `review.xlsx` (`data_type='f'`) and
  verbatim in `review.csv`; opening either in Excel would execute it. Every
  spreadsheet cell is now neutralized with a leading apostrophe, proven by a test
  that inspects cell types.
- **Fixed: exports were not reproducible.** Two exports of an unchanged register
  differed: model artifacts embedded the run timestamp, and N-Triples line order
  came from rdflib's serializer. Model metadata no longer carries run time (the
  bundle description does), blank nodes are canonicalized, and N-Triples
  statements are sorted. `graph.nt`, OWL, SKOS, SHACL, and Cypher are now
  byte-identical across runs.
- **Corpus switching is honest now.** The header selector defaults to **All
  corpora** instead of silently hiding most files, lists each corpus with its
  company name and source count, and — when one is chosen — shows a Sources
  banner stating that only this page is filtered. `All corpora` restores the full
  list.
- **Demo sets can be re-analysed from the page.** `/demo-data` cards gained
  **Analyze fresh** (clears the register, then runs analysis on that corpus) and
  **Show its sources**, so switching companies no longer means editing settings
  and remembering to start clean.
- **Documentation accuracy pass.** Audited every current doc for commands, flags,
  routes, file paths, versions, and feature coverage. Fixed: the README's
  capability table was missing the knowledge graph, benchmark, model setup,
  lint/consistency, and workspaces; the first-run block in README and DEPLOYMENT
  silently used the cloud model (a first run must be deterministic — it now
  finishes in about ten seconds with no cost); QUICKSTART, DEPLOYMENT, and
  KNOWLEDGE_GRAPH now include `lb instances`, which is what makes the graph real;
  CAPABILITIES documents promotion, the benchmark, decision panels, the knowledge
  graph, and the loss report.
- **`lb instances` added.** Populating and linking the ABox was UI-only, so the
  documented knowledge-graph flow could not be reproduced from a terminal. The
  command populates individuals from CSV samples, links them by resolvable ids,
  and reports counts.
- **Onboarding: a real quick start.** `QUICKSTART.md` (indexed at
  `/docs/quickstart`) covers prerequisites, a virtual environment on Windows and
  POSIX, the exact pip commands, a table naming every runtime dependency and what
  it is for, a no-cost deterministic first run, opening the UI, and turning on
  the semantic layer. The README gained a prerequisites line, a venv install and
  a link to it.
- **Fixed: `lb --version` reported 0.1.1** while the project was 0.2.0, because
  the version was hard-coded in `__init__.py`. It is now read from package
  metadata with a source-tree fallback, and a test fails if it drifts from
  `pyproject.toml`.
- **The knowledge graph now includes the graph, not just its nodes.** OWL gained
  one object-property triple per observed instance edge; `graph.cypher` gained
  `MERGE` statements for every individual plus one relationship per edge (with an
  `lb_id` uniqueness constraint); the query graph can traverse instance
  relationships. Fixed: instance edges referenced ids that were never
  materialized (7 of 2,912 were valid), edges accumulated across runs, and
  `instances()` silently capped exports at 500 rows. Edges are now rebuilt from
  populated rows only, so they cannot dangle.
- **Demo fixtures made coherent.** `order_sample.csv` referenced customer ids
  1009+ against ids 1–200, and inventory referenced products and warehouses that
  were never sampled. Orders now point at real customers, and
  `product_sample.csv` / `warehouse_sample.csv` were added: the demo register now
  exports 795 individuals and 600 instance edges.
- **Fixed: candidate SHACL shapes shared one path per table.** Every column
  constraint used the same `table_value` path, so two columns of one table
  produced contradictory datatype constraints on that path, and an enum shape
  could not be enforced. Each column now constrains its own property
  (`prop_<Table.column>`), resolved case-insensitively so `estimate_lines` and
  the candidate label `EstimateLines` reconcile. Verified by meta-validation:
  257 property shapes, none without an `sh:path`, 195 candidate warnings, and a
  value outside an enum is rejected with a readable message while an allowed
  value conforms.
- **OWL depth: cardinality and identity axioms.** Relationship restrictions are
  derived from what the DDL actually states — every foreign key gives
  `owl:maxQualifiedCardinality 1`, and `NOT NULL` adds
  `owl:minQualifiedCardinality 1`. Every column is
  `owl:FunctionalProperty`; primary keys and `UNIQUE` columns are
  `owl:InverseFunctionalProperty`. On the demo register that is 297 functional
  properties, 28 identity properties, 26 `owl:hasKey` assertions, and 3
  cardinality restrictions, all parseable and consistent under closure.
- **`lb benchmark` runs the semantic benchmark.** The fixture existed but no
  command exposed it. It now runs six cases (conflict pair detection, identifier
  variants, abstention on a file with no definitions, instruction text staying
  data, and quote grounding) and exits 1 on a failure. The benchmark uses its own
  store, never the caller's.
- **Bulk decisions cover all three kinds.** The Ontology page gained checkbox
  selection and Accept/Reject for proposed concepts, predicates, and rules, using
  HTML5 form association rather than nested forms.
- **Backlog published.** `BACKLOG.md` records what was fixed, what is open
  (credibility, product, polish), and what "done" would mean — ordered by what
  would change a decision to rely on the workbench.
- **Returning-reviewer journey test.** Decisions survive a restart and a
  re-analysis; a deprecated concept reaches the export as a history note.
- **CI now runs windows-latest and ubuntu-latest**, so the Linux result is
  observed rather than assumed.
- **Fixed: concepts were never promoted.** A fresh analysis produced predicates
  and rules but no concepts, so the Ontology page's central table stayed empty and
  the button labelled "Promote inferred candidates" silently skipped them. Found
  by the new happy-path journey test. `promote_concepts` now creates concepts from
  class candidates, carrying a definition the register already holds, and the CLI
  gained `lb promote` so it can produce what the UI can.
- **Definitions stated as "A customer is a party that buys…" are now captured.**
  The deterministic prose parser only knew "X means Y", "X: Y", and heading
  forms; the most common definition sentence in real prose needed the model.
  Taxonomy claims ("is a kind of") and negations ("is not") are still excluded.
- **Store sets a 30-second busy timeout.** A background analysis writing while a
  reviewer decides used SQLite's 5-second default, which would surface as a 500.
- **Testing documented and widened.** `TESTING.md` states what each layer proves
  and what is deliberately not tested. New suites: the happy-path journey, edge
  cases (odd names, duplicates, malformed files, composite keys, idempotent
  re-runs), security edges (zip-slip, escaped definitions, busy timeout), the CLI
  command by command, and the registry lifecycle. Coverage reports 87%.
- **Logical consistency checking, and identity criteria.** The OWL export now
  states `owl:hasKey` from each declared primary key — the identity criterion,
  not a display convention — and `/lint` reports classes that are subclasses of a
  class they are disjoint with (computed over the subclass closure), plus
  individuals OWL-RL forces into two disjoint classes. The lint page now says
  plainly which check is logical and which are heuristics.
- **Fixed: OWL `subClassOf` emitted dangling IRIs.** A prose link named
  `manager`/`employee`, so the axiom pointed at lowercase non-classes and no
  reasoner could connect the hierarchy. Parents now resolve to declared classes.
- **Documentation states the formal status.** CAPABILITIES gains "What this is,
  formally": what the export states, what is checked logically versus by
  pattern, and what is explicitly not claimed (no DL profile, no upper-ontology
  commitment, no gold-standard evaluation).
- **Fixed: an unknown competency-question id returned 500.** A stale link on the
  methodology page crashed the check endpoint; it is now a 404.
- **Fixed: the workspace switcher accepted any name.** A stale bookmark could
  point the app at a corpus that does not exist, leaving Sources empty with no
  explanation. Unknown names are now ignored; a valid switch still works.
- **Fixed: the connection test could hang for a minute and a half.** It now runs
  with a 15-second bound and no retries, so a dead endpoint reports failure
  instead of appearing frozen.
- **Fixed: a stray decorator registered the welcome page as a POST route.** It
  also accepted `POST /settings/test-llm` into the welcome handler.
- **Relationships is now a review queue, not a read-only table.** Status filters
  (proposed / accepted / rejected), per-row Accept/Reject, multi-select with
  "Accept selected"/"Reject selected", and a running selection count. One bulk
  request writes one review event per item and skips stale ids rather than
  inventing decisions.
- **A concept can be decided where you read it.** The detail page gained
  Accept / Reject / Deprecate, next to the definition, instead of forcing a trip
  back to the list.
- **Run analysis says which model will run.** At the point of action: "This run
  will use openrouter · model", or "structural only" with a link to configure,
  rather than leaving the user to infer it from a banner.
- **Fixed: every concept page returned 500.** The route read acceptance
  provenance from the store after closing it; the new page test caught it.
- **Model setup you can verify.** The settings page gained an **Analysis model**
  panel: effective provider, model, where the key came from, why it is
  configured or not, and a **Test connection** button that makes one small call
  and reports the latency. `lb model status` and `lb model test` give the CLI
  the same answer. A banner in the shell states when the semantic layer is off
  and links to the fix (dismissible).
- **Fixed: the Ontology page could not mine with a model.** "Mine rules &
  relationships" built an enabled option with no provider and no key. It now uses
  the configured analysis options and redirects with a clear notice when there
  is none.
- **Fixed: `lb start` ignored `--db`.** The packaged entry point always opened
  the demo workspace, so `lb --db store.db start` served a different database.
  It now serves the requested store (and never seeds it).
- **Consistent default.** An unset toggle now means "use the model when a key
  resolves", so the UI and the CLI agree; an explicit off is respected, and no
  key means a deterministic run instead of a call that cannot work.
- **Docs brought fully current.** `DEPLOYMENT.md` and `DISCOVER.md` were the last
  two marked "needs review": both documented CLI flags that do not exist
  (`lb init --db` in the wrong position, `ingest --manifest`, `discover
  --profile`, `report --audience`) and described the product as design-era three
  modes. Both are rewritten against the shipped binary: correct global-flag
  order, the model as the default analysis with `--no-llm` for air-gapped runs,
  the frozen-build metadata requirement, accurate format coverage, and honest
  limits. The docs index now has no "needs review" entries.
- **Metadata vocabularies.** Every semantic model (SKOS scheme, OWL ontology,
  RDFS model, SHACL shapes) now states Dublin Core metadata: `dcterms:title`,
  `description`, `created`, `modified`, `publisher`, `license`, and
  `dcterms:conformsTo` naming the standard it claims. The bundle also gains
  `dataset.ttl`: a `dcat:Dataset` / `void:Dataset` describing what was exported
  (`void:classes`, `void:properties`, `void:triples`), with a
  `dcat:Distribution` per artifact and its media type.
- **SKOS now follows the standard's semantics.** Only genuine roots are
  `skos:topConceptOf` (previously every concept was marked top, which makes a
  hierarchy meaningless); the hierarchy is stated as `skos:broader` and
  `skos:narrower`; accepted cross-vocabulary decisions become `skos:exactMatch`
  in both directions; each domain becomes a `skos:Collection` with
  `skos:member`; superseded concepts carry a `skos:historyNote` and are never
  top concepts; governed concepts export even when no candidate class exists;
  provenance (`lb:evidenceQuote`, `lb:evidenceSelector`) travels with the concept.
- **RDFS is now a real RDFS model.** The projection gained `rdfs:subClassOf`
  (its defining axiom, previously absent), governed concepts and predicates
  (previously only raw candidate classes), `rdfs:domain`/`rdfs:range` on object
  properties, and `rdfs:isDefinedBy` pointing at the model that defines each term.
- **Taxonomy extraction no longer asserts nonsense.** Prose extraction rejected
  copular sentences and identifiers (`Customer is a cust_id`, "X is a fictional
  company"), and code inheritance no longer treats the first field after
  `class Customer:` as a parent class. A link is asserted only when both ends are
  kinds the register knows; the rest appear as **unresolved** on `/taxonomy`.
- **Hierarchy endpoints resolve case-insensitively.** A sentence says "manager";
  the concept is `Manager`. RDFS and OWL now map link endpoints to declared
  classes instead of dropping the axiom on an IRI mismatch.
- **SHACL: enforced and candidate shapes, kept apart.** The export now carries
  `sh:message` and `sh:severity` on every shape, `sh:datatype` per column,
  `sh:class` and `sh:nodeKind` for predicate ranges, `sh:minInclusive`/
  `sh:maxInclusive` from CHECK expressions, and `sh:in` from enums. Constraints
  derived from schema evidence are marked `sh:Warning` with a message saying they
  are not yet enforced; enforced shapes come from the same compiler that
  `guardrails.validate` uses, so the exported contract cannot drift from the
  enforced one. Temporal rules now compile to `sh:lessThan` instead of being
  declared inexpressible.
- **Fixed: `sh:in` was not a valid SHACL list.** It emitted one triple per value;
  a conforming validator rejects that. Shapes are now RDF lists and pass
  `pyshacl` SHACL-SHACL meta-validation.
- **Fixed: the frozen build could not validate shapes.** `pyshacl` imports
  `owlrl`, which reads its own distribution metadata; PyInstaller was not
  bundling it, so `/guardrails` and `lb validate` failed in `lb.exe`. The build
  script now copies metadata for `owlrl`, `pyshacl`, and `rdflib`.
- **OWL axioms, not just structure.** The OWL export now states what a reasoner
  can use: `owl:equivalentClass` for accepted same-concept decisions,
  `owl:disjointWith` for negated is-a and exclusivity rules, `owl:FunctionalProperty`
  where a rule declares a predicate single-valued, `owl:DeprecatedClass` and
  `owl:deprecated` for superseded concepts and predicates, `rdfs:comment` beside
  every definition, and `owl:versionIRI`. Governed concepts now export as classes
  with their definitions and aliases (previously only raw candidate classes did).
  Axioms that cannot be stated because an endpoint is not a class are declared in
  the loss report, never dropped silently.
- **Methodology page (`/methodology`).** The Ontology 101 process, made
  visible: scope, competency questions, terminology, hierarchy, properties,
  constraints, population — each with its count and status (empty/started/
  established), so the user sees where the ontology stands and what to do next.
- **Competency questions as first-class.** Author questions in natural language
  (the way domain experts actually state scope), then check coverage: the
  question's terms are matched against the ontology's vocabulary, and missing
  terms tell you exactly which concepts to model next.
- **Concept typing.** Every concept is classified by ontological kind — entity,
  event, role, or value — the first question an ontology expert asks. Shown as a
  badge on the ontology page.
- **Rule corroboration.** Rules are matched across sources: a rule stated in
  prose AND enforced in schema or code is corroborated, with the shared terms as
  evidence. Corroboration is found by shared subject + key terms, not phrasing.
- **Export content completeness.** The semantic exports now carry the layers we
  built, not just the formats: SKOS gains `altLabel` (aliases/synonyms) and
  `broader` (the is-a hierarchy); OWL/RDFS gain `subClassOf` (taxonomy) and
  `NamedIndividual` (instances, the ABox); SHACL gains `sh:in` allowed-values
  shapes from accepted rules. Reasoning tools can now use the hierarchy, and the
  scoreboard (instances) exports.
- **Closing the table-dump gap (P1–P5).** Prose is now a first-class meaning
  source: the LLM prose miner extracts definitions, is-a (taxonomy), and part-of
  (mereology) from narrative docs, emails, and tickets, not just rules and
  predicates. Code method bodies yield business-logic guards as conditional rule
  candidates (the proc pattern applied to Java/C#/Python). Tickets and emails
  yield decision and rationale claims. And the concept detail page shows the
  source mix per concept — "strong evidence" when backed by schema + prose + code,
  "thin" when backed by a table name alone — so multi-source meaning is visible.
- **Ontology lint (`/lint`).** The automated anti-pattern QA the field calls
  mandatory: tautological definitions, undefined accepted concepts, univocity
  (duplicate preferred terms), class-vs-instance confusion, is-a overloading, and
  orphan concepts — each with severity and evidence. It never auto-fixes; it names
  the problem for a reviewer.
- **Taxonomy (`/taxonomy`).** The is-a hierarchy as its own layer, distinct from
  other relationships: from prose ("X is a kind of Y") and code inheritance, with
  negated is-a ("X is not a Y") surfaced as a finding, not a link.
- **Workspaces: which corpus am I looking at.** The register no longer leaves the
  user guessing. A workspace switcher in the header names the active corpus with
  its source count, and the Sources page is scoped to it. A workspace is one
  ingested corpus; a conglomerate is one workspace containing many business units
  (a different level, handled by the org tree). Derived from the source URI, so
  existing registers need no migration.
- **Stored-procedure extraction (P4-1).** T-SQL (`CREATE PROC`) and PL-SQL
  (`CREATE OR REPLACE PROCEDURE/FUNCTION`) now surface as evidence-backed
  candidates: reads/writes become proc lineage (`usp_SettleInvoice → invoice,
  payment`), and guard statements (`IF … THROW/RAISE`) become conditional rule
  candidates with the error text. Previously a procedure was silently ignored.
- **UI/UX polish.** Ontology action buttons grouped with correct semantics
  (green forward action, no alarming red); Concepts table shows Source; status
  badges carry semantic colors; the match-review lede is a scannable legend.
- **P3-2 / P3-3: full UMS round-trips.** Descriptors for inventory and estimating
  now pass the real SGF/UMS lane end to end (t01→t04, 7/7 guards on every table),
  joining ordering. CSV column order follows the loader contract
  (grain→participants→attributes); undeclared `*_id` references become entity
  participants when resolvable within the descriptor. The four prose-lane fixtures
  ingest cleanly through the UMS prose stage 02 (frozen, hash-verified, spans
  exact). The full prose LLM orchestration is UMS-side.
- **P2-3 predicate/rule versioning.** Renaming a predicate or restating a rule
  creates a new version linked to the old (deprecated), matching concepts.
- **P2-4 cardinality → SHACL.** "exactly one" compiles to minCount+maxCount,
  "at least one" to minCount. Temporal rules are honestly marked not expressible.
- **P2-5 RDFS derived facts.** Domain/range inferences surface on `/query`,
  labeled derived, never stored.
- **UI/UX: demo walkthrough + welcome trail.** `/demo` is a 5-minute script across
  all company shapes and the UMS handshake; the Welcome page has a numbered
  first-ten-minutes trail; `/demo-data` catalogs the corpora.
- **UMS round-trip proven (P3-1).** A descriptor the workbench emitted for the
  ordering OLTP system passes the real SGF/UMS lane end to end on a fresh
  substrate: `t01` descriptor valid, `t02` 4 tables frozen (14,519 rows, FK
  clean), `t03` mapped to 15,719 hub + 37,317 spoke candidates with no fabricated
  lemma and the ledger untouched, `t04` all 7 guards PASS on all 4 tables.
  Column order follows the CSV header; FKs to event tables become
  AGENT→synapse, FKs to entities keep their theme, measures become
  ATTRIBUTE→literal on event tables only. (t05/t06 are the UMS pipeline's own
  unfinished materialize/demo steps, not the seam.)
- **Live LLM validation of prose mining (P2-1).** A real OpenRouter run against
  `business_rules.md` produced 5 correct predicates (`Customer places Order`,
  `Employee reportsTo Manager`, `Invoice isSettledBy Payment`, `Order contains
  Order Line`, `Shipment isRoutedThrough Warehouse`) and 11 correctly-typed rules
  (cardinality, conditional, derivation, exclusivity, temporal, invariant), with
  zero unverifiable quotes. The semantic layer works against a live model, not
  just a stub.
- **Instance edges (P2-2).** `link_instances` links individuals whose CSV rows
  reference each other (order → customer) into `instance_edge`, with evidence and
  idempotent re-runs; dangling references are skipped. `/instances` shows the edges.
- **Nested conglomerate corpus (replaces flat Vantora for the tree case).**
  `demo_corpus/conglomerate/` is a proper hierarchy with fictitious names:
  Helvica Group (parent) → Meridian Foods and Torchlight Logistics (children) →
  Cressida Dairy (a grandchild under Meridian). Same domains repeat across levels
  with divergent vocabularies (`ingredient` vs `part`), real constraints, and a
  shared group-rules document. Verified: org relationships classify correctly
  (parent/child/sibling/cousin), and 33 cross-unit links align the units.
- **UMS seam (`ums.py`).** The workbench can plug into the SGF/UMS architecture
  without depending on it. `describe_source`/`write_descriptor` emit a YAML
  descriptor matching the tabular-lane contract (source/connection/snapshot/
  tables with grain, participants with the fifteen legal roles, human-stated
  predicate, entity_class from the declared five); `write_candidates` emits
  instances as UMS-style JSONL candidates. With UMS, the existing loader consumes
  the files; without it, they are plain exports. No credentials, ever.
- **OLTP fixtures at scale.** `scripts/gen_oltp_fixtures.py` generates three
  deterministic, referentially-integral systems — ordering, inventory,
  cost-estimation — ~24.8k rows across 11 CSVs, with matching DDL schemas and 66
  deliberate rule violations for guardrails to catch.
- **Prose-lane fixtures.** `demo_corpus/prose_lane/` adds documents written to
  exercise meaning extraction: definitions, named relationships, cardinality
  rules, attribution/denial/tense, and quantities/scopes.
- **Welcome page.** A first-run splash at `/welcome` (top of the Start menu) that
  says what the workbench is, the pain it removes, the harvest/prove/govern flow,
  what you get, and what it is not — so a new user does not have to guess.
- **Query and reasoning surface (M-F).** `/query` answers SPARQL over the
  governed registry and instances (read-only; update operations rejected), with
  sample queries and a competency-question panel that reports whether the
  ontology answers what it should. Namespace prefixes are bound automatically.
- **Vocabulary import (M-E).** A curated schema.org slice (Person, Organization,
  Customer, Order, Invoice, Payment, Product, Employee, PostalAddress) loads as a
  read-only reference layer at `/vocabulary`. Crosswalk proposals map harvested
  classes to standard types (`Customer → schema:Customer` exactMatch,
  `Supplier → schema:Organization` closeMatch) for review — the "pick" bootstrap,
  never a merge.
- **Instance layer (M-D).** The ontology now holds individuals, not just types.
  `instances.py` reads CSV sample/export sources into typed instances
  (`instance`, `instance_edge`), labelled observed-never-definition, idempotent.
  `/instances` browses them by concept with counts.
- **Guardrail validation (M-C).** Accepted rules compile to SHACL shapes
  (allowed-values → `sh:in`, required → `sh:minCount`), and pyshacl validates the
  instance graph against them. `/guardrails` reports each rule as conforms,
  violated, or not expressible, with results recorded in `conformance_result`.
  This is the enforce half: the ontology disposes, not just describes.
- **LLM mining of rules and predicates from prose (M-B).** `mine.py` reads
  documents, notes, emails, and tickets and proposes named relationships
  (subject → predicate → object) and business rules (cardinality, conditional,
  derivation, temporal, exclusivity, invariant). Every proposal must carry a
  verbatim quote, verified against the source; unverifiable items are dropped.
  Proposals land in the ontology registry as `proposed` and enter the same review
  flow as structural ones. A "Mine rules & relationships" action is on `/ontology`.
- **Ontology registry (M-A).** Concepts, predicates, and rules are now
  first-class, stored, reviewable objects — the center of the product, not a
  byproduct of matching. `/ontology` shows proposed and accepted items;
  `/ontology/promote` turns structural inference into stored proposals; accept /
  reject / deprecate write review events; editing a concept creates a new version
  linked to the old (never an overwrite).
- **Sample data now feeds the semantic layer.** Added
  `documents/business_rules.md` (11 rule statements and 5 named relationships in
  prose, for the LLM to mine), named relationships and rules in the CRM notes,
  and richer CHECK constraints in two multi-unit operations schemas. The result
  is a real cross-unit rule conflict the analysis surfaces: `status` means
  `planned/boring/lined/complete` in Boreworks tunneling but
  `quoted/scheduled/delivered/invoiced/closed` in Haulworks hauling.
- **Relationships and Rules screens, in two layers.** A foreign key is not an
  ontology relationship, and a CHECK is not a business rule — so the workbench
  keeps the layers apart. `/relationships` shows inferred named predicates
  (`employee → worksIn → department`) as review candidates, each citing its FK
  evidence, with the structural FKs listed separately below. `/rules` shows
  candidate business-rule statements ("every order must have a customer") with
  the CHECK/enum/NOT NULL fragments they rest on. Both surface conflicts (same
  column, different allowed values) and gaps (a status column with no rule).
- **Table header overlap fixed.** A `position:sticky` table header overlapped and
  duplicated the first data row on every table page (Sources, Candidates, etc.).
  Removed the sticky positioning; headers now render correctly above the data.
- **Source file viewer.** Textual sources (md, sql, csv, json, code, etc.) open
  in a read-only preview at `/sources/<id>/view`; binary types say so honestly.
- **Per-file content summary.** The Sources table shows table and candidate
  counts per file, so you can see what each file contributed.
- **Domain "What it holds".** The Domains table lists each domain's tables inline.
- **Colored filter buttons.** The green/yellow/red SHOW filters on Match review
  are now filled with their color.
- **State-aware accept.** "Accept all green" shows the pending-green count and
  becomes a disabled "No pending green to accept" once they are decided.
- **Interface restructure.** The 31-item flat menu is now six labeled groups
  (Start, Understand, Compare, Review, Evidence, Output) with a scrollable
  single-column sidebar. Buttons are color-coded by action (green accept, red
  reject, compact in rows). Tables have sticky headers and zebra striping.
  Mojibake in the footer fixed. Verified with rendered screenshots across pages
  and themes.
- **Decisions return you to where you were.** Accept/Reject on Match review keeps
  its filter context by returning to `/matches`; other decision pages keep their
  defaults. Destinations are restricted to local paths.
- **Match review filters and global search.** Filter by colour (with counts),
  substring, kind, and status; the header now carries a search box to `/search`
  from every page. Empty filter results say so and offer a clear action.
- **Automatic match triage with traffic lights.** Every proposed match is scored
  automatically as green, yellow, or red, with a written reason (confidence,
  coverage, definition agreement, conditions, or a reviewer decision). `/matches`
  shows all proposals in one table; green pending items can be accepted in one
  action, recorded as `auto:triage`.
- **Clearer navigation.** Task-oriented labels (Match review, Compare units,
  Compare tables, Review term matches, Automation & trust, Concept glossary,
  Data movement, Evidence trail) and a Start-here panel on the home page with the
  traffic-light legend.
- **Rollup proposals.** When several child units share a class name in one
  domain, `/rollups` proposes a group-level concept at the common parent.
  Accepting creates that class in the parent's scope and records the children it
  summarizes; the children are untouched. Rejected or unproposed, nothing is
  created.
- **Concept-level release diff.** A release manifest now carries the class and
  link inventory, so comparing two releases reports classes added or removed,
  links added or removed, and review-status changes — not only counts.
- **OpenAPI and Avro contracts.** `components.schemas` and Avro `record`
  fields become classes and properties (`.avsc` is a catalog), with descriptions
  carried as definitions. Unrelated JSON is rejected with a specific gap rather
  than silently ignored.
- **DOCX and PDF text.** DOCX is read from `word/document.xml` with no new
  dependency; PDF uses pypdf, and a scan with no text layer is a named gap, never
  a guess. The prose parser also accepts the glossary form `Term: definition`.
  Protobuf `message` declarations are now classes in the code extractor.
- **Published releases.** `/releases` publishes a frozen snapshot under
  `dist/releases/<timestamp>/`: exports, domain bundles, and a manifest with
  counts and SHA-256 hashes. The page lists releases and diffs the latest two in
  register terms (counts, domains added or removed).
- **Relationship-aware comparison.** Table suggestions carry the org
  relationship (parent/child/sibling/cousin) into the adjudication prompt and the
  table-alignment page; same-domain links are ordered parent/child first, then
  siblings, then cousins. The model is asked to judge under that relationship,
  not as generic peers.
- **Org chart.** Business units now have an optional parent relationship
  (`org_unit`), with cycle rejection, a tree view at `/org`, and a set-parent
  action. Same-domain links are labelled by org relationship (parent, child,
  sibling, cousin, unrelated) so a parent standard and a local implementation
  are not read as peers. The chart is an overlay; scope still comes from the
  artifacts, and analysis never wipes it.
- **Provisional rejection tier.** A table match claimed as `same_entity` with
  under 40% column coverage is provisionally rejected with a review event, not
  queued. The dry run reports how many would be rejected.
- **Ranked review queue.** Human work is ordered by uncertainty × consequence
  (conflicts weigh more), with inline accept/reject on `/reconciliation`.
- **Escalations stay human.** Same-domain proposals whose bounded contexts
  differ are excluded from policy eligibility and listed as escalations. Domain
  bundles now mark table mappings with `reviewStatus`, `provisional`, `policy`,
  and `policyDecision`, so provisional output cannot be mistaken for reviewed.
- **The audit can demote the policy.** Agreement is measured per policy version;
  below the promised precision the policy is marked demoted, refuses to apply,
  and `enforce` reopens every provisional decision. Audit samples scale with the
  provisional population and are ordered most-uncertain first.
- **Provisional policy decisions.** When calibration clears the target, the
  policy can apply decisions as `provisional`: excluded from concept merging,
  attributed to `policy:gated-v1`, auditable, and revocable in one action.
  Human decisions clear the provisional flag while preserving the policy outcome
  for the agreement metric.
- **Calibration, pattern review, and a policy dry run.** `/calibration` measures
  agreement by confidence bin and per relation, and previews what a gated policy
  could decide at a target precision. `/reconciliation` can preview and then
  accept or reject a filtered set in one action, recorded as `bulk:pattern`.
  The policy does not act; it only reports eligibility.
- **Edge hardening.** Empty corpora run through ingest, discovery, and export
  without crashing and produce no empty bundles; search tolerates wildcards,
  punctuation, and injection-shaped queries; a manifest `context:` overrides the
  folder name.
- **Bounded contexts.** A source can carry a `context:` from its manifest or a
  `contexts/<name>/` folder. Context flows to candidates, is kept in candidate
  identity, and gates matching: the same label in two contexts of one domain is
  a `conditional` candidate, never an equivalence. Domain pages show the context
  of each class.
- **Domain matrix on Cross-unit alignment.** Domains down, business units across,
  class counts in the cells, and same-domain match counts per row. A blank cell
  says the unit has no class in that domain, not that the domain is absent.
- **Scope-aware search.** `/search` queries candidates, definitions, sources,
  reconciliation proposals, and table alignments in one place, with business-unit
  and domain filters. It is the navigation answer for a register with dozens of
  pages.
- **Per-domain ontology bundles.** Export writes `dist/domains/<domain>/`
  with `concepts.json`, a SKOS Turtle graph (classes, definitions, same-domain
  alignments, review status), and a README. A domain is a portable deliverable,
  not only a page; proposals stay labelled as proposals. Inferred domains from
  `domains/<name>/` paths feed the bundles, and duplicate spellings collapse to
  one directory.
- **Conditional mappings at the term level.** `conditional` is now a first-class
  relation: the adjudicator returns it with the conditions that make it true, the
  proposal stores them, and the Concepts page shows a conditional link rather
  than merging. The reconciliation list shows conditions inline.
- **Purpose-specific mappings.** Table proposals carry a purpose; the judge is
  told the purpose, and the same pair under a different purpose is a separate
  proposal rather than an overwrite. `/table-alignment` filters by purpose, and
  proposals show their conditions and purpose in the list, not only the
  drill-down.
- **Multi-domain tables match on overlap.** A table inferred as Customer *and*
  Supplier can match either domain; two tables with no domain in common still
  never pair. Terms carry a domain set, blocking and the semantic sweep gate on
  intersection, and table retrieval accepts same-domain or intersecting-domain
  candidates.
- **Column-level lineage.** `INSERT … SELECT` and `CREATE TABLE … AS SELECT`
  now yield column-to-column edges (alias-resolved), stored in
  `data_lineage_column`, shown on `/lineage`, and exported as PROV activities
  (`prov:used` source column, `prov:generated` target column). Expressions and
  functions are skipped rather than guessed.
- **Pair drill-down for table alignment.** Conditions and differences are stored
  with the proposal, and `/table-alignment/<id>` shows both summaries, the
  column-by-column correspondence, conditions, differences, the decision
  buttons, and the review history. Proposals link to it from the list.
- **Table alignment proposals.** Shortlisted table pairs are adjudicated by the
  model with both summaries and the column correspondence in hand, returning a
  relationship, confidence, rationale, and conditions. Proposals appear on
  `/table-alignment` with Accept / Reject / Distinct / Unresolved, decisions are
  review events, and a re-run never overwrites a decision.
- **Table alignment engine (first half).** Deterministic table summaries (unit,
  domain, key, comment, columns), hybrid retrieval over four channels (name
  tokens, BM25 over columns, character n-grams, exact column overlap) fused by
  reciprocal rank, and an explicit column-set comparison. New
  `/table-alignment` page proposes same-domain pairs with matched columns,
  coverage, and gaps. No model calls; no merges.
- **One provenance graph for inference and data movement.** SQL and ETL
  transfers are now PROV activities (`prov:used` source table, `prov:generated`
  target table, associated with the declaring tool), alongside claims, reviews,
  revisions, and decisions. New `/provenance` page traces a term through both
  histories and links to `provenance.ttl`.
- **Cross-unit alignment is decidable.** Same-domain links now carry a status and
  Accept / Reject / Distinct / Unresolved actions on the domain page; each
  decision writes a review event, so alignment produces decisions rather than
  read-only proposals.
- **Charter:** `CHARTER.md` states the product, architecture invariants, UX
  principles, quality gates, and the M1–M6 plan.
- **Code is parsed by shape, not by language.** Java and C# were examples, not the
  set: one generic extractor now reads type declarations, fields/properties, and
  doc comments from C, C++, Rust, Go, Kotlin, Ruby, PHP, Swift, Scala, Dart,
  Lua, Perl, Zig, F#, TypeScript/JavaScript, and others. Python keeps its AST.
  Same-named classes in one scope merge into one candidate with multiple evidence
  spans; unknown shapes produce a specific gap, not a failed file.
- **ETL specifications, not just SSIS.** A generic extractor reads XML/JSON ETL
  specs for source→target declarations and labels the tool when it recognizes
  one (SSIS, ADF, Matillion, Informatica, Talend, Pentaho, Airbyte). Unknown
  vendors are still scanned. Edges are stored as `etl:<tool>` candidates on the
  Data lineage page; they are declarations of movement, not semantic matches.
- **SQL lineage is wired in.** Discovery extracts explicit data movement from
  SQL (`CREATE TABLE … AS SELECT`, `INSERT … SELECT`, `MERGE … USING`, dbt
  `ref()`/`source()`), stores each edge in `data_lineage`, and the new
  `/lineage` page lists target, source, kind, and file. These are physical
  facts about the code, not semantic equivalences, and re-running discovery does
  not duplicate them.
- **Conflicts are classified, not just listed.** Each disagreement now says why
  it exists — possible same-scope contradiction, different scopes, different
  effective dates, policy versus implementation, or proposed versus current —
  derived from the claims themselves. Classification is a question about the
  disagreement, not a ruling on it.
- **Completion report.** Every run writes `out/completion.md`: the outcome, a
  status accounting of every registered source, results, unresolved questions and
  gaps, and the triggers that would restart work. "Complete" means no in-scope
  source is silently unaccounted for, not that every question is answered.
- **Evidence change names its dependents.** Claims that rest on a superseded
  revision are listed under "Evidence changed" on Open questions, with the
  mappings they touch. Nothing is withdrawn automatically: the system says what
  was built on the old revision so a person can reassess it, and a conclusion
  with independent support can survive untouched.
- **Plain-language explanation in the app.** The Method doc now opens with the
  jigsaw version — sort pieces, make evidence cards, assemble small pictures,
  test connections, ask specific questions — and states plainly that searching
  for missing evidence is still a human step.
- **Captured evidence bytes.** Ingestion copies each revision to
  `evidence/raw/<sha256>`, and quote verification reads the captured revision
  rather than whatever sits at that path today. Editing or deleting a source no
  longer invalidates claims already made about it; the origin record and the
  bytes are separate, and both survive.
- **Identical copies are PROV alternates.** Sources sharing a content hash are
  linked with `prov:alternateOf`, so a reviewer can see that repeated evidence
  may be one source in several carriers rather than independent confirmation.
- **Claims are now explicitly about business concepts.** The export adds
  `ex:BusinessConcept` nodes and a per-claim `ex:about` edge, so information
  (the claim), its carrier (the source revision), its passage, and its subject
  are distinct. The BFO point that information content is a dependent, copyable
  continuant — not the thing it describes — is now structural rather than
  implied.
- **Review says who, in what role, under what plan.** The review activity now
  carries a qualified association (`prov:qualifiedAssociation` with agent,
  `prov:hadRole` reviewer, and `prov:hadPlan` the mapping-review plan), the
  decision records an explicit outcome (approved, rejected, distinct,
  unresolved) plus its rationale, and model/prompt configuration is a separate
  entity that extraction activities use rather than a string on the activity.
- **Provenance now runs both directions.** A mapping proposal is linked to the
  definition claims it judged (`prov:wasDerivedFrom`), so `prov.forward()` answers
  "which mappings rest on this definition?" the way `trace()` answers "where did
  this definition come from?". `scripts/prov_audit.py` prints both.
- **Review decisions are provenance activities.** Deciding a mapping writes a
  review event (who, what, when), and the export models it as a
  `prov:Activity` associated with a named `prov:Agent`, generating a decision
  entity derived from the proposal. Claims and proposals are now also
  `prov:wasAttributedTo` the software agent. The triad is explicit: derived by
  the tool, justified by evidence, approved by a person.
- **Qualified PROV-O lineage and an audit command.** Claims now carry
  `prov:qualifiedGeneration` (activity, role, timestamp) and activities carry
  `prov:qualifiedUsage` for each source, while the plain `used`/`wasGeneratedBy`
  triples remain for simple queries. `scripts/prov_audit.py --term customer`
  prints claim → span → source → activity → agent for any term.
- **Four review outcomes, not two.** A mapping can now be accepted, rejected,
  marked **distinct** (examined, and not one concept), or **unresolved** (the
  evidence does not decide it). Distinct and unresolved are findings that appear
  on the Concepts page as links, and neither can merge terms.
- **Scope from folders and manifests is forgiving.** A `scope.yaml` without a
  `kind` is now honored when it names `system` or `department`; manifest files
  are no longer registered as corpus documents; the path convention
  (`systems/<unit>/departments/<dept>/`) remains the fallback. New
  `METHOD.md` states the six-step method and answers where files should live.
- **Bounded response repair.** A malformed JSON response is now sent back once,
  with the original input and the validation error, under rules that forbid
  inventing evidence; the shard is recorded as a gap only if the repair fails.
  The extraction prompt also gained a worked example (define the business term,
  leave `cust_nm` undefined) and a controlled relation vocabulary.
- **Claim framing: assertion mode and polarity.** Definitions now record whether
  a source states them, requires them as policy, shows them implemented, or
  proposes them, plus polarity, conditions, and exceptions. Hypothetical
  statements are rejected; a prohibition such as "must not receive an
  assignment" is stored as an affirmed claim (positive polarity), not as a
  negative fact.
- **Revision chains in provenance.** A changed file already produced a new
  content-keyed source row and marked the prior one stale; the new revision now
  also declares `prov:wasRevisionOf` its predecessor, and `prov.affected()`
  returns the revision list alongside dependent claims and proposals. That makes
  "this decision rests on a superseded revision" answerable rather than implied.
- **Semantic benchmark with a reviewed corpus.** `benchmarks/semantic/` holds
  fixtures for the difficult cases — same label with different meanings,
  identifier variants, abstention, instruction text — graded by
  `scripts/score_semantic.py` and `tests/test_semantic_benchmark.py` without a
  model. The case matrix in `SEMANTIC_BENCHMARK.md` marks which cases are
  automated, which need the LLM lane, and which are known gaps.
- **PROV-O lineage export.** Every accepted export now writes `provenance.ttl`:
  source revisions, evidence spans, claims, and mapping proposals linked through
  activities and the software agent, using a deliberately small PROV-O profile.
  `prov.affected(store, source)` answers which claims and proposals depend on a
  file, so a revision can mark decisions for reassessment.
- **Failure policy and referential validation.** Transient provider faults
  (timeouts, resets, 429/5xx) retry with exponential backoff; authentication and
  key-limit failures do not retry, because retrying them hides the cause. A
  relation whose subject is not a concept declared by the shard or already in
  the register is rejected as an invented endpoint and recorded as a gap.
- **White paper: `ONTOLOGY_INFERENCE_WHITEPAPER.md`.** The full architecture
  from inventory to federation: context inference, claims and dossiers, blocking,
  batched adjudication, conflict taxonomy, cross-company mappings, the
  investigation loop, and the scale model — with an explicit built-versus-planned
  table.
- **Appearance panel in Settings.** Six palettes (Steel & Amber, Concrete &
  Crimson, Signal Red, Safety Orange, Blueprint, Ledger) shown as swatches with
  a color chip. The choice is saved with the workbench settings, so a new
  browser opens with it; the header selector stays and stays in sync.
- New design document: `ANALYZE_AT_SCALE.md` — thirty-six decomposition methods,
  scored, and the layered fan-out design that ships.

### Changed
- Reconciliation no longer sends one request over a whole-corpus digest. The
  stage now plans its work first (grounded terms, candidate pairs, call count)
  and reports each pass.
- LLM extraction prompt version is `ontology-extract-v2`; reconciliation is
  `ontology-reconcile-v2`.

## 0.1.1 — 2026-11-10

Reliability fixes for the desktop build.

### Changed
- The multi-unit demo company is now **Vantora Infrastructure Group** (corpus
  path `corpus/vantora`, six units unchanged). The previous name belongs to a
  real company. Unrelated fictional customer names in the Atlas sample data
  are now **Northline**, so the two do not collide.

### Fixed
- **A candidate could quote another corpus's file.** Class candidates looked
  up their source by table *name*, so when two sources both defined `customer`,
  the second parse could put its line under the first candidate. Quotes now
  come from the table's own source; the rebuilt complex register verifies
  463/463.
- The provenance audit now checks that the quote **occurs in the cited file**,
  not merely that a quote exists. It accounts for the normalizations the
  parsers apply: collapsed whitespace, unfolded quoted-printable email bodies,
  and HTML rendered to Markdown.
- LLM extraction no longer aborts an analysis run. A wrapper fault (missing
  credential, unreachable provider, unexpected exception) is recorded as a gap
  and the deterministic register still completes.
- The frozen build can run the bundled LLM wrapper again. `lb.exe` now treats
  a leading `*.py` argument as a script to execute, so the wrapper subprocess
  works exactly as it does under a Python interpreter.
- Missing `os` import in `llm_extract.run_wrapper` removed the
  `name 'os' is not defined` failure that stopped discovery at 40%.
- `lb start` now fills the export and KG architecture pages on first run, so
  the demo never opens on an empty Export & Conformance page.
- Run analysis offers **Start clean**, which empties the register before
  reading the chosen folder instead of silently adding a second corpus to the
  first. The page also reports how many registered files sit outside the
  chosen folder.
- Start clean empties rows in place rather than deleting the database file,
  which fails on Windows while the server holds it open (`WinError 32`).
- The folder browser opens at **This machine** with every drive, instead of
  starting at the demo corpus or the home folder. A path that does not exist is
  reported instead of silently falling back, and choosing a folder from
  Settings returns to Settings with the path filled in.

### Added
- **Whole-corpus reconciliation** (`lb reconcile`, Deep mode, `/reconciliation`).
  One large request over a digest of the entire register — every department in
  the same prompt — asking which names denote one concept across files and which
  look identical but differ. Every proposal must quote text that exists in the
  cited file; anything else is discarded and recorded as a gap. Approving a
  proposal records a decision and never merges: both sides and their evidence
  stay in the register.
- DDL comments on schema-qualified tables (`crm.customer`) are now captured, and
  their line numbers point at the statement. Previously the qualifier broke the
  line lookup, so the comment was lost and every such table cited line 1.

### Improved
- **Deep mode** is now real. The job records `mode` and the runner honors it:
  quick stops after the register, deep continues through export, KG
  architecture, and SHACL conformance, so one click produces the whole package.
  Select it on Run analysis or Sources.
- Discovery reports the file it is reading (`discovering 7/38: schema\core.sql`)
  instead of showing a frozen percentage. A failing progress callback cannot
  break a run.
- New **Lexicon** page shows grounding, private canonical IDs, ghosts, and
  coverage — the `lb lexicon` output that previously had no screen.
- A finished analysis now reports what it produced: counts, evidence coverage,
  and the LLM outcome, on the job page instead of only in `run.json`.
- Every run screens the corpus against the previous one and writes
  `out/changes.json` and `out/change-report.md` — files added, changed, and
  removed. A deleted file no longer keeps contributing candidates.
- The **Export & Conformance** button runs the SHACL check immediately after
  projecting, and the page shows conformance and the report. A validation fault
  is reported without losing the export.
- Superseded source snapshots are excluded from discovery and from the
  register's source count; the Sources page still lists them with their status.

### Security
- The workbench never stores the OpenRouter key. It reads `OPENROUTER_KEY`
  (or `OPENROUTER_API_KEY`) from the process environment, then from the user's
  persistent environment (`HKCU\Environment`, where `setx` writes), then from
  the machine environment — re-read at every analysis, so a new key takes
  effect without restarting the app.
- Settings no longer accepts or saves a key. A key stored by an earlier build
  is deleted on load. The page names which environment supplied the key and
  shows only its last four characters.
- The wrapper's call ledger records SHA-256 digests of prompts and responses,
  never the credential.

## 0.1.0 — 2026-11-09

First public beta.

### Core
- File-in corpus intake: DDL, dbt YAML, Markdown/TXT, HTML, EML/MBOX, Python,
  CSV/XLSX glossaries, ZIP/TAR archives.
- Candidate register with source, locator, and exact quote for every row.
- Classes, properties, relations, keys/constraints, value sets, definitions,
  stewards, conflicts, gaps, domains.
- Six conflict rulings, append-only review events, bulk review and undo.
- Alignment profiles, SKOS mapping export, coverage and declared loss.
- Local web UI: overview, sources, candidates, domains, conflicts, review,
  alignment, export, brief; paginated registers and downloadable artifacts.
- Exports: SKOS, OWL candidate/accepted, SHACL, Cypher, SQLite, JSON-LD, CSV,
  XLSX, loss report.
- Offline semantic checks: rdflib parse, SPARQL, SKOS integrity, OWL
  domain/range targets, XSD datatype ranges, SHACL conformance.
- LLM column-purpose matching (`lb semantics`), local llama.cpp default,
  OpenRouter/Ollama routes.

### Inputs
- UTF-8 BOM handling.
- ZIP/TAR expansion with traversal rejection and size caps.
- Streamed MBOX processing.
- Text sniffing for unknown extensions.
- HTML-to-Markdown conversion.
- Explicit gaps for PDF, DOCX-as-prose, legacy Office, and oversized files.

### Corpora
- `corpus/sample` — six-table deterministic baseline.
- `corpus/harborline` — 17-table freight forwarder with four domains.
- `corpus/ridgeline` — 54-table multi-business-unit civil contractor with
  project controls, materials production, specialty tunneling/water, federal
  contracting, legacy naming variants, and deliberate disagreements.
- `corpus/atlas` — 30-table, ~191k-row multi-system enterprise with DDL,
  documents, code, email, tickets, glossary, and sample data.
- `lb profile` — SQLite data profiling: null/distinct/min/max, candidate keys,
  value sets, and profile-derived candidates.
- `lb lexicon` — optional public Synapedia sense links, private namespace
  entries, ghost terms, and `canonical_id` snapshots.
- `lb systems` — sister-system namespacing and cross-system `closeMatch` links;
  `/systems` shows the map, `/guide` explains the workflow.
- Settings and folder browser in the web UI; export files are clickable even
  before a manifest exists.
- `ONTOLOGY_LOGIC.md` — extraction/domain/naming/profiling/grounding walkthrough.
- `CASE_STUDY.md` — Atlas beginning-to-end case study.

### Known gaps
- No schema migration for stores created before 0.1.0.
- No CSRF tokens; intended for localhost.
- No OWL DL reasoner or Cypher execution test.
- No PDF/DOCX body extraction.
- No instance graph, entity resolution, GraphRAG, or SPARQL endpoint.
- Dictionary links are proposals; public senses can be wrong and require review.
- Data-profile candidate keys are statistical, not declared constraints.
- Analysis runs report stage-level progress and can be canceled or retried from
  the start; there is no restart inside a stage, and per-file progress within
  discovery is not shown.
- SHACL validates ontology metadata, not instances.
