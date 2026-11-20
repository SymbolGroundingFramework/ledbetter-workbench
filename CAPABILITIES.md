# Capabilities

**Current as of 0.2.0 (2026-11-19).** What the workbench does, page by page, with
the honest limits. This is the reference for "what can it actually do?"

## The pipeline

Harvest → infer → govern → enforce → export. Every claim cites a file, a line,
and a quote, verified against the captured revision.

## Harvest (multi-source)

| Source | What is extracted |
|---|---|
| **DDL** | tables, columns, keys, FKs, CHECKs, enums, comments, views |
| **Code** (22 languages) | types, fields, doc comments, method-body guard rules |
| **Stored procedures** | T-SQL / PL-SQL reads, writes, guard rules |
| **Documents** | definitions, prose rules, taxonomy (is-a), mereology (part-of) |
| **Tickets** | decisions, acceptance criteria, rationale |
| **Emails** | definitions, decisions, rationale |
| **ETL specs** | source→target lineage (SSIS, ADF, Matillion, Informatica, Talend, Pentaho, Airbyte) |
| **SQL** | table and column lineage (CTAS, INSERT…SELECT, MERGE, dbt) |

## The ontology (the center)

- **Concepts** — each with a concept kind (entity / event / role / value), definitions,
  aliases, and a curated/harvested badge. `/ontology`, `/ontology/concept/<id>`.
- **Predicates** — named relationships (subject → verb → object), not the
  `references` catch-all.
- **Rules** — business rules with kind (cardinality, conditional, derivation,
  temporal, exclusivity, invariant), corroborated across sources where possible.
- **Promotion** — `Promote inferred candidates` (or `lb promote`) turns class
  candidates into concepts and relation candidates into predicates and rules.
  Nothing appears in the registry until someone promotes it.
- **Taxonomy** — the is-a hierarchy, with transitive closure and cycle detection.
  `/taxonomy`.
- **Instances** — the individuals (ABox), with edges. `/instances`.

## Foundational distinctions

Every concept carries one of four kinds, with stated criteria:

| Kind | Criterion |
|---|---|
| **entity** | persists through time and has identity (a customer, a warehouse) |
| **event** | occurs at a time and has a beginning and an end (an order, a payment) |
| **role** | a thing considered under a relation or context (a manager, a supplier) |
| **value** | a measure, code, status, or date (a status code, an amount) |

The analysis **proposes** a kind from the label and records the basis
(`label heuristic`). A reviewer can set it on the concept page; that records
`reviewer` and a review event, so a reader can always tell an inference from a
judgment. There is no upper-ontology commitment: these are criteria, not a BFO or
DOLCE alignment.

## Where the model contributes, and where it does not

The workbench is not a deterministic parser with a model bolted on, and it is not
a model with a parser attached. The division is deliberate:

| Work | Producer | Why |
|---|---|---|
| Tables, columns, keys, CHECKs, enums, FKs | deterministic | the file states it; no interpretation needed |
| DDL comments and glossary rows as definitions | deterministic | explicit definitional form |
| Sentence forms ("X means Y", "X: Y", "X is a Y") | deterministic | cheap, verifiable, and always available |
| Concepts, definitions, and relations from narrative | **model** | paraphrase, synonyms, and implicit relationships defeat regex |
| Taxonomy (isA) and mereology (partOf) from prose | **model** | "a kind of" is rare; real prose varies |
| Rules in policy prose | **model** | modality and conditions are not pattern-friendly |
| Card rules from method bodies | deterministic | a guard is a syntactic construct |
| Predicate verbs, concept kinds | deterministic proposal, model override, reviewer decision | inferred from names; the basis is recorded |
| Consistency and conformance | deterministic | closure and SHACL, not opinion |

Three rules keep the model honest:

1. **Every model item carries a quotation**; an item whose quote is not in the
   source is discarded, not downgraded.
2. **Model output is a candidate**, promoted into the registry as a proposal, with
   its source recorded (`llm:prose`) and its kind basis set to `model`.
3. **The deterministic layer never depends on the model**, so an air-gapped run
   still produces a structural ontology and says what it skipped.

`Settings → Analysis model` shows which lane a run will use, and the shell banner
says when the semantic layer is off.

## Self-audit (`lb doctor`)

The register has invariants, and a command checks them: every instance edge points
at an instance, every review event names an entity that exists (retired history is
labelled, not hidden), predicate endpoints resolve to concepts, every candidate
carries evidence and every span exists, concept kinds are from the controlled set,
no model credential is persisted, and the packaged schema matches its source.
`--fix` repairs only what resolution can prove; anything genuinely unknown is
reported rather than invented.

## HTTP API

