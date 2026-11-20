# Inferring Business Ontology from Enterprise Text

**A white paper on architecture, evidence, and scale**

**Status:** current · **Audience:** architects, data leaders, engineers · **Version:** 1.0

---

## Abstract

Large organizations describe themselves in text. Database schemas, stored
procedures, application source code, documentation, email, tickets, and
configuration files each hold fragments of the same underlying business model.
Read together, those fragments are enough to reconstruct a great deal of an
organization's ontology — its concepts, their properties, their relationships,
and the rules that govern them. Read separately, or read by a single model call,
they produce a plausible summary that cannot be trusted.

The central difficulty is not extracting nouns from sentences. It is that
**terminology is not identity**. One department calls the buyer a *customer*;
another calls the same party a *client*; a third uses *customer* to mean a
marketing contact who has completed a purchase, while billing uses it to mean
the party legally responsible for an invoice. A string matcher gets all three
cases wrong in opposite directions. A single large language model prompted to
"find the ontology" will produce a fluent answer that is partly right, partly
invented, and impossible to audit.

This paper describes the architecture the Ledbetter Workbench uses, and the
architecture it is building toward, to infer ontology from hundreds or thousands
of textual files while keeping every conclusion traceable to a quotation, every
disagreement visible, and every merge reversible. The design separates five
things that are routinely conflated: the surface form of a term, its meaning
inside a particular context, the business concept it expresses, the mapping
between concepts in different contexts, and the physical artifact that
implements it.

The intended output is not a single flattened vocabulary. It is a governed
network of local meanings, shared concepts, and explicit mappings — local where
necessary, shared where justified, and auditable everywhere.

---

## 1. The problem: terminology is not identity

Consider four hypothetical statements, from one company and from two:

| Source | Statement |
|---|---|
| Company A, sales documentation | "A client is an organization with an executed service agreement." |
| Company A, billing documentation | "A customer is the party responsible for paying an invoice." |
| Company A, marketing application | "A customer is a contact who completed a qualifying purchase." |
| Company B, CRM documentation | "A customer is an organization with an active service contract." |

A string-matching system separates *client* from *customer* and groups the three
uses of *customer*. That is close to the opposite of the correct reading: the
first and fourth statements describe nearly the same contracting party, while the
billing and marketing statements describe different populations under one label.

Three confusions have to be untangled before any ontology can be trusted:

1. **Same label, different meaning** — *customer* in billing is a payer role;
   *customer* in marketing is a behavioral segment.
2. **Different label, same meaning** — *client* and *customer* may denote one
   concept in one organization and two concepts in another.
3. **Same concept, different implementation** — `cust_nm` in a schema,
   `CustomerName` in Java, "customer name" in a policy document, and "client
   name" in a ticket may all describe one property.

A fourth confusion sits underneath: **type versus instance**. Concluding that two
systems share a *Customer* concept says nothing about whether the record for
Acme in system A is the same entity as the record for Acme in system B. Concept
alignment and entity resolution are different problems with different evidence,
and conflating them is how ontology projects produce confident nonsense.

### 1.1 What the system must produce

For each discovered concept, the workbench must be able to answer:

- What is the preferred label, and what other names denote it?
- What definition supports it, quoted exactly, from which file and line?
- In which context does that meaning hold — company, business unit, department,
  application, time period?
- What relationships does it have: broader, narrower, overlapping, conflicting,
  implemented by, derived from?
- Which physical artifacts implement it?
- What remains unresolved, and what evidence would resolve it?

An answer that cannot cite a quotation is not an answer. It is a hypothesis, and
the system must label it as one.

---

## 2. Why a single model call cannot do this

Three independent limits make the "one big prompt" approach fail at enterprise
scale.

**Context.** A request holds, at best, a few hundred kilobytes of text. At two
kilobytes per file, that is roughly one hundred to three hundred files. A
thousand-file corpus is already several times larger than any one request, and
a real enterprise corpus is larger still.

