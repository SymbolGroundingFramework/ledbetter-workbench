# Same-Domain, Cross-Unit

## Reconstructing business ontologies in a conglomerate without flattening them

**Status:** current · **Audience:** architects, data leaders, product · **Version:** 1.0

---

## Abstract

A business already has an ontology. It is rarely written in one place. It lives in
DDL comments, column names, foreign keys, application code, stored procedures,
Jira tickets, architecture emails, and Confluence pages — fragments of meaning
scattered across systems and years.

In a conglomerate the problem multiplies. Sister companies evolve independently.
Each has its own HR, finance, customer, vendor, product, and support vocabulary.
The same word can mean different things; different words can mean the same thing;
and some of the fragments belong to different scrolls entirely.

This paper describes an approach that reconstructs each business unit's meaning
first, keeps domains as a hard boundary for matching, and then offers optional,
reviewable, same-domain alignment across units. It is written against a working
implementation, not a slide. The central claim is modest and testable: an
evidence-backed reconstruction of local meaning, with explicit and qualified
cross-unit mappings, is achievable and useful. A single flattened enterprise
ontology, recovered automatically, is not.

---

## 1. The premise, and its limit

The premise is that business meaning is **latent** in the artifacts: the ontology
is not missing, it is distributed. Read enough DDL, code, tickets, and mail, and
the concepts, their properties, and their rules can be reconstructed.

The limit is equally important. The fragments are not guaranteed to compose one
scroll. They may be:

- several scrolls (different business units),
- editions of one scroll (old and current policy),
- annotations (a ticket explaining an exception),
- drafts never implemented (a proposal),
- genuinely contradictory (two current policies disagreeing).

So the product is an **evidence-backed reconstruction**, versioned and
reviewable, not a revelation. Every claim carries its quotation, file, locator,
and processing history. When the evidence does not decide, the system says so.

That constraint is not a weakness. It is what makes the result usable across
units that are allowed to disagree.

---

## 2. Why strings lie: type is not domain

Consider `email_address`.

At the level of representation it is an email address. At the level of business
meaning it is underspecified:

```
HR.Employee.work_email
Customer.Customer.notification_email
Procurement.Supplier.remittance_email
```

They share a value type. They do not share a property. They differ in owner,
purpose, validation, retention, and the relationship they express.

The same is true of addresses and codes:

| Field | Table | What it is |
|---|---|---|
| `mailing_address` | customer | where goods are sent |
| `mail_addr` | employee | where payroll mail is sent |
| `addr_line1` | supplier | where remittance is posted |
| `postal_code` | customer | delivery routing |
| `zip_cd` | employee | tax jurisdiction |
| `postal_cd` | supplier | remittance routing |

Three questions must be kept apart:

1. **Same value type?** A string-level question. Cheap, and almost meaningless.
2. **Same business meaning?** Requires domain, role, rules, and context.
3. **Same real-world individual?** Entity resolution — a different problem,
   with different evidence, and explicitly out of scope here.

A system that answers question 1 and calls it question 2 will produce
confident, wrong alignments. Domain is not a tiebreaker; it is a **filter that
runs first**.

---

## 3. Domain is context, not a label

Determining that a table stores customer data is necessary, and not sufficient.

**Within** the customer domain, sales, billing, and support can each hold a
different model of "customer": a qualified prospect, a party responsible for
payment, a party entitled to support. That is the bounded-context lesson: the
same domain contains multiple models, and their relationships must be explicit.

**Across** the table, one label may not fit at all. A reporting roll-up can
legitimately carry both sides of a transaction:

```
order_summary
  order_id
  customer_name
  customer_postal_code
  supplier_name
  supplier_postal_code
  order_total
```

The table's purpose is order reporting. Its **roles** are customer, supplier,
and order. Its **columns** belong to different roles. A single table-level
label cannot describe that, and treating "multi-domain" as a synonym for "not
3NF" is a mistake; grain, keys, and usage decide.

So context is a record, not a tag:

```
business unit · domain · bounded context · source system
entity/role · property role · time/version
```

Domain is the strongest and cheapest signal. It is not the whole story.