The web app is a FastAPI application; its OpenAPI schema is at `/openapi.json`
and interactive docs at `/api/docs`. Product documentation remains at `/docs`.
Routes are the same ones the UI uses; there is no separate SDK.

## Exports are atomic and cross-checked

Every format is written into a staging directory and published only when the
whole bundle succeeds: a failure halfway leaves the previous export untouched
instead of a half-new one that looks complete. The SQLite projection carries the
register — concepts, predicates, rules, instances, instance edges, and axioms —
not only candidate rows. Individuals record whether they are **observed** (a CSV
sample) or **inferred** (a prose sentence). A SKOS label collision is declared in
the manifest rather than silently dropped, and cross-artifact tests assert that
OWL, SKOS, SHACL, Cypher, SQLite, and the review pack agree.

## is-a is not instance-of

Two relations that look alike in prose and are not alike in logic:

| Sentence | Relation | OWL |
|---|---|---|
| "A feline is a mammal." | **is-a**: every feline is a mammal | `Feline rdfs:subClassOf Mammal` |
| "Mount Everest is a mountain." | **instance-of**: one thing, typed | `Everest a owl:NamedIndividual, Mountain` |

An is-a statement is about classes and reasonable over; an instance-of statement
is about a named thing. "Mount Everest is a mountain" does **not** mean Everest is
a subclass of Mountain — it means Everest is one. The extractor distinguishes
them: strong forms ("is a kind of", "is a type of", "is a subclass of") are is-a;
plain "is a" is is-a only when the subject is a common noun. A named individual
(every word capitalized, e.g. "Mount Everest", "Acme Corp"), or a label that
already names an instance, becomes an ABox assertion — a `NamedIndividual` typed
by its class — and never `rdfs:subClassOf` or `skos:broader`. The Taxonomy page
lists them separately as "Individuals, not subclasses", and `lb doctor` reports
individuals whose type is not a concept.

## Axioms are not rules

They are different kinds of statement, and the workbench keeps them apart:

| | Axiom | Rule |
|---|---|---|
| Says | what is true of the domain | what the data must satisfy |
| Example | `Customer ⊑ Party`; no customer is an employee | status must be one of new/paid |
| Effect | entailment; contradictions make the ontology unsatisfiable | validation; a row passes or fails |
| Stored in | `axiom` (`/axioms`) | `rule` (`/rules`) |
| Exported as | OWL (subsumption, disjointness, cardinality) | SHACL shape |
| Produced by | the model from prose; structure (kind disjointness, FK cardinality) | accepted rules; CHECKs; method-body guards |

A rule can *imply* an axiom, and the Rules page says which each one becomes:
`cardinality` and `exclusivity` rules are marked **axiom**; `allowed values`,
`temporal`, `conditional`, and `required` are marked **shape**; `derivation` is
marked **derivation**; anything else is **human** policy.

Only **accepted** axioms are exported, and only when both endpoints are terms the
module declares — a dangling axiom is never written.

## Reasoning and QA

- **Ontology lint** (`/lint`) — anti-pattern detection: tautology, undefined,
  univocity, class-vs-instance, is-a overload, orphan, is-a cycle.
- **Guardrails** (`/guardrails`) — accepted rules compiled to SHACL and validated
  against instance data; conforms / violated / not-expressible.
- **Evaluation** (`lb evaluate`) — precision and recall against hand-curated gold
  ontologies in `benchmarks/gold/`, per category, with the misses and extras
  named. The README reports the current numbers, including the misses.
- **Semantic benchmark** (`lb benchmark`) — six checked cases over
  `benchmarks/semantic/`: conflict pairs, identifier variants, abstention,
  instruction-as-data, and quote grounding. Exits 1 on a failed case. The export adds
  candidate constraints from enums, CHECKs, column types, and predicate ranges,
  marked `sh:Warning` until a rule is accepted.
- **Calibration** (`/calibration`) — model confidence vs. reviewer agreement;
  the auto-accept policy stays disabled until precision is proven on real
  decisions (and refuses on one-sided evidence).

## Matching and review

- **Match review** (`/matches`) — green / yellow / red with a written reason;
  filter, sort, bulk-select, auto-accept green.
- **Decisions where you read** — a concept page can accept, reject, or deprecate;
  the Relationships page and the Ontology page both support multi-select bulk
  accept/reject.
- **Synonym matching** — cross-unit, same-domain pairs matched on structure and
  domain, not name.
- **Reconciliation** — accept / reject / distinct / unresolved, with review events.

## Interop