**Attention.** Even when the text fits, models attend unevenly across long
inputs. The finding that matters most — a definition in one department that
contradicts a definition in another — requires holding both in mind at once, and
that is exactly what long prompts degrade.

**Cost and blast radius.** One request per file scales linearly with file count
and produces no cross-file context at all. One request for everything fails
completely when the response is truncated, malformed, or times out; there is no
partial result and nothing to retry but everything.

The workbench's own measurements make the point concretely. On a 36-file corpus
totaling 78 KB of text, a digest of the *register* — terms, definitions, tables,
columns, each with file and quote — is 7.6 KB: a tenfold reduction that keeps the
evidence and drops the prose. That digest is what a reasoner should see. The
corpus itself should never be sent twice.

### 2.1 The design consequence

Analysis must decompose so that **model calls grow with the number of candidate
relationships, not the number of files**, and so that every run states what it
covered and what it did not.

---

## 3. Design principles

Seven principles govern the architecture. They are not aspirations; each one is
implemented somewhere in the system and enforced by a test.

1. **The model proposes; the program disposes.** No model output becomes a claim
   without a verbatim quotation that the program verifies against the named
   file, at the named location.
2. **Python decides what to compare.** Candidate pairs are generated
   deterministically: identifier normalization, abbreviation expansion, token
   containment, definition overlap, same-name/different-definition. The model
   rules on candidates; it does not search the corpus.
3. **Determinism first, inference second.** Tables, columns, keys, comments,
   code symbols, and email headers are parsed without a model. Model budget is
   spent on prose, where meaning is actually stated in sentences.
4. **A concept is a view, never a merge.** Grouping terms into a concept records
   a relationship. It never deletes a term, a definition, or a disagreement.
5. **Context is evidence, not a folder name.** A department label is a hint. The
   context in which a meaning holds is inferred from multiple signals and can be
   revised.
6. **Every run has a budget and a denominator.** Calls are capped; coverage is
   reported as "analyzed X of Y"; unanalyzed work is a recorded gap, never a
   silent skip.
7. **Uncertainty is a first-class value.** "Unresolved" is a legitimate outcome,
   and a false merge is a worse error than a missing one.

---

## 4. Architecture

The pipeline has ten layers. Layers 0–1 are always deterministic; layers 2–3 use
the model for interpretation only; layers 4–5 are deterministic again; layer 6
is batched model adjudication; layers 7–10 are governance, federation, and
investigation.

```
L0  Inventory and plan            deterministic   files, units, shards, call estimate
L1  Structural extraction         deterministic   DDL · procs · code · docs · email · tickets
L2  Context inference             deterministic   signals + evidence, partial and revisable
L3  Claims and dossiers           LLM (bounded)   term, definition, basis, quote, context
L4  The register                  deterministic   claims, evidence, standing, gaps
L5  Candidate generation          deterministic   normalization, blocking, conflicts
L6  Adjudication                  LLM (batched)   relation + confidence per pair
L7  Conflict analysis             mixed           classification and authority rules
L8  Federation                    mixed           local models, shared concepts, mappings
L9  Publication                   deterministic   SKOS/OWL/SHACL/JSON-LD + evidence graph
L10 Investigation loop            LLM (budgeted)  questions, targeted retrieval, revisions
```

### 4.1 L0 — Inventory and plan

Every run begins by inventorying the corpus: file count, kind, size, content
hash, and which files are eligible for model extraction. Files are cut into
**structure-aware units** — one DDL statement, one email message, one ticket
record, one code symbol, or a line-bounded slice of prose — and packed into
**shards** of about 18,000 characters.

The plan is shown before it is executed: *files, units, shards, estimated
calls*. A corpus of 2,000 small tickets becomes a handful of calls, not 2,000,
because thirty files share a call.

Content hashes make re-runs incremental: unchanged files replay from a response
cache keyed by lane, model, temperature, and exact prompt. A prompt change
invalidates the cache automatically.

### 4.2 L1 — Structural extraction

The parser is chosen by format, and it preserves the structure that carries
meaning.