---

## 4. Two layers, one register

The architecture has two semantic layers and refuses to collapse them:

1. **Unit-local models** — what each business unit means, in its own scope.
2. **Alignment** — how concepts in different scopes correspond, with evidence.

Nothing is merged. A mapping is an edge between separate identities, so it can
be withdrawn without untangling a fused concept.

Operationally, units are processed in **one register with explicit scope**
(`system` and `department`), not in separate pipelines. Scope keeps them
distinct; one store keeps cross-unit questions reproducible and provenance
continuous. "Locally first" is a logical dependency, not a demand to finish one
subsidiary before looking at another.

The manifest carries both signals:

```yaml
kind: department
name: Human Resources
system: northstar          # business unit
department: hr             # domain
```

Folders make the structure legible to people. Manifests declare identity,
ownership, and hints. Neither dictates meaning: what a table *stores* is
inferred, and declared and inferred assignments are stored separately, with
disagreement surfaced rather than silently resolved.

---

## 5. Is same-domain cross-unit alignment worth building?

It is desirable in specific, recurring situations:

- **M&A integration** — two HR systems must reconcile before one payroll runs.
- **Shared services** — one finance function serves several units.
- **Group reporting** — one definition of revenue, headcount, or procurement.
- **Master data** — a customer or supplier mastered once, referenced widely.

It is largely irrelevant for a holding company whose subsidiaries never
exchange data. Aligning their glossaries would be busywork. So the capability is
real; the promise must be scoped.

Two further disciplines follow.

**Purpose-specific mappings.** A correspondence adequate for vocabulary search
may be inadequate for consolidated headcount. A mapping record carries its
purpose and conditions; it is not universally true because it was approved once.

**Differences are results.** "These concepts differ, and here is why" is as
valuable as "these concepts align." A system that can only report equivalence is
hiding the finding a conglomerate most needs.

The pilot is therefore one domain, two units, one measurable task — for example
a procurement crosswalk — with review effort, false merges, and unresolved
concepts measured separately.

---

## 6. Inferring the domain of a table

Folders and manifests are hints. The inference is the evidence.

Each table is sent to the model with its name, comment, primary key, and
columns, and asked which business domain or domains it stores. The answer is
structured, not a single word:

```
domains: [ { name, confidence, reason } ]
```

Multiple domains are permitted, because roll-ups exist. "Unknown" is permitted,
because thin schemas exist. The result is stored with method and confidence, and
it **overrides the folder** for matching. A budget caps calls; unresolved tables
fall back to declared scope and are visible as such.

What this buys is concrete. With `customer.email_address` classified Customer
and `employee.email_address` classified Employee:

```
pairs: []
```

No candidate, no proposal, no false equivalence. The rule is enforced in
candidate generation, in the semantic sweep, in conflict detection, and in
cross-unit linking — not in a prompt hoping to be obeyed.

**A defect worth recording.** An earlier build linked equal labels across any
scope and produced eighty-one "cross-unit" links on a six-unit corpus, most of
them HR-to-Dispatch name collisions. Treating a collision as a candidate is
exactly the naive failure this design exists to prevent. The fix was structural:
same-domain links only, with same-name/different-definition differences recorded
as a distinct relation rather than as a conflict.

---

## 7. Matching within a domain

Once the domain filter has run, matching is a pipeline, not a prompt:

1. **Candidate generation** — normalized names, abbreviation expansion, token
   containment, definition overlap, structural signatures. Cheap and
   deterministic; never the basis for equivalence by itself.
2. **Evidence assembly** — for each candidate, both definitions, both scopes,
   both quotations, and the surrounding tables.
3. **Adjudication** — a model judges pairs in bounded batches, each with its
   quotes, returning a relation and a reason.
4. **Review** — a person accepts, rejects, marks distinct, or leaves unresolved.

The relation vocabulary is intentionally soft:

| Relation | Meaning |
|---|---|
| `sameConcept` | interchangeable for the stated purpose |
| `closeMatch` | interchangeable in some uses, **not transitive** |
| `broader` / `narrower` | directional generality |
| `overlapping` | related, neither contains the other |
| `distinct` | examined, and not one concept |
| `unresolved` | the evidence does not decide |

