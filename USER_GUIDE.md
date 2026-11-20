# Ledbetter Workbench — user guide

**Files in. Model out.** A local-first workbench that finds the ontology a company
already has in its schemas, documents, email, code, tickets, and glossaries —
then helps a named human govern it.

This guide is for the person running it and the people reviewing its output.
For build status and evidence, see [README.md](README.md) and
[ACCEPTANCE.md](ACCEPTANCE.md).

---

## 1. What it does — and what it refuses to do

**It does**

- register a corpus and hash every file;
- extract candidate classes, properties, relations, constraints, definitions,
  conflicts, stewards, and domains;
- keep a source, a locator, and an exact quote on every candidate;
- surface disagreements instead of merging them;
- record rulings, actors, review events, and alignment mappings;
- project the result to SKOS, RDFS, OWL, RDF/XML, SHACL, Cypher, SQLite, JSON-LD, N-Triples, CSV, XLSX;
- declare what each projection dropped.

**It does not**

- decide which definition is *true*, or compute a probability that one is
  correct. It shows the competing claims, their holders, dates, and evidence,
  and waits for a named human to rule;
- connect to live systems, hold credentials, or fetch anything. The corpus is
  files the customer supplies;
- reason over OWL. It exports a module for an external reasoner;
- assign a term to a department automatically. Domains are proposals with
  evidence, not facts.

**On "which version is more probably correct?"** The software does not answer
that. It answers *what the competing versions are, who holds them, when they
were asserted, and what sentence supports each*. A reviewer can then choose
**A governs**, **B governs**, **supersede** (later version wins, earlier keeps
`valid_until`), **scope-partition**, **split**, or **defer**. Recency is applied
only when the reviewer chooses supersede.

---

## 2. Install

**Option A — source (recommended for development)**

```powershell
cd C:\ledbetter
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
lb --version
```

Without installing, prefix commands with `py -3.12 -m ledbetter`.

**Option B — packaged executable**

```powershell
.\build_exe.ps1
.\dist\lb\lb.exe --version
```

The one-folder build bundles templates, `schema.sql`, and the LLM wrapper. It
still writes its store and outputs next to wherever you run it.

---

## 3. First run

```powershell
lb demo
```

This seeds a bundled three-table demo (customer, order, product), runs discovery,
and writes reports to `out/demo`. To use a real corpus:

```powershell
lb --db studio.db init
lb ingest corpus/harborline
lb discover --out out
lb report --out out
```

`corpus/atlas/` is the largest fixture: 30 tables, ~191,000 rows, eight
functional systems, six business units, and documents, code, email, and tickets.
`corpus/ridgeline/` is the 54-table civil-contractor fixture for a harder
schema-only run.

You now have:

| File | What it is |
|---|---|
| `studio.db` | the claim register (SQLite) |
| `out/register.yaml` / `.json` | every candidate with source, locator, quote |
| `out/coverage.md` | roles, counts, provenance PASS/FAIL |
| `out/gap-report.md` | what could not be determined |
| `out/run.json` | run manifest |
| `out/runs/<run_id>/` | immutable snapshot for drift comparison |

`discover` prints a provenance line. A `FAIL` means some candidate lacks a
source, locator, or quote; run with `--strict` in CI to make that exit 2.

---

## 4. Reading the register

Each candidate has:

- **kind** — class, property, relation, constraint, value_set, definition;
- **standing** — candidate → corroborated → accepted, or rejected/superseded;
- **extractor** — `ddl`, `dbt`, `doc`, `email`, `glossary`, `code`, or
  `llm:<model>@<prompt-version>`;
- **evidence** — source file, selector (`table.column`, line, message-id, row),
  and the exact quote.

A definition is a **claim**, not a field. The same term may have several claims.
That is the product working as intended.

---

## 4a. Keys

The DDL parser recognizes:

- inline and table-level **primary keys**, including composite keys;
- inline and named table-level **foreign keys**, including composite keys;
- single-column and table-level **UNIQUE** constraints;
- **`CREATE UNIQUE INDEX`**;
- dbt **`unique`** and **`not_null`** column tests.

Key facts are visible on the candidates, not hidden in the parser:

- a property's definition reads e.g. `Primary key`, `Foreign key -> Parent.a`,
  `Unique key` (comment text is preserved first);
- each table gets a `<Class> primary key` constraint candidate;
- table-level and indexed unique keys get `<Class> unique (col, ...)` candidates;
- each foreign-key column gets a relation candidate.

Composite foreign keys are currently projected as one relation per column; the
pairing itself is not yet represented as a single composite relation.