| Source | Preserved structure | Model needed? |
|---|---|---|
| DDL | tables, columns, types, keys, constraints, comments, views | No |
| Stored procedures | parameters, reads, writes, joins, predicates, dynamic SQL | Partly |
| Java / C# | types, fields, methods, annotations, doc comments | Partly |
| Python | classes, functions, docstrings, enums, assignments | No (AST) |
| Documentation | headings, bullets, bold labels, definitional sentences | Partly |
| Email | sender, recipients, date, thread, quoted text, signature | Partly |
| Tickets | summary, description, comments, status, links | Partly |
| Configuration | integration mappings, service names, ownership hints | Partly |

For code, names alone are weak evidence; callers, type information, and database
interactions are stronger. For procedures, the transformation is the meaning:
what is read, what is written, under which predicate. Where static analysis
cannot resolve behavior — dynamic SQL, external state — the system records the
uncertainty instead of guessing.

### 4.3 L2 — Context inference: the "domain" question

The user's question — *how do we determine the domain in which a term is used?* —
deserves a precise answer. "Domain" (billing, inventory, support) is only one
axis. The workbench distinguishes:

| Axis | Example |
|---|---|
| Corporate group | the parent enterprise |
| Legal entity | a subsidiary |
| Business unit | commercial services |
| Department | customer operations |
| Application | contract administration platform |
| Schema or model | operational contract model |
| Workflow | renewal approval |
| Time | policy effective after a date |
| Jurisdiction | region-specific rules |

These do not nest cleanly. One application serves several departments; one
department runs incompatible applications; two sister companies share an
application with different rules. Context is therefore a **set of
evidence-supported associations**, not a folder path.

The signals the system collects include repository ownership, folder structure,
schema and database names, package and namespace names, document headings,
email participants, referenced services, shared definitions, and explicit
integration mappings. No single signal decides context.

Assignments are possible at several granularities: artifact, section or symbol,
source unit, mention, and claim. The architecture distinguishes **the context in
which a source was produced** from **the context the source describes** — an
integration document written by finance may describe the CRM's model, and an
email from a salesperson may quote a policy that belongs to legal.

Inference runs in both directions. Context helps determine meaning, and meaning
helps reveal context: two schemas owned by one department may look like one
context until their definitions of account ownership prove incompatible, at
which point the evidence justifies splitting the context. The context map is
versioned, every assignment cites its signals, and partial assignments are
allowed — "application known, business unit unresolved" is a valid state.

### 4.4 L3 — Claims and dossiers

For each source unit the model extracts claims, not conclusions. A claim carries:

```
subject · predicate · object or literal · context · time
assertion mode · basis (explicit | inferred) · quote · file · locator
extractor · prompt version · run
```

**Framing fields** travel with every claim: assertion mode (stated, policy,
implemented, proposed, hypothetical), polarity, conditions, and exceptions. A
prohibition such as "an archived employee must not receive a new assignment" is
an *affirmed* policy claim with positive polarity — the word "not" is part of
the rule, not a negation of the claim. Hypothetical statements are rejected
outright, and proposed changes are stored with their mode so no reader mistakes
them for current behavior.

