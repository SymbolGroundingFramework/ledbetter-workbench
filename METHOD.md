# How the Workbench infers an ontology

**Status:** current · **Audience:** everyone · **Last revised:** 2026-11-11

The method is smaller than the machinery around it. In one sentence:

> Read the files, keep the evidence, work out where each meaning applies, and
> compare meanings without assuming that matching words mean matching concepts.

Everything else — sharding, budgets, retries, provenance, exports — exists to make
that sentence hold at scale without inventing anything.

## In plain language

Think of a 50,000-piece jigsaw. The system never spreads every piece on one table.
Python sorts and indexes the pieces; the model reads small groups and writes down
what it thinks each one shows. The database is the working memory.

1. **Sort the pieces.** Every file gets a kind, a content hash, and a scope from
   `scope.yaml` or the folder convention. Unknown origin stays unknown.
2. **Read small, meaningful pieces.** One table, one method, one email message,
   one ticket, one document section — each keeps its address in the file.
3. **Write an evidence card.** For each useful discovery: the term, what it seems
   to mean, the exact sentence that says so, and what is still unknown. In the
   product these are *claims* with a quote, a file, and a line.
4. **Assemble small pictures.** Cards gather per application or department. They
   are not mixed yet: the same word can mean different things in two applications.
5. **Test whether the small pictures connect.** Compare definitions and rules, not
   spellings. One pair may be the same concept, another two different roles, a
   third simply undecided.
6. **Ask specific questions.** A pair that cannot be settled becomes a question on
   **Open questions**, with the files that failed to answer it. Searching for the
   missing evidence is a human step today; the queue keeps it from being lost.
7. **Show the map and the doubts.** Concepts, conflicts, gaps, and exports — each
   connection traceable to the sentence behind it.

**Why it is not an ordinary jigsaw:** the company puzzle may hold several pictures,
old and new versions, duplicate pieces, missing pieces, and pieces that genuinely
contradict each other. So the system must be able to say *these fit*, *these belong
to different pictures*, or *I cannot tell yet* — and mean each one.

| Python organizes | The model interprets |
|---|---|
| finds and reads files, keeps structure | proposes what a passage means |
| stores evidence, locates quotes | names concepts, rules, relationships |
| searches, compares, tracks questions | compares meanings across contexts |
| verifies references, manages the run | proposes connections for review |

**One section is enough to be useful.** Reconstructing how contracts, customers,
accounts, and payments connect — with evidence and honest gaps — is already a
result. The whole puzzle is not the first milestone.

## The six steps

| Step | What happens | Where it lives |
|---|---|---|
| 1. Collect and record origin | Walk the folder, hash every file, detect its kind, and read the nearest `scope.yaml` for system and department. Unchanged files are recognized; changed files become new revisions. | `/sources`, `lb ingest` |
| 2. Read with structure | DDL becomes tables, columns, keys, and comments; email becomes messages with headers; Markdown becomes headings and definitional sentences; Python becomes classes and docstrings; tickets and JSON keep their fields. Structure is never thrown away for plain text. | deterministic parsers |
| 3. Ask what each piece means | One bounded request per shard: concepts, definitions, relations — each with an exact quotation, a `basis` (explicit or inferred), and framing (stated, policy, implemented, proposed). A failed or malformed answer is a gap, never a fabrication. | `/run`, `lb discover` |
| 4. Build local meanings first | Claims accumulate in the register with their file, locator, quote, and scope. The same label with two definitions stays two claims. Nothing is merged across contexts at this stage. | `/candidates`, `/glossary` |
| 5. Compare meanings | Candidate pairs are generated deterministically (identifier normalization, abbreviation expansion, definition overlap, same-name/different-definition), then the model rules on small batches with the quotes in hand. | `/reconciliation` |
| 6. Review, publish, investigate | A human accepts, rejects, marks the pair **distinct**, or records it **unresolved**. The last two are findings, not failures: a reviewed non-equivalence is as useful as a reviewed equivalence. Accepted results are grouped into concepts with aliases and exported as SKOS/OWL/SHACL/JSON-LD with PROV-O lineage. | `/concepts`, `/export` |

The five operations, if you prefer verbs: **INGEST → EXTRACT → GROUP → COMPARE →
REVIEW**. The infrastructure supports them; it is not the method.

## Should departments and business units use separate folders?

**Yes, when the ownership is known** — and the workbench already reads that
convention. A folder is a context hint, not a definition.

```text
dropzone/
  corpus.yaml                          # group (optional)
  systems/
    northline/                         # business unit / sister company
      scope.yaml
      departments/
        finance/
          scope.yaml                   # department
          schema/ documents/ email/ code/ tickets/
        sales/
          scope.yaml
          ...
  unknown_origin/                      # files with no known owner
```

Resolution rules, in order:

1. **Nearest `scope.yaml` wins.** Its `system` and `department` become the file's
   scope. A manifest without `kind` is still honored if it names either field.
2. **Path convention is the fallback.** `systems/<unit>/departments/<dept>/` is
   read directly, with no manifest required.
3. **Root name is the last resort**, so an unorganized folder still ingests.

Manifests are metadata, not corpus: they are not registered as source files.
`unknown_origin/` is a legitimate place to put files whose ownership is unclear;
they get the root scope and are flagged as undeclared.

### What a folder does not prove

> Folder location describes where a file belongs or came from. Its contents
> determine which meanings it describes.

One integration document written by finance can describe the CRM, billing, and
contracts models at once. That is why scope is attached to claims and can be
refined later, and why the same paragraph can support two different contexts.
Do not copy a shared document into five folders to associate it with five
departments; keep one source record and let the evidence carry the associations.

## A small worked example

```text
contracts/terms.md     "A client is an organization with a signed service agreement."
billing/schema.sql     CREATE TABLE customer (... cust_nm ...)
billing/Customer.cs    maps cust_nm to LegalName
```

What the workbench should derive, in order:

1. Contracts has a local concept, *client*, with a quoted definition.
2. Billing has a physical field, `cust_nm`. That is an implementation element,
   not yet a business definition.
3. Code supports reading `cust_nm` as a legal-name property.
4. The evidence does **not** establish that billing's customer and contracts'
   client are one concept. That remains a proposal for review.
5. A focused question — "is `cust_nm` a legal name or a display name?" — is the
   right output when the evidence stops short.

Step 4 is the point. A convincing answer is not the same as a supported one.

## What the method refuses to do

- Invent a definition for an identifier because it looks like an abbreviation.
- Merge two concepts because a mapping was proposed, or because a model was
  confident.
- Treat a ticket request as implemented behavior, or an email quotation as
  independent confirmation.
- Silence a gap, a failed parse, or an unanalyzed shard.
- Claim coverage it did not achieve.

## Where to read more

- [Inferring business ontology](ONTOLOGY_INFERENCE_WHITEPAPER.md) — the full
  architecture and its limits.
- [Ingestion layout](INGEST_LAYOUT.md) — manifest schema and folder conventions.
- [Analyzing thousands of files](ANALYZE_AT_SCALE.md) — why the work is sharded
  and what it costs.
- [Semantic benchmark](SEMANTIC_BENCHMARK.md) — the cases that prove the method,
  and the ones it still gets wrong.
