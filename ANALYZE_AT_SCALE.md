# Analyzing thousands of files without one giant prompt

> For the full architecture this paper fits into, see
> [Inferring Business Ontology from Enterprise Text](ONTOLOGY_INFERENCE_WHITEPAPER.md).


**Status:** current · **Audience:** architects/engineers · **Last revised:** 2026-10-20

The question: an ANALYZE run may face hundreds or thousands of files — DDL,
application code, email exports, ticket exports, documents. How should the
analysis be decomposed so it is bounded in calls, honest about coverage, and
still finds the cross-department synonyms and conflicts that make the run worth
doing?

This document answers that with a scored survey of 36 methods, then a composed
design. The scores are engineering judgment, not measurement; they are
reproducible from `scripts/score_methods.py` and the raw table in
`docs/analyze-methods.csv`.

---

## 1. Why one call fails, in numbers

Measured on the shipped corpora:

| Corpus | Text files | Text bytes | Largest file |
|---|---|---|---|
| `demo_corpus/easy` | 7 | 2,898 | 662 B |
| `demo_corpus/multi_unit` | 69 | 30,434 | 7.7 KB |
| `demo_corpus/complex` | 36 | 78,095 | 63 KB |

Three separate limits:

1. **Context.** A single request holds on the order of a few hundred kilobytes
   of text at best. At 2 KB per file, that is roughly 100–300 files. At 1,000
   files the corpus is already two to ten times larger than any one request.
2. **Attention.** Even when the text fits, models attend poorly across a very
   long prompt — the middle of the input is underused. A finding that requires
   holding four departments in mind at once is exactly the finding that gets
   missed.
3. **Blast radius.** One malformed response, one truncation, one timeout, and
   the whole reconciliation stage has produced nothing. There is no partial
   result and nothing to retry but everything.

The current build has the same disease in a different place: LLM per-file
extraction stops after `max_calls` files (default 6). On a 1,000-file corpus
that is **0.6% coverage**, silently.

So the design goal is not "make the prompt bigger". It is:

> Decompose analysis so that **calls grow with the number of candidate
> relations, not the number of files**, every call is small, and the run always
> reports what it covered and what it did not.

A useful early observation: **most of the corpus does not need a model at all.**
DDL is parsed deterministically into tables, columns, keys, and comments. Code
identifiers are parsed deterministically. The model earns its cost on *prose* —
documents, email bodies, ticket text — where a definition is stated in
sentences. Directing the budget there changes the arithmetic substantially.

---

## 2. The rubric

| Criterion | Weight | What a 5 means |
|---|---|---|
| Recall | 0.25 | Finds synonyms and conflicts a careful analyst would find |
| Grounding | 0.20 | Every claim carries a verbatim quote from a named file |
| Cost | 0.15 | Low calls and tokens per 1,000 files |
| Latency | 0.10 | Finishes in minutes, not overnight |
| Scale | 0.15 | Stays bounded as files and terms grow |
| Determinism | 0.05 | Same corpus produces the same candidate set |
| Incremental | 0.05 | Re-running after a small change is cheap |
| Inverse risk | 0.05 | Low implementation and maintenance risk |

Scores are for each method **standing alone**. Section 5 composes the winners;
composition is what the product ships.

---

## 3. The ranked field

| # | Method | Group | Score |
|---|---|---|---|
| 1 | Abbreviation and lexicon expansion | recall | 4.75 |
| 2 | Same-name different-definition conflict detector | conflict | 4.75 |
| 3 | Definition-text blocking | candidates | 4.50 |
| 4 | Ruling cache keyed by normalized pair | cost | 4.50 |
| 5 | Token-budget governor with hard ceiling | cost | 4.50 |
| 6 | Lexical blocking + LLM adjudication | candidates | 4.45 |
| 7 | Incremental analysis by file hash | cost | 4.45 |
| 8 | Coverage accounting (analyzed vs total) | cost | 4.45 |
| 9 | Constrained JSON output | prompt | 4.40 |
| 10 | Register-mediated reduction | reduce | 4.40 |
| 11 | Confidence cascade: rules then LLM for gray zone | cost | 4.40 |
| 12 | Embedding blocking + ANN | candidates | 4.30 |
| 13 | BM25 top-k retrieval per term | candidates | 4.20 |
| 14 | Code identifier usage mining (AST/regex) | recall | 4.20 |
| 15 | MinHash near-duplicate collapse | cost | 4.20 |
| 16 | Structure-aware units (DDL/email/ticket/code) | prompt | 4.15 |
| 17 | Structural DDL signatures (FK/table shape) | candidates | 4.15 |
| 18 | Priority sampling of prose files by yield | cost | 4.15 |
| 19 | Streaming partial results | ops | 4.15 |
| 20 | Schema-shape cross-system matching | candidates | 4.10 |
| 21 | Email thread and header aware extraction | recall | 4.05 |
| 22 | Ticket field and label aware extraction | recall | 4.05 |
| 23 | Parallel workers with adaptive backoff | ops | 4.05 |
| 24 | Multi-file shard packing | prompt | 3.95 |
| 25 | Department/system sweep | recall | 3.90 |
| 26 | Active learning on uncertain pairs | cost | 3.85 |
| 27 | Human queue with LLM pre-ranking | ops | 3.60 |
| 28 | Fixed chunks with overlap | prompt | 3.50 |
| 29 | Graph community detection then per-cluster LLM | reduce | 3.45 |
| 30 | LLM synonym expansion per cluster | recall | 3.45 |
| 31 | Multi-model voting on gray zone | cost | 3.40 |
| 32 | Single mega-prompt | prompt | 3.25 |
| 33 | Fixed chunks, no overlap | prompt | 3.25 |
| 34 | One call per file | prompt | 2.70 |
| 35 | Per-file summary then global synthesis | reduce | 2.35 |
| 36 | Hierarchical tree reduce | reduce | 2.35 |