**Limits:** this is declaration-based. There is no data-profiling pass, so
natural/candidate keys inferred from values (email uniqueness, low-cardinality
codes) are not proposed. Non-unique indexes are ignored.

---

## 5. Conflicts and rulings

```powershell
lb conflicts                 # list all conflict rows (id, term, holders, status)
lb review --list             # same list, open first
lb review <id> --ruling a_governs --actor "D. Okafor" --note "finance owns this"
```

Rulings:

| Ruling | Effect |
|---|---|
| `a_governs` / `b_governs` | winner accepted; loser superseded with `valid_until` |
| `supersede` | later claim wins; earlier keeps `valid_until` |
| `split` | rename to two distinct terms (`--term-a`, `--term-b`) |
| `scope_partition` | both accepted in declared domains (`--scope-a`, `--scope-b`) |
| `defer` | disagreement deferred; claims untouched |

Every ruling writes a review event with actor, rationale, and scope. **Nothing is
deleted.** The losing claim stays visible.

---

## 6. Bulk review

```powershell
lb review --bulk --kind property --standing candidate --dry-run
lb review --bulk --kind property --accept --actor "D. Okafor" --note "batch 1"
```

Use `--reset` to return a candidate to `candidate`. The web Review Queue offers
the same batch operations and an **undo**, implemented as a compensating event.

---

## 7. Domains

```powershell
lb domains
```

A domain is a **scope claim**, not a folder. The workbench proposes a domain
only when **two independent signal classes** agree:

1. the path segment under `domains/<name>/`;
2. an explicit `Domain: <name>` line in a document;
3. a table prefix (`finance_`, `sales_`, …).

Proposals are stored as `status=inferred` with their basis. Tables and candidate
artifacts are attached as memberships; `/domains` links to the candidate list
filtered by that domain. A human may rename, merge, split, reject, or declare a
domain later. The tool does **not** auto-assign terms to departments and does
not author a separate ontology per domain yet.

The Harborline sample now carries four domains — Finance, Sales, Operations,
Support — each with its own notes, table, and candidates.

---

## 7a. Spelling and naming variants

```powershell
lb similar --threshold 0.85 --out out
```

The matcher expands common schema abbreviations (`cust`→customer, `nm`→name,
`addr`→address, `qty`→quantity), strips warehouse prefixes (`fct_`, `dim_`,
`stg_`), and scores token overlap plus string similarity. Context raises a pair:

- same table (`Customer.cust_nm` vs `Customer.customer_name`) +0.05
- FK-related tables +0.03
- same source file +0.02

At the strict default it surfaces true variants: `cust_nm`, `cust_name`,
`custname`, `customer_name`, `customer_nm`, `customername` all canonicalize to
`customer name`. Lower `--threshold` to about `0.65` to include broader/narrower
relations such as `customer` vs `customer_name`.

Identical column names in different tables are treated as join keys, not
variants. Results are proposals in `out/similarity.md`/`.json` and the
`/similarity` page. **Nothing is merged.**

---

## 7b. Column purposes (LLM-assisted)

Name matching alone struggles when the same object is called `cust_id`, `custid`,
`customer_identifier`, `cust_key`, and `customer_key`. The semantic layer uses
the whole table as context:

```powershell
lb semantics --llm --max-tables 10 --out out
```

One LLM call per table. The prompt contains every column plus comments, PK/FK,
and uniqueness notes; the model returns a short business purpose for each
column. Columns that share a purpose become probable matches:

```text
customer identifier   Customer.cust_id  <->  Customer.cust_key
customer identifier   Customer.cust_id  <->  Customer.customer_identifier
customer name         Customer.cust_nm  <->  Customer.customer_name
```

Outputs: `out/column-matches.md`, `out/column-matches.json`, and per-table
purposes stored in `column_purpose` with model and prompt version. The model is
told to name the **business attribute**, not the key role, so `id`/`key`/
`identifier` variants group together.

Purposes are proposals, never merges. A reviewer decides whether two columns
are one concept. The command works without `--llm` to list/report purposes
already stored.

---

## 7c. Data profiling and dictionary grounding

Profile a SQLite data source after discovery:

```powershell
lb profile --source-db corpus/atlas/atlas.db --out out
```

It records row counts, null and distinct counts, min/max, sample values,
candidate keys, and low-cardinality value sets. It adds profile-derived
constraint and value-set candidates; those are evidence, not declared schema.

Ground terms against a public dictionary when one is available:

```powershell
lb lexicon --synapedia C:\synapedia\synapedia.db --namespace atlas --out out
```

Each term becomes one of:

- **public** — a public sense matched with a snapshotted `canonical_id`;
- **private** — a private namespace entry, created only from a local definition;
- **ghost** — seen but not definable; no entry is invented.

The public match is a proposal. Wrong-sense matches stay visible for review; the
namespace and alternatives are recorded. Do not treat a public gloss as an
enterprise definition.

---

## 8. Web UI

```powershell
lb --db studio.db serve --port 8765
# http://127.0.0.1:8765
```

Pages: Overview, Guide, Glossary, Sources, Candidates (with evidence), Domains,
Systems, Conflicts, Review Queue, Alignment, Export, Executive Brief, Settings.

The Sources page accepts a **server-side corpus folder** from a reviewer, offers
**Browse…**, and runs ingest + discover in place. The folder list starts at
**This machine** and shows every drive, so the whole disk is reachable in the
page; a browser cannot open a Windows folder dialog, so the workbench lists
folders itself. For a local demo,
`lb serve --demo` skips the sign-in screen and grants a loopback-only demo admin;
do not use that on a shared host. Settings stores
the default corpus folder, analysis output folder, and export folder next to
`studio.db`; changes take effect immediately. Candidates are paginated with real
totals, and the Export page links every generated artifact for download — even
before the first export manifest exists. On an empty workspace the Overview
explains how to begin instead of showing bare zeros.

Roles:

| Role | Can do |
|---|---|
| anonymous / viewer | read everything |
| reviewer | candidate decisions, bulk review/undo, conflict rulings, alignment mapping, browse folders, ingest |
| admin | everything above plus export, pack write, and folder settings |

Create users from the CLI:

```powershell
$env:LB_PASSWORD = "choose-a-strong-one"
lb --db studio.db user add "D. Okafor" --role reviewer
lb --db studio.db user add "Admin" --role admin
Remove-Item Env:LB_PASSWORD
lb user list
```

Passwords are PBKDF2-hashed; sessions are signed cookies. This is local
http://127.0.0.1 only — no TLS, no SSO.

---

## 9. Alignment

```powershell
lb align init bfo-cco-subset --version 2.0 --iri http://example.org/bfo --authority EA
lb align set <candidate-id> --profile bfo-cco-subset@2.0 \
  --target http://example.org/Entity --match close --status asserted --actor "D. Okafor"
lb align export --profile bfo-cco-subset@2.0 --out out/alignment-pack.yaml
```

Mappings are rows with match strength, status, reviewer, basis, and evidence —
never an implication. Unmapped classes stay unresolved and the pack declares
that loss.

---

## 10. Export, conformance, and drift

```powershell
lb export --out dist [--redact]
lb validate --shapes dist/shapes.ttl --data dist/ontology-candidate.ttl
lb diff out/runs/<a> out/runs/<b> --fail-on drift
lb ci --baseline out/runs/<a> --current out/runs/<b>
```

- `dist/` holds the projections and `loss-report.md`. An empty loss report fails
  the export.
- `lb validate` exits 3 on a SHACL violation; conformance is not truth.
- `lb diff` classifies added/removed/renamed/retyped/definition/standing changes.
  `--fail-on drift` or `--fail-on breaking` controls the exit code.
- `--redact` replaces emails/phones in exported text and declares that quotes
  are no longer verbatim.

---

## 11. LLM assistance (optional)

```powershell
# local llama.cpp, Qwen 3.8 27B (default)
lb discover --llm --llm-source qwen --llm-max-calls 6

# any other alias the local server exposes
lb discover --llm --llm-source llamacpp --llm-model Llama-3.2-3B

# OpenRouter (needs a working key)
lb discover --llm --llm-source cloud --llm-model deepseek/deepseek-v4.1-flash-1017
```

`--llm-source` chooses the route: `qwen`/`llamacpp` (local llama.cpp at
`127.0.0.1:8080`), `local` (Ollama at `127.0.0.1:11434`), `cloud`
(OpenRouter), `mercury` (OpenRouter registry key). `--llm-model` overrides the
model/alias. Every proposal must carry a quote found verbatim in the source;
otherwise it is rejected and counted. LLM candidates never leave
`standing=candidate` without a human.

### Tested routes

