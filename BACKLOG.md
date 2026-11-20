# Backlog

The honest list. **Status as of 0.2.0.** Items are ordered by what would change a
reviewer's decision to rely on the workbench, not by what is easy.

## Fixed in this cycle (for the record)

Engine and registry: concept promotion (was missing entirely), predicate naming,
taxonomy correctness (copular and identifier links rejected), case-insensitive
hierarchy resolution, deprecated terms hidden from active views, `owl:hasKey`
identity criteria, logical consistency checking, `sh:in` as a valid RDF list,
SKOS top-concept semantics, OWL axioms, RDFS hierarchy, Dublin Core + DCAT/VoID
metadata.

Reviewer flow: Relationships became a review queue with bulk decisions; concept
pages can accept/reject/deprecate; the Ontology page has bulk actions for all
three kinds; Run states which model will run; model setup has a status panel and
a bounded connection test; the shell says when the semantic layer is off.

Defects found and fixed: concept page 500 (store used after close), workspace
switcher accepting phantom names, unknown competency question 500, 90-second
connection test, stray decorator registering welcome as POST, `lb start`
ignoring `--db`, ontology mining with no provider, dangling OWL subclass IRIs,
5-second SQLite lock.

Repository and docs: internal transcript and generated artifacts removed, README
rewritten, design-era docs labelled historical, every verified doc inaccuracy
corrected (commands that fail, wrong flag order, wrong counts), security policy,
testing strategy, contract reference.

## Open — credibility

1. **Evaluation is narrow, not absent.** Two gold files exist and the numbers are
   in the README, but they are small corpora and the deterministic lane only. The
   next step is a gold ontology for `complex` and a measured comparison of the
   model lane against the same gold.
2. **The LLM path is not under test.** The plumbing is tested with canned
   responses; the provider path is not. A recorded-response replay fixture would
   cover sharding, retries, JSON repair, and quote rejection without network.
3. **Linux CI is unverified.** The workflow now runs windows-latest and
   ubuntu-latest; the Linux result has never been observed locally.
4. **Load is untested beyond ~25k rows.** No timing budget, no memory profile, no
   statement about what happens at 1M rows.
5. **Crash safety is untested.** Cancellation exists; killing a process mid-write
   is not exercised. A WAL-mode check and a kill test would close this.

## Open — product

6. **The demo register is a blend of corpora**, and 55 of its concepts were
   auto-promoted and never reviewed. It is honest (provenance shows it) but it is
   not a showcase of curated work.
7. **No pagination on ontology lists.** Fine at 60 concepts; painful at 5,000.
8. **Nav is 30 links with no command palette.**
9. **No in-app key entry.** Deliberate: the key stays in the environment. A
   desktop user must run `setx`.
10. **Entity resolution on records is out of scope** (record linkage, not
    ontology). Documented, not solved.
11. **Export depth**: OWL carries cardinality, identity, transitivity, evidenced
    inverses, and an OWL 2 RL claim. Still absent: property chains (no evidence),
    `rdfs:subPropertyOf`, and SHACL conditional (`sh:or`) rules — deliberate until
    the evidence supports the assumptions those axioms make.

## Open issues after the pre-release audit

Closed in this pass: atomic exports (a failed export no longer publishes a partial
bundle), complete SQLite projection (concepts, predicates, rules, instances,
edges, axioms), instance standing (observed vs inferred), SKOS label-collision
loss declared, guardrail shapes targeting the ontology's own class IRIs, invalid
IRIs from labels containing spaces, cross-artifact agreement tests.

Still open, honestly:

1. **The knowledge-graph projection uses a different IRI scheme** (`onto/…`)
   from the ontology (`ontology#…`). Same register, two namespaces, so a join
   across `graph.ttl` and `ontology-candidate.ttl` needs a mapping. Unify or
   document the mapping before recommending the KG for integration.
2. **Guardrail shapes use real class targets but synthetic property paths**
   (`<subject>_value`). They validate the guardrail instance graph, not the OWL
   ABox. Compiling them to real column properties is the next step.
3. **CI has never run on Linux.** The workflow is Windows + Ubuntu, but every
   test run here is Windows; registry lookups and path assumptions are the likely
   first failures.
4. **Model-lane numbers are a single measurement.** They vary by model and run;
   the deterministic lane is reproducible, the model lane is a sample.
5. **Gold corpora are small and self-authored.** `easy`, `conglomerate`, and
   `hostile` are honest but not independent; blind, third-party gold is the real
   test.
6. **Instances carry labels and links, not property values.** The ABox answers
   "what relates to what", not "what is the amount".
7. **No upper-ontology commitment** (four disjoint kinds with criteria, not BFO
   or DOLCE), and no OWL 2 DL/EL claim — RL only, checked.

## Open — test strength

15. **Mutation testing.** No measure of whether the suite would catch a subtle
    behaviour change. A handful of seeded mutations (flip a threshold, drop a
    guard) would show which assertions are decorative.
16. **Fuzzing the parsers.** Inputs have been hand-crafted, not generated.
    Hypothesis-style fuzzing over DDL/CSV/JSON would find crashes faster than
    another manual pass.

## Open — polish

12. Coverage below 80%: `start.py` (60%), `mine.py` (70%), `glossary.py` (73%),
    `emailx.py` (74%), `provenance.py` (76%), `review_ops.py` (77%).
13. `PRODUCT_MAP.md`, `ROADMAP.md`, and `CHARTER.md` are marked current but read
    partly as history; reclassify or refresh.
14. No measurements in the README beyond the test count.

## What "done" would mean

Not "no backlog". It would mean: a published evaluation with numbers, CI green on
both platforms, a load test with a stated budget, and a demo register a reviewer
curated end to end. Until then the honest claim is the one in CAPABILITIES: a
candidate ontology, assembled with proof, for a reviewer to ratify.