Raw scores for all eight criteria are in `docs/analyze-methods.csv`.

### What the ranking says

- **Nothing about making prompts bigger wins.** The top ten are almost all about
  *deciding what to compare* and *what not to spend a call on*. The two
  prompt-shape methods that survive in the top half (structure-aware units,
  register-mediated reduction) succeed because they reduce what the model sees,
  not because they enlarge it.
- **Deterministic methods beat model methods on this problem.** Abbreviation
  expansion, same-name conflict detection, lexical and definition blocking, and
  schema-shape matching are all pure code, perfectly repeatable, and free. The
  model's job shrinks to *adjudicating* pairs a deterministic pass already found.
- **Cost control is a feature, not an optimization.** Budget governor, coverage
  accounting, cache, and incremental analysis score as high as recall techniques
  because without them a large run is either unaffordable or dishonest.
- **The map-reduce family loses.** Summaries of summaries (per-file summary →
  synthesis; hierarchical tree reduce) score worst: each level throws away the
  quote, and the quote is the product.
- **One call per file scores near the bottom** — worse than it looks, because it
  also scales linearly in cost with nothing to show for files it skipped.

---

## 4. The shortlist, in depth

### 4.1 Structure-aware units (score 4.15) — the unit of work is not a file

Cut on the boundaries the format already has: one DDL statement per unit, one
email message per unit, one ticket record per unit, one top-level code symbol
per unit. A 4 MB mailbox becomes 300 message units; a 200 KB schema becomes 40
table units. Benefits: no quote is ever sliced by an arbitrary character
boundary, a unit that fails can be retried alone, and progress is meaningful.

**Failure mode:** formats with no reliable boundary (free-form prose, malformed
exports) fall back to line-bounded slices, which can still split a definition
across two units. Mitigation: overlap one paragraph, and verify quotes against
the *whole file*, not the unit.

### 4.2 Multi-file shard packing (3.95) + parallel workers (4.05)

Pack many small units into one call up to a character budget: 30 KB of 1 KB
tickets is one call, not thirty. Independent shards run in a small worker pool
(3–4); the model provider is the bottleneck, not the CPU. This is the only
method that makes *thousands of small files* affordable: cost becomes
`total_chars / shard_chars`, not `file_count`.

**Failure mode:** a shard that mixes an unrelated giant file with forty small
ones wastes budget. Mitigation: sort by kind and by size, pack greedily, and
never let one unit exceed the shard budget alone.

### 4.3 Register-mediated reduction (4.40) — the model never re-reads the corpus

After extraction, the corpus has already been reduced to a register: terms,
definitions, tables, columns, each with file, locator, and quote. Downstream
stages consume **that**, never the text again. Measured on the complex corpus:
78 KB of text became a 7.6 KB register digest — a 10× reduction with no loss of
the thing we care about (the quote travels with the term).

**Failure mode:** extraction gaps propagate. A definition the extractor missed
is invisible downstream. Mitigation: extraction reports coverage, and the
register keeps gaps as first-class rows.

### 4.4 Lexical blocking + definition-text blocking (4.45 / 4.50) — the real engine

Instead of asking a model "which terms are the same?", generate candidate pairs
mechanically:

- normalize identifiers: `cust_nm` → `customer name`, camelCase split, plural
  folded, stopwords dropped;
- expand abbreviations from a lexicon (`nm`, `dt`, `amt`, `cust`, `acct`, …);
- pair terms whose normalized token sets are equal, or one contains the other,
  or Jaccard ≥ 0.5;
- pair terms whose **definitions** share distinctive tokens, which catches
  synonyms with different names ("customer" vs "client" both defined as the
  party that buys);
- pair terms with the **same name and different definitions** — these are
  conflicts, and they are found with no model at all.

Cost is `O(Σ|bucket|²)` over token buckets, not `O(n²)` over terms: near-linear
in practice, and buckets above a size threshold are skipped and reported.