- **Exports** — every model carries Dublin Core metadata and a conformance
statement; `dataset.ttl` describes the bundle (DCAT/VoID). SKOS (altLabel,
broader/narrower, exactMatch, top concepts,
collections, history notes), RDFS (subClassOf, domain, range,
isDefinedBy), OWL (subClassOf, NamedIndividual,
equivalentClass, disjointWith, FunctionalProperty, deprecated),
  SHACL (sh:in), Cypher, SQLite, JSON-LD, RDF/XML, N-Triples, CSV, XLSX, PROV-O.
- **Code systems** (`/code-systems`) — register an external vocabulary, anchor a
  column (industry-neutral).
- **UMS seam** — descriptor + candidates for the SGF/UMS tabular lane.

## Organization

- **Corpus switching** — the header selector lists every corpus in the register
  with its company name and file count, defaulting to **All corpora**. Choosing
  one filters **Sources** only and says so in a banner; the ontology, match, and
  relationship pages report the whole register. The selector is a view filter, not
  isolation — a separate register per customer is the isolation model.
- **Re-analysing a demo set** — `/demo-data` gives every corpus an *Analyze fresh*
  button (clears the register first, so two companies never blend) and a *Show its
  sources* button.
- **Conglomerate** — org tree (parent/child/sibling/cousin), cross-unit
  alignment, rollups.

## Configuring the analysis model

The ontology needs a model; the structural layer does not. **A model key is
optional — a model is not**: Ollama is local and needs no key.

- **OpenRouter (cloud):** set `OPENROUTER_KEY` once in your user environment
  (`setx OPENROUTER_KEY "sk-or-v1-..."`). The key is read from the environment,
  never written to the settings file.
- **Ollama (local):** choose the provider, give the endpoint
  (`http://127.0.0.1:11434/api/generate`) and the model (`qwen3:8b`). No key.
- **Neither:** the run is structural only, and the app says so in a banner.

`Settings → Analysis model` shows the effective provider, model, and where the
key came from, with a **Test connection** button that makes one small call.
From the terminal: `lb model status` and `lb model test`.

## What this is, formally

An ontologist should be able to place this quickly, so here it is without
marketing.

**What the export actually states**

- `owl:Class` for each concept, with `rdfs:subClassOf` from asserted is-a links.
- `owl:ObjectProperty` for each named relationship, with `rdfs:domain` and
  `rdfs:range`.
- `owl:hasKey` per class whose primary key is declared — the identity criterion,
  taken from the DDL rather than invented.
- `owl:InverseFunctionalProperty` for primary-key and `UNIQUE` columns, and
  `owl:FunctionalProperty` for every column (a column holds one value per row).
- Cardinality restrictions from foreign-key nullability: every FK gives
  `owl:maxQualifiedCardinality 1` on the relationship, and a `NOT NULL` FK adds
  `owl:minQualifiedCardinality 1`. Only emitted where the relationship itself
  exists, so no property is invented to hang a restriction on.
- `owl:disjointWith` from negated is-a statements and accepted exclusivity
  rules; `owl:FunctionalProperty` where a rule declares a predicate
  single-valued.
- `owl:NamedIndividual` for the instance layer; `owl:DeprecatedClass` for
  superseded terms.

**What is checked**

- **Logical, not heuristic:** a class that is a subclass of a class it is
  disjoint with is reported as unsatisfiable, computed over the subclass
  closure of the exported axioms; OWL-RL closure additionally catches
  individuals forced into two disjoint classes.
- **Heuristic, and labelled as such:** tautological definitions, univocity,
  class-vs-instance confusion, is-a overloading, orphan concepts, is-a cycles.
- **Constraint:** SHACL validation over the observed instance layer.

**What it is not**

- Not a description-logic reasoner. No OWL 2 profile (EL/QL/RL) is claimed, and
  the consistency check is targeted, not complete.
- Not an axiomatized upper ontology. There is no BFO/DOLCE commitment; concept
  kinds (entity / event / role / value) are inferred from labels and
  definitions, and a reviewer can override them.
- No gold-standard evaluation yet. Precision and recall against a hand-curated
  ontology are not published, and calibration stays disabled until real review
  decisions exist.
- Definitions are mostly harvested from source text, not written by a logician.

The honest one-line summary: **a candidate ontology — classes, relations,
identity, disjointness, and instances, each with its evidence — assembled for a
reviewer to ratify, not a finished upper-level model.**

## Honest limits

- The semantic layer (named relationships, prose rules) is **LLM-assisted**; the
  structural layer is deterministic. Candidates are proposed, a reviewer ratifies.
- **Corroboration requires both** stated rules (prose) and enforcement
  (schema/code); a corpus with thin prose yields thin corroboration.
- **Taxonomy depth** depends on the data having a real hierarchy.
- **Instance matching** (same individual across systems) is entity resolution —
  out of scope.
- **Performance** is verified to ~25k rows; larger corpora untested.