Conditional correspondence is its own record: a mapping valid only after
filtering or transformation must not be exported as unconditional equivalence.
`owl:sameAs` is never emitted for concepts; it asserts individual identity and
its consequences are far stronger than a vocabulary mapping.

---

## 8. Evidence that survives change

The system keeps the **captured bytes** of every revision, content-addressed.
Verification of a quotation reads the captured revision, not whatever sits at
the path today. A changed file becomes a new revision, linked to its
predecessor; the old claims remain, and the new ones do not silently overwrite
them.

Consequences:

- editing a source does not invalidate claims about the revision they cite;
- "which decisions rest on this file?" is answerable, and those decisions are
  named for reassessment rather than withdrawn automatically;
- identical content in two places is one content with two carriers, so repeated
  evidence is not counted as independent confirmation.

Provenance records the activity, the model and prompt version, the reviewer, the
role, and the decision. Derivation, justification, and approval remain distinct
statements.

---

## 9. Making both views obvious in the interface

The two questions a conglomerate user asks are different, and the interface
should make them equally prominent:

```
Explore a business unit      |      Compare business units
```

**Explore a unit.** Unit → domain → concept → properties, relationships,
evidence, unresolved issues. The current unit, domain, model version, and review
state stay visible; the breadcrumb never loses the scope.

**Compare units.** Choose a domain, choose units, state the purpose. Show a
matrix of concept families across units with relation and review status, and
open any row into a side-by-side comparison: both definitions, both scopes,
supporting and opposing evidence, conditions, and the decision.

Three rules matter more than styling:

- **No graph-only navigation.** Lists, tables, and breadcrumbs locate things; a
  graph is for exploring, not for finding.
- **Never rely on color alone.** Unit, domain, and mapping status are text.
- **Keep three outcomes distinct:** *no counterpart found*, *not equivalent*,
  *not yet analyzed*. Collapsing them hides the work that remains.

In the current build, Domains lists each domain with its systems and same-domain
match count and links to a per-domain comparison; Business units drill from the
unit to its departments and classes; Cross-unit alignment groups matches by
domain; and each domain also writes a document to `out/domains/<name>.md`. What
is missing is the purpose selector and the per-concept compare action — the next
interface increment.

---

## 10. What this implementation does today

| Capability | State |
|---|---|
| Scope: business unit + department, from manifest or folder | Built |
| Domain inference per table, multiple domains, confidence, reason | Built |
| Domain as a hard filter in blocking, sweep, conflict, linking | Built |
| Unit-local classes and definitions, namespaced | Built |
| Same-domain cross-unit links, `closeMatch` / `definitionConflict` | Built |
| Per-domain pages and per-domain Markdown documents | Built |
| Unit pages and a cross-unit overview | Built |
| Claim register with verified quotations and captured revisions | Built |
| Review outcomes: accepted, rejected, distinct, unresolved | Built |
| Provenance export, revision chains, dependency queries | Built |
| Bounded contexts within a domain | Not yet |
| Multi-domain **matching** (best domain today, not the set) | Not yet |
| Embedding-assisted candidates; conditional mapping records | Not yet |
| Per-domain RDF export; external crosswalks (e.g., FIBO) | Not yet |
| Retrieval: identifiers, BM25, character n-grams, rank fusion | Not yet |
| Embedding channel behind the retrieval interface | Deferred |
| Review workflow for cross-unit links | Not yet |

The honest summary: the two-layer structure, the domain filter, and the
navigation exist and are tested. The finer context record, multi-domain
matching, and the review loop for alignments are the next work.

---

## 11. Retrieval: embeddings, lexical, and rank fusion

Candidate generation and relationship decision are different jobs, evaluated
separately. Similarity retrieves plausible candidates; evidence and context
decide what relationship they have. A cosine score of 0.88 is not an 88% chance
of equivalence.

**Representations, not one string.** A bare column name is too thin, and one
concatenated table string is brittle. Four views are more useful:

| View | Contents |
|---|---|
| Table summary | purpose, grain, primary domain, key, relationships, columns |
| Column-context | column, table, domain, role, datatype, comment, sibling columns |
| Evidence view | identifiers, comments, constraints exactly as written |
| Interpretation view | inferred purpose, grain, role, definition |

Evidence and interpretation are retrieved separately and labelled, because an
inferred description embedded as if it were fact reinforces its own mistakes.
For a mixed-domain table, add one view per column group so a customer slice can
match without the supplier slice diluting it.

**Channels.** Exact and normalized identifiers; tokenized BM25 over split
identifiers; character n-grams for spelling and abbreviation variants; embedding
cosine for meaning with different words; structural comparison of keys,
relationships, and column coverage. Each has a distinct failure mode, which is
why they are combined.

**Fuse ranks, not scores.** BM25 and cosine are not on one scale. Reciprocal
rank fusion combines positions:

```
RRF(c) = Σ_r  w_r / (k + rank_r(c))
```

The fusion weights are retrieval parameters, never business confidence.

**Domain-aware primary lane, controlled secondary lane.** Search first inside the
expected domain across units (HR to HR). A second, broader lane exists so an
early domain misclassification cannot make the right candidate invisible —
flagged as discovery, never as equivalence, and never as a permission bypass.

**Shortlist, then ask a specific question.** The model receives a small set of
candidates with their evidence and answers: what does each table represent, what
is one row, which populations are included or excluded, which properties
correspond, what prevents equivalence, what transformation or condition is
required, and is there enough evidence. The answer is a relationship
(`sameConcept`, `closeMatch`, `broader`, `narrower`, `conditional`, `distinct`,
`unresolved`) with conditions and evidence — not a similarity score.

**Column sets, explicitly.** Table similarity hides column reality, and unlike
names can hide strong column correspondence. Allow one-to-one, one-to-many
(`full_name` against `given_name` + `family_name`), transformation-required, no
counterpart, and unresolved. "Joinable" is not "equivalent"; "similar structure"
is not "same entity."

**The decision for this build.** Embeddings are deferred, not rejected. The
deterministic channels — identifiers, BM25, character n-grams, structure — and
rank fusion are the first implementation, because they need no model, no
network, and no data-egress decision. Embeddings slot in behind the same
retrieval interface when a measured gap appears: candidate recall on cross-unit
table retrieval where labels and definitions share no vocabulary. That is the
trigger, and the benchmark that measures it must exist first. Local-first
packaging and cloud cost/privacy are the reasons not to take the dependency
speculatively.

## 12. Evaluation

Measure separately, because one accuracy number hides the failures that matter:

| Dimension | What to measure |
|---|---|
| Domain assignment | precision/recall against a reviewed table set, including "mixed" |
| Candidate generation | recall of known cross-unit correspondences |
| Adjudication | mapping precision and **false-merge rate** on its own |
| Abstention | correct "unknown / unresolved" behavior |
| Evidence | quotation verification rate |
| Review | effort per accepted mapping; rejected proposals not re-suggested |

The benchmark corpus should include the dangerous cases: identical names with
different meanings; different names with one meaning; same datatype and
different role; one table spanning domains; a wrong manifest hint; obsolete
documentation; different inclusion rules; a shared system serving several units;
and insufficient evidence.

A false merge contaminates every downstream mapping; a missed synonym costs one
review decision. Optimize in that order.

---

## 13. Conclusion

The latent-ontology premise is sound, and the scroll analogy is nearly exact:
the fragments may belong to several scrolls, some are annotations, some are
drafts, and some disagree.

The discipline that follows is simple to state and hard to keep:

1. Reconstruct each unit's meaning first, with evidence.
2. Determine domain before comparing anything.
3. Align within a domain, with soft, qualified, purpose-specific mappings.
4. Never merge; never claim more than the evidence supports.
5. Make the interface show both views as equals.

The measure of the system is not the size of its graph. It is whether it can
say what a concept means, where that meaning applies, why a correspondence is
justified — and when a comparison would be misleading.

The fragments can be assembled well enough to be read. A trustworthy system
also knows when not to join them.