**Failure mode:** disjoint vocabulary defeats lexical blocking ("party that buys
goods" vs "buyer of record for billing" share only stopwords). That is what the
semantic sweep in 4.6 is for.

### 4.5 LLM adjudication in fixed batches (part of 4.45)

The model is given **pairs with their quotes** — 18 per call — and returns a
relation and confidence per pair id. It never sees the corpus. Calls become
`ceil(pairs / 18)`: for 240 candidate pairs that is 14 calls regardless of
whether the corpus has 40 files or 4,000. Quotes are supplied by the program, so
grounding is structural rather than hoped for.

**Failure mode:** an adjudicator cannot recover a pair that blocking never
proposed. Mitigation: the semantic sweep (4.6) and a merge of both pair sets.

### 4.6 Department/system sweep (3.90) — bounded semantic recall

Departments are a bounded axis (tens), files are unbounded. One call per
department sends that department's *term list with one-line definitions*
(compact, ~80 terms), asking for synonym clusters and conflicts within it. That
recovers semantic synonyms lexical blocking misses, at a cost capped by the
number of departments, not files. Pairs it discovers are then adjudicated in the
same batch lane.

**Failure mode:** a department with 2,000 terms overflows the sweep prompt, and
cross-department synonyms remain invisible because no sweep spans departments.
Mitigation: chunk the term list, and let the pair lane handle cross-department
merges.

### 4.7 Conflict detector (4.75) — the highest-value cheap win

Same normalized name, materially different definitions, anywhere in the corpus.
No model needed to *find* it; the model only rules on severity. This is the
finding users react to first — two departments disagreeing about "active
customer" — and it costs a SQL query.

**Failure mode:** near-identical definitions differing only in wording produce
noise. Mitigation: compare definition fingerprints, and require a minimum token
difference or let the adjudicator mark it `overlapping`.

### 4.8 Cost, honesty, and repeatability (4.45–4.50)

- **Budget governor**: a hard ceiling on calls for the whole run; when reached,
  the run stops *and says so*.
- **Coverage accounting**: "analyzed 312 of 4,180 prose files (7.5%); 91% of
  detected definition sentences covered". A run that analyzed a sample is fine;
  a run that pretends it analyzed everything is not.
- **Ruling cache**: keyed by normalized pair + prompt version. Re-runs and
  duplicate pairs cost nothing.
- **Incremental by hash**: unchanged files skip extraction; changed files
  re-extract and their old claims are superseded.
- **MinHash collapse**: email threads repeat the same signature block a hundred
  times; collapse near-duplicates before spending a call.

---

## 5. The composed design: layered fan-out

```
L0  inventory + plan            deterministic   shows the plan before spending
L1  structure-aware units       deterministic   DDL stmt · email msg · ticket rec · code symbol
L2  shard map                   LLM  S calls    many units per call, 3-4 workers
L3  register mediation          deterministic   terms + quotes, no corpus
L4  blocking                    deterministic   name · definition · abbreviation · shape
L5  pair adjudication           LLM ⌈P/B⌉ calls pairs with quotes, 18 per call
L6  conflict sweep              det + LLM D     same-name/different-definition + dept sweep
L7  report · export · KG        deterministic   unchanged
```

**Call budget:**

```
C = S + ⌈P / 18⌉ + min(D, sweep_cap) + 3
    S = ⌈prose_chars / shard_chars⌉    shard_chars = 18,000
    P = candidate pairs after blocking, capped by the governor
    D = departments
```

Worked examples, 12 s per call, 4 workers:

| Corpus | Text | S | P (capped 240) | D | Calls | Wall clock |
|---|---|---|---|---|---|---|
| complex (36 files) | 78 KB | 5 | ~60 → 4 | 3 | ~12 | ~1 min |
| 1,000 files | 2.2 MB | 122 | 240 → 14 | 12 | ~150 | ~8 min |
| 10,000 files | 22 MB | 1,222 | 240 → 14 | 20 | governor stops at 300 | ~15 min, 25% coverage stated |

The last row is the point: at 10,000 files the run does **not** silently cost
10,000 calls. It spends a declared budget, covers what it can, and reports the
denominator.

---

## 6. Anti-patterns

| Anti-pattern | Why it fails |
|---|---|
| One call per file | Linear in files, no cross-file context, silent skip past `max_calls` |
| Summarize then summarize again | The quote is lost at the first hop; nothing downstream can be verified |
| Truncate at an arbitrary character count | Splits definitions and quotes; the verifier then rejects good findings |
| All-pairs comparison | Quadratic term growth; unusable at 5,000 terms without blocking |
| "The model will find it" | No deterministic candidate set means no coverage metric and no reproducibility |
| Silent partial runs | A green checkmark over 6% coverage is worse than a stated gap |

---

## 7. What is built, and what this changes

Already in the build: structure-aware DDL/email/ticket parsing, the register with
file + locator + quote, definition claims, the conflict/disagreement table,
SHACL validation, and the report/export/KG tail.

This design replaces the two weak joints:

1. **Extraction** becomes shard-based: many files per call, structure-aware
   units, parallel workers, a hard call budget, per-item file attribution, and
   quote repair when the model mislabels a file.
2. **Reconciliation** becomes blocking + adjudication: candidate pairs are
   generated deterministically with quotes in hand, the model rules on batches
   of 18, conflicts are detected without a model, and every stage reports
   coverage and budget.

The UI consequence is deliberate: the run page shows the **plan** (files, units,
shards, estimated calls) before the money is spent, then live counters for
shards, pairs, and rulings — plus the coverage denominator.