| Route | Model | Result |
|---|---|---|
| local llama.cpp | Qwen3.8-27B | worked: 2 definitions, 3 concepts, 6 relations on one code file |
| local llama.cpp | Llama-3.2-3B (2 GB Q4) | worked: 9 concepts, 17 quote-rejected, 1 malformed JSON on two docs |
| OpenRouter | deepseek/deepseek-v4.1-flash-1017 | worked: 2 definitions, 1 concept, 6 relations |
| OpenRouter | xiaomi/mimo-v2.6-flash | worked: 2 definitions, 1 concept, 5 relations |

The OpenRouter key is never stored by the workbench. It is read from
`OPENROUTER_KEY` (or `OPENROUTER_API_KEY`), in this order:

1. the process environment;
2. the user's persistent environment (`HKCU\Environment`), which is where
   `setx` writes on Windows;
3. the machine environment
   (`HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`).

Resolution runs at every analysis, not at startup, so a key set while the
workbench is running is picked up on the next run without a restart. Settings
shows which layer supplied it and only its last four characters. A key saved by
an earlier build is deleted the first time the settings are read.

The wrapper itself also falls back to `MERCURY_KEY` and the Windows registry
`SOFTWARE\MercuryLabs\MERCURY_KEY`. The DSH process does not inherit the user
shell's environment, so a cloud run started inside DSH must set
`OPENROUTER_KEY` explicitly; running `lb` from the user's own terminal picks it
up automatically.

The wrapper is the only LLM egress point — no other code path calls a provider.
Its call ledger (`llm_calls.jsonl`) records the SHA-256 of each prompt and
response, plus model, temperature, and latency. It never records the key, and
a hash cannot be turned back into the text.

Provider aliases: `openrouter`→cloud, `ollama`→local, `llamacpp`→qwen.
Set `LEDBETTER_LLM_SOURCE=cloud` (or `openrouter`) to make OpenRouter the
default for this shell; `LEDBETTER_LLM_SOURCE=ollama` for a local Ollama default.
Without the variable, `--llm` uses the local llama.cpp server.

OpenRouter is the recommended cloud gateway for companies that permit egress.
Ollama and llama.cpp are first-class alternatives for air-gapped deployments;
the same `llm_wrapper.py` handles all three, and quote validation is identical
on every route.

Local model files live in `C:\llama.cpp`; `llama_serve.bat` launches Qwen on
port 8080. For another GGUF, start `llama-server` with a distinct `--alias` on
the same port and pass that alias to `--llm-model`. Ollama is supported by the
wrapper but is not installed on this machine.

---

## 12. Privacy and data handling

- `lb privacy` reports masked counts of emails/phones per source.
- No telemetry, no network calls except the opt-in LLM route.
- The corpus and `studio.db` stay wherever you put them. Back up both.
- `--redact` is a projection-time measure, not a guarantee that the store is
  PII-free.

---

## 12a. Large corpora

- **Folder trees** are walked recursively; hidden/VCS/cache directories are skipped.
- **ZIP, TAR, TGZ, TAR.BZ2, TAR.XZ** are expanded into `.corpus_cache/<archive-hash>/`.
  Members are registered as `archive.zip/path/file.sql`; path traversal is rejected;
  each member is capped at 512 MB and the archive at 4 GB uncompressed.
- **MBOX is streamed message by message**; it is never read as one string. A
  ten-year mailbox still costs one claim insert per matching message, but memory
  stays bounded by a single message.
- **Single text files over 64 MB** are refused with a gap item. Split the file or
  supply page-sized exports.
- **LLM input is capped at 24,000 characters per source**, with a gap when
  truncated. The LLM does not yet chunk long documents.
- **Downstream reports** (`register`, `coverage`, `export`) still materialize the
  full candidate set in memory. For very large corpora, run per department or per
  year into separate stores; there is no restart or progress UI yet.

Confluence exports work best as Markdown page-per-file, or as a ZIP of those
files. DOCX/PDF/HTML extraction is not implemented yet.

---

## 13. Common problems

| Symptom | Cause / fix |
|---|---|
| `unsupported SQL dialect` gap | the DDL used syntax no configured dialect parsed; convert or inspect the gap report |
| definitions not found | the prose extractor expects headings + bullets with `Holder:` lines, or `X means/refers to …` sentences |
| no domains | a token needs two independent signal classes; add a path, a `Domain:` line, or a prefixed table |
| `lb serve` refuses writes | no user signed in, or role too low |
| LLM 403 | OpenRouter key limit; use `--llm-source qwen` |

---

## 14. What is still missing

CSV profiling, per-domain ontology authoring, alignment auto-proposal, SSO/TLS,
and a SHACL instance lane. The register is honest about gaps; the roadmap in
[README.md](README.md) tracks these.