**Assertion mode** is what keeps the system honest. A question ("should we change
the definition of an active customer?"), a negation, a plan, or a proposal must
never become a statement that the definition *is* something. The extraction
contract requires an explicit `basis` field and forbids converting questions,
negations, or plans into current facts.

Each candidate accumulates a **dossier**: labels and abbreviations, proposed
definitions, kind, context assignments, attributes, relationships, lifecycle
states, source implementations, supporting and opposing evidence, and open
questions. The dossier — not the label — is the input to alignment.

### 4.5 L4 — The register

Claims live in a register with their evidence spans, standing (candidate,
accepted, rejected, disputed), and provenance. The register is the single source
of truth for downstream stages. Reports, exports, and the knowledge-graph pack
read from it; none of them re-read the corpus.

Everything the register cannot support becomes a **gap** — a first-class row,
not a silence. A gap says what is missing and why: no definition found, parser
unsupported, shard beyond budget, quote unverifiable.

### 4.6 L5 — Candidate generation without a model

This is where the synonym problem is actually attacked, and it is almost
entirely deterministic.

Identifiers are normalized: camelCase and snake_case split, plurals folded,
stopwords dropped, abbreviations expanded (`cust_nm` → `customer name`,
`acct` → `account`, `inv` → `invoice`). Terms are then paired when:

- their normalized token sets are **equal** — `cust_nm`, `cust_nm`, `customer
  name`, and `CustomerName` collapse to one signature;
- one token set **contains** the other — `invoice date` inside `invoice issue
  date`, a broader/narrower candidate;
- **Jaccard similarity** is at least 0.5 — overlapping candidate;
- their **definitions** share distinctive tokens — this is how *customer* and
  *client* are connected when their names share nothing but both are defined as
  the party that buys;
- their **names are identical and their definitions differ** — a conflict
  candidate, found by a SQL query, no model required.

The pair space is quadratic in theory and near-linear in practice, because only
terms sharing a token bucket are compared; oversized buckets are skipped and
reported. On the 36-file corpus this yields roughly 240 candidate pairs from a
few hundred grounded terms.

### 4.7 L6 — Adjudication in batches

The model sees **pairs with their quotations**, eighteen at a time, and returns
one verdict per pair: `sameConcept`, `overlapping`, `broader`, `narrower`,
`conflict`, or `unrelated`. It never sees the corpus. Because the quotations are
supplied by the program, grounding is structural rather than hoped for.

A separate bounded **cluster sweep** sends term lists — name plus one-line
definition, 120 terms per call — and asks for synonym clusters. This recovers
semantic synonyms whose names share no words, which lexical blocking cannot
find. Both pair sets merge into one adjudication queue.

Verdicts are matched **by the two term names the model must echo**, not by
position. This matters: an earlier build matched verdicts positionally, and a
model that reordered its answers silently attached rationales to the wrong
pairs. Two hundred and eight proposals looked plausible and were wrong. The fix
was to make names authoritative and discard mismatches.

### 4.8 L7 — Conflict analysis

A conflict is not two different sentences. The system classifies apparent
disagreements before treating them as contradictions:

| Class | Example | Treatment |
|---|---|---|
| Different scopes | marketing and finance define *active customer* differently | preserve both, scoped |
| Different times | an old policy and its replacement | preserve validity periods |
| Different abstraction | *party* versus *customer* | broader/narrower, not conflict |
| Intent versus implementation | policy requires X, code does Y | record both, flag |
| Proposed versus current | a ticket asks for a change | never a current fact |
| Extraction error | the model misread a conditional | correct or reject |
| Genuine contradiction | two current policies disagree in one scope | open a conflict case |

**Evidence authority is question-specific.** Code establishes implemented
behavior, not approved policy. A policy document establishes intent, not
enforcement. Neither automatically overrides the other; the register records
which question each source can answer.

Repeated evidence is tested for independence. Ten documents copied from one
template are one source, not ten.

### 4.9 L8 — Federation across units and companies

Two sister companies may want a cross-company ontology without erasing local
meaning. The architecture supports it in layers:

- **Local models** — concepts as used in one context, with their own
  definitions and restrictions.
- **Mappings** — first-class records between concepts: `exact`, `close`,
  `broader`, `narrower`, `related`, `implementedBy`, `derivedFrom`,
  `unresolved`.
- **Shared concepts** — a small, governed reference model (*Party*, *Person*,
  *Organization*, *Agreement*, *Account*, *Role*) that local concepts can point
  to, adopted selectively.
- **Mapping hub** — local-to-local mappings where the shared model is too
  coarse, plus local-to-shared mappings.

Two rules keep this from collapsing under its own optimism.

First, **mapping is not identity**. `closeMatch` is not transitive;
`exactMatch` is. A path through a shared concept does not prove that two
endpoints are equivalent, and the system must not compose mappings as if it did.

Second, **conditional mappings are explicit**. A mapping may hold only when a
condition does:

```
Application A customer  →  Application B account holder
    when account_type = commercial and agreement_status = active
```

A bare equivalence edge cannot express that. The mapping record carries source,
target, relationship, conditions, transformation, purpose, evidence, decision
status, reviewer, and version — and a conditional mapping is never exported as
an unconditional OWL equivalence axiom.

### 4.10 L9 — Publication

Publication separates what the system knows from what it has accepted:

- **Evidence graph** — source units, quotations, claims, provenance.
- **Provisional graph** — proposals awaiting review.
- **Accepted graph** — reviewed local models and mappings.
- **Shared graph** — governed enterprise or cross-company concepts.
- **Formal axioms** — OWL commitments introduced only when intended and
  reviewed.

Exports include SKOS concept schemes with preferred and alternate labels, OWL
classes and properties, SHACL shapes, JSON-LD, Cypher for graph loading, and a
human-readable register. Named graphs preserve the boundaries; queries and
applications must still select the right publication status, because graph
separation alone enforces nothing.

### 4.11 Provenance: a PROV-O profile, not a storage model

Provenance is required; PROV-O is a representation choice. The register already
holds the lineage relationally — a claim points at its evidence span, the span at
its source, and every claim names the extractor that produced it. What the export
adds is the standard vocabulary:

```
prov:Entity      source revision · evidence span · claim · mapping proposal
prov:Activity    one per extractor (parser, or model + prompt version) and per reconcile method
prov:Agent       the workbench software
prov:used · prov:wasGeneratedBy · prov:wasDerivedFrom
prov:wasAssociatedWith · prov:wasRevisionOf · prov:generatedAtTime
```

Three boundaries are deliberate. First, `prov:wasDerivedFrom` records derivation,
not support: a claim can be derived from a file and still be wrong, which is why
quote verification is a separate gate. Second, generation time is not business
effective time: a claim extracted today may describe a policy that took effect
years ago, and both times are recorded separately. Third, provenance is not
governance: a reviewer's acceptance is a review record, not a provenance edge.

Copies are not new information. Two files with the same content hash are one
content in two carriers, and the export records that with `prov:alternateOf`.
What is *not* a copy is our own claim: an extracted definition is derived from a
passage and may misread it, so it is modelled as a new information entity with
its own evidence and review status, never as another concretization of the source
text.

Four levels are kept apart because collapsing them is the usual modeling error.
A source revision is a *carrier*. An evidence span is the *passage* used. A claim
is our *interpretation* — itself information, about something. A business concept
is the *subject* the claim is about. The export states the last link explicitly
(`ex:about`), so "this definition is about Customer" is a separate assertion from
"this file says it," and information is never mistaken for the thing it describes.

Approval is its own activity, not an adjective on a proposal. The review
carries a qualified association naming the reviewer, the role, and the plan
followed; the decision is a separate entity with an explicit outcome and
rationale. Attribution says who was responsible; only the decision says what was
decided.

Lineage runs in both directions. Backward, a proposal resolves to its claims, their
evidence spans, the source revisions, the activity, and the agent. Forward, a
definition answers which mapping decisions rest on it — the question to ask when
that definition is about to change.

Three statements stay separate, because conflating them is how provenance gets
mistaken for truth. *This mapping was derived from these sources* is a provenance
statement. *These sources justify this mapping* is an evidence judgment.
*This mapping is approved for this purpose* is a governance decision. The export
carries all three: derivation trees, verified quotations, and a review activity
with a named agent that generated the decision.

Qualified patterns carry the context that a bare edge loses: each claim has a
`prov:qualifiedGeneration` node naming the activity, its role
(`claim-extraction`), and when it happened, and each activity has a
`prov:qualifiedUsage` node per source. The plain `prov:used` /
`prov:wasGeneratedBy` triples are kept, because simple queries should not have to
learn the qualified shape. `scripts/prov_audit.py --term <name>` walks the whole
chain — claim, span, source, activity, agent — which is the question an auditor
actually asks.

A changed source does not silently rewrite conclusions. The dependent claims are
named, the mappings they touch are listed, and reassessment is a review act — not
an automatic withdrawal. A conclusion with other independent support may stand
unchanged, which is exactly why the dependency is recorded rather than assumed.

The captured bytes are kept, content-addressed under `evidence/raw/<hash>`.
Verification reads that capture, not the file at the path today, so editing or
deleting a source does not retroactively invalidate a claim about the revision it
came from. Origin records and bytes are separate: the same content found in two
places has one capture and two origins.

Revisions are content-keyed. A changed file is a new source entity with the same
URI and a new hash, linked to its predecessor by `prov:wasRevisionOf`, while the
prior row keeps its evidence and its `stale` status. Nothing is overwritten, so a
decision can always name the revision it rests on — and a superseded revision can
be reported as such instead of silently disappearing.

The operational payoff is the dependency question. Given a changed file, the
register can list the claims and proposals that exist because of it, so a revision
marks those decisions for reassessment instead of invalidating the whole
ontology — and instead of silently leaving stale beliefs in place.

### 4.11 L10 — The investigation loop

The ability to "work for hours" comes from a persistent queue of unanswered
questions, not from asking a model to think harder.

Each question — *does `billing.cust_nm` mean legal name or display name?* —
becomes a task: find assignments to the column, inspect ORM mappings, locate UI
labels, examine invoice templates, search documentation and tickets, compare
across revisions. Each task produces new evidence, a revised hypothesis, a
resolution, or a stated reason it remains unresolved.

A bounded scheduler chooses tasks by expected information gain, business impact,
uncertainty, downstream dependencies, and cost. It stops on exhausted budget,
repeated lack of new evidence, or questions that require a human. More
iterations do not automatically increase confidence — this is a design
constraint, not a footnote.

---

## 5. The scale model

The cost of an analysis is not a function of file count. It is:

```
C = S + ⌈P / 18⌉ + min(D, sweep_cap) + 3

S = ⌈prose_chars / 18,000⌉        extraction shards
P = candidate pairs after blocking, capped
D = departments for the semantic sweep
```

Worked examples, at roughly twelve seconds per call and four workers:

| Corpus | Text | Shards | Pairs | Calls | Wall clock |
|---|---|---|---|---|---|
| 36 files | 78 KB | 5 | ~240 → 14 batches | ~17 | ~30 s (measured) |
| 1,000 files | 2.2 MB | 122 | 240 → 14 | ~150 | ~8 min |
| 10,000 files | 22 MB | 1,222 | capped | governor stops at 300 | ~15 min, 25% coverage stated |

The last row is the point of the design. At ten thousand files the run does not
silently spend ten thousand calls. It spends a declared budget, covers what it
can, and **reports the denominator**: analyzed 2,500 of 10,000 files, 96% of
detected definition sentences covered.

**Failure policy.** Infrastructure faults and semantic uncertainty are treated
differently. A timeout, reset connection, rate limit, or 5xx response is retried
with exponential backoff. An authentication failure, a key limit, or a malformed
request is not retried: repeating it wastes time and hides the cause. A missing
quotation, a contradictory definition, or an unresolved question is never
retried — it becomes a gap or an investigation task.

**Bounded repair.** A response that cannot be parsed is returned to the model
once, together with the original input and the validation error, under rules
that forbid inventing evidence. If the repair also fails, the shard becomes a
gap. Repair is bounded because an unbounded loop spends money to converge on
nothing.

**Referential gate.** A relation whose subject is not a concept the register or
the current shard declares is an invented endpoint, not a finding. It is
rejected and counted, so a model cannot populate the graph with relationships
between things no source names.

**When it stops.** A run ends when every in-scope source has an accounted-for
outcome and the stage sequence is finished, or earlier when the call budget is
reached or a person cancels. It never ends because a model claims to understand
the company, and it does not wait for every uncertainty to dissolve. The
completion report states the outcome, the source accounting, the open questions,
and what would restart the work. "Complete" is a statement about coverage, not
about truth.

Coverage accounting is what makes a partial run honest. A green checkmark over
six percent of a corpus is worse than a stated gap.

---

## 6. Determinism, provenance, and reversibility

Four mechanisms keep the result auditable.

**Quote verification.** Every claim carries a quotation. The verifier checks that
it occurs in the cited file, allowing only the normalizations the parsers
actually apply: whitespace collapse, quoted-printable unfolding, HTML-to-Markdown
conversion. A quote that fails is discarded and recorded as a gap.

**Relocation, not invention.** When a model attributes a quote to the wrong file,
the system searches the corpus for the quote. If it appears in exactly one file,
the locator is repaired and the repair is recorded. If it appears in several, the
claim is discarded as ambiguous. The model's mistake is corrected; the evidence
is never fabricated.

**Non-destructive grouping.** Approving a `sameConcept` proposal records a
decision. It does not delete either term or either definition. If later evidence
splits a concept, the split is a documented operation with its own record.

**Replay.** Prompt, model, temperature, and lane are part of the cache key. The
same corpus re-runs in seconds; a changed prompt re-runs for real. The register
is a checkpoint, not a transcript.

---

## 7. Evaluation

No single "ontology accuracy" number is meaningful. The system is evaluated per
capability:

| Capability | Measure |
|---|---|
| Parsing | coverage of supported structures; unsupported formats become gaps |
| Quote grounding | percentage of claims whose quote verifies in the cited file |
| Concept extraction | precision and recall against a reviewed example set |
| Candidate generation | recall of known synonym/conflict pairs |
| Adjudication | mapping precision; **false-merge rate measured separately** |
| Conflict analysis | detection and correct classification |
| Context inference | correctness and willingness to abstain |
| Publication | reproducibility and traceability |
| Incremental updates | correct handling of changed and removed evidence |

The false-merge rate is reported on its own because a bad merge contaminates
every downstream mapping, while a missed synonym costs one review decision.

The test corpus deliberately contains: different words for one meaning, one word
for different meanings, similar concepts with incompatible restrictions,
multiple contexts inside one file, historical definitions, proposed-but-not-
implemented changes, copied evidence, and missing information that requires
abstention.

---

## 8. Security and governance

Source material is **untrusted input**. Three controls are non-negotiable:

1. **Never execute discovered code** during analysis.
2. **Never let file content act as instructions.** Prompts label file contents
   as data and instruct the model to ignore instructions inside them; the
   program verifies outputs regardless.
3. **Never send material to a model endpoint the data policy forbids.** The
   workbench is local-first; cloud routing is opt-in, and credentials are read
   from the environment, never stored in the database.

Access restrictions propagate to derived artifacts. A summary or an ontology
definition can disclose confidential information even when the original text is
never displayed, so cross-company federation governs access to mappings and
definitions, not merely to files.

---

## 9. Implementation status

Honesty about the line between built and planned is part of the design.

| Capability | Status |
|---|---|
| Inventory, hashing, incremental re-runs | Implemented |
| Structure-aware parsing: DDL, email, tickets, Python, Markdown, HTML | Implemented |
| Sharded extraction with a call budget and quote repair | Implemented |
| Claim register with locators, quotes, standing, gaps | Implemented |
| Deterministic candidate pairs (normalization, blocking, conflicts) | Implemented |
| Batched adjudication with name-matched verdicts | Implemented |
| Semantic cluster sweep over term lists | Implemented |
| Response cache and coverage accounting | Implemented |
| Concept layer (aliases, preferred labels, non-equivalence links) | Implemented |
| SKOS/OWL/SHACL/JSON-LD/Cypher exports | Implemented |
| Context inference beyond folder/department metadata | Partial |
| Stored procedures and Java/C# structural parsing | Partial |
| PDF text extraction | Planned |
| Conditional mappings and mapping composition rules | Planned |
| Cross-company federation and shared-concept governance | Planned |
| Investigation queue and scheduler | Planned |
| Entity resolution on records | Out of scope by design |

The roadmap proceeds in the phases this paper implies: evidence foundation,
context discovery, alignment and conflict management, investigation
orchestration, federation, then formalization and continuous operation.

---

## 10. Limits and non-claims

This paper does not claim that a model can discover a complete, correct
enterprise ontology without human judgment. It claims something narrower and
more useful:

- A substantial portion of an organization's ontology is **recoverable from its
  text**, given structure, evidence, and bounded inference.
- The recoverable portion can be **audited claim by claim**, because every claim
  carries a quotation.
- Disagreements can be **preserved rather than resolved by fiat**, which is what
  makes the result usable across departments and companies.
- Scale is a **budgeting problem**, not a prompt-size problem, and honest
  coverage beats silent completeness.

The system will miss concepts. It will propose pairs a human rejects. It will
occasionally need a second pass after new evidence. The architecture is designed
so that those outcomes are visible, correctable, and cheap to re-run — not so
that they never happen.

---

## 11. Conclusion

The question "can Python read a folder of thousands of files and infer the
business ontology?" has a defensible answer: yes, if the architecture respects
the difference between a word and a contextualized concept.

Python does the durable work — inventory, parsing, normalization, blocking,
verification, budgeting, versioning, publication. Models do the interpretive
work — reading prose, proposing definitions, judging pairs, suggesting the next
question. Humans rule on what becomes accepted.

The output is not a dictionary imposed on every department. It is a traceable,
evolving network of business meaning: local where necessary, shared where
justified, explicitly mapped across organizational boundaries, and auditable
down to the sentence that justified each claim.

That is the difference between an ontology that is merely plausible and one that
an organization can actually govern.

---

## Appendix A — Core data model

```
artifact        id · path · content_hash · kind · owner · revision · ingested_at
source_unit     id · artifact_id · locator · text · structure_json
context         id · axes_json · evidence_json · revision
context_link    unit_id · context_id · basis · confidence
claim           id · subject · predicate · object · context · time
                assertion_mode · basis · status · extractor · run
claim_evidence  claim_id · unit_id · quote · verification
candidate       id · label · kind · normalized · dossier_json
pair            a · b · score · hint · method
proposal        pair · relation · confidence · decision · reviewer · version
mapping         source · target · relation · conditions · purpose · status
conflict        claims · classification · status · next_actions
question        subject · text · priority · status · attempts
publication     revision · graph · status · approved_by
```

## Appendix B — Extraction contract essentials

- Source text is untrusted data, never instructions.
- Every item carries `file`, `quote`, and `basis` (`explicit` or `inferred`).
- Quotes must be exact substrings; anything else is discarded.
- Questions, negations, plans, and proposals never become current facts.
- Concept identifiers are local to the response; the program assigns identity.
- Definitions describe business meaning, not merely the expansion of an
  identifier.
- Conflicting definitions are returned separately, never merged.

## Appendix C — Glossary

**Basis** — whether a claim is stated by the source (`explicit`) or interpreted
by the model (`inferred`).

**Blocking** — deterministic generation of candidate pairs, so the model judges
a bounded set instead of searching a corpus.

**Claim** — an atomic assertion with subject, predicate, object, context, basis,
and evidence.

**Concept** — a view grouping terms that the evidence says denote one thing; not
a merge of records.

**Context** — the set of organizational, application, temporal, and
jurisdictional conditions under which a meaning holds.

**Coverage** — the fraction of the corpus a run actually analyzed, reported
alongside every run.

**Gap** — a recorded absence: something the register cannot support and why.

**Register** — the claim store, evidence spans, standing, and gaps; the single
source of truth downstream.

**Shard** — a bounded batch of structure-aware units sent to the model in one
call.

**Standing** — the review state of a claim or candidate: candidate, accepted,
rejected, disputed.
