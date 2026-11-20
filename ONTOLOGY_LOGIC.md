# How the Ledbetter Workbench derives an ontology

This is the software walkthrough, using the Calhoun Industrial Group corpus as the
running example. It describes what the code actually does, not an idealized
architecture.

## 1. The object being built

Ledbetter builds a **type-layer register**, not an instance database:

- classes (tables, dbt models, code classes),
- properties (columns, model columns, code attributes),
- relations (foreign keys, joins, inferred links),
- constraints (primary keys, unique keys, candidate keys, checks),
- value sets (enum values and observed low-cardinality values),
- definitions (prose or comment statements with holders),
- domains (functional scopes),
- dictionary links (public or private senses).

It does **not** resolve rows across systems, merge customer records, or build
an instance graph. That boundary matters for every step below.

## 2. Intake: what is read, and how it is known

`lb ingest` walks the corpus recursively and records one `source` row per file:

```text
kind, uri, display_name, sha256, byte_size, captured_at, status
```

Classification is extension-first, then content sniffing:

- `.sql` → DDL; `.yml/.yaml` → dbt or generic YAML;
- `.md/.txt/.html` → document; `.eml/.mbox` → email;
- `.py/.java/.cs` → code; `.csv/.xlsx` → glossary if the path says glossary;
- `.zip/.tar` → safely expanded; `.pdf/.docx` → document container, later a gap;
- unknown text is sniffed; unknown binary is `unknown`.

Every file is hashed. A changed file creates a new source version; the old one is
not silently overwritten.

## 3. Extraction lanes

### DDL

The DDL parser uses `sqlglot` across dialects (SQLite, Postgres, Oracle, T-SQL,
DuckDB, Spark). For each table it extracts:

- table name, schema, line, comment;
- columns: name, SQL type, nullability, default, comment;
- primary key, foreign keys, unique constraints, unique indexes, checks;
- table role: `entity`, `junction`, `history`, `reference`, `view`.

Each table becomes a **class candidate**. Each column becomes a **property
candidate** with the table/column locator. Each FK becomes a **relation
candidate** with a parent child target. Keys and checks become **constraint**
and **value_set** candidates.

Atlas example:

```text
crm.customer.cust_id       -> Customer.cust_id (property, PK)
crm.customer.cust_nm       -> Customer.cust_nm (property)
erp.sales_order.customer_id -> SalesOrder.customer_id (property, FK)
```

### dbt

A dbt model becomes a class; its columns become properties; descriptions become
definitions; `unique` and `not_null` tests become key/nullability signals.

### Documents

Markdown and HTML are parsed by heading. A definition is a bullet of the form:

```markdown
## Active customer

- **Definition:** A customer with at least one order in the last twelve months.
  Holder: Sales Operations · 2025-03-01
```

The heading is the term; the bold definition is the statement; the holder and
date are captured. **One term per heading** is the supported shape. Multiple
definitions under one heading are treated as competing claims for that term —
which is how the `Active customer` conflict is produced.

### Email

Each `.mbox` is streamed message by message. The extractor looks for
definitional sentences (`X means Y`, `X refers to Y`, `X is defined as Y`),
captures the sender as holder and the message date as assertion time. Quoted
lines (`>`) are intentionally skipped to avoid attributing a forwarded message
to the forwarder.

### Code

Python files are parsed with `ast`: classes, docstrings, enum values, and
comments become candidates with `file:line` locators. Java, C#, and other code
languages are classified as code but currently produce an explicit gap; they
are not fed to the Python parser.

### Tickets and glossaries

Jira JSON is registered as a catalog but has no ticket extractor yet: it becomes
a named gap, not invented claims. CSV/XLSX glossaries are reconciled only through
the explicit `lb glossary` command; they are not silently imported during
`discover`.

## 4. Evidence is the unit of trust

Every candidate gets an `artifact_span`:

```text
source_id, selector_kind, selector, quoted_text
```

Examples:

- DDL: `line_range` or `table_column` with the exact column/comment line;
- prose: line number and the exact sentence;
- email: message id and the sentence;
- profile: `table.column` and a sample-value string.

`provenance PASS` means every candidate has at least one span. A candidate
without a citation is not allowed into the register.

## 5. From tables to an ontology

For Atlas, 30 tables produce:

```text
30 classes, 193 properties, 18 relations,
88 constraints, 59 value sets, 142 definition candidates
```

The register is not a diagram. Each row is a claim:

| Claim | Example |
|---|---|
| Class | `Customer` from `crm.customer` |
| Property | `Customer.cust_nm` |
| Relation | `SalesOrder.customer_id -> Customer.cust_id` |
| Key constraint | `Customer primary key (cust_id)` |
| Value set | `Ticket.status_cd values (new, open, pending, ...)` |
| Definition | `Customer` = "A party that buys Atlas products or services." |

Table roles are inferred structurally: a table with two FKs and no payload is a
junction; a table with status transitions is history; a code-like table is a
reference. This is a proposal, not a law.

## 6. Naming variants: what is what

The matcher does not compare raw strings only. It:

1. expands common abbreviations (`cust` → customer, `nm` → name, `amt` → amount,
   `dt` → date, `qty` → quantity, `job` → project, `value` → amount);
2. splits camelCase and snake_case into tokens;
3. folds warehouse prefixes;
4. scores token overlap plus character similarity;
5. boosts same-table, FK-related, and same-source pairs.

Atlas results at threshold 0.65 include:

```text
ApInvoice.invoicedt  <->  ArInvoice.inv_dt         1.00
ApInvoice.invoicedt  <->  SalesInvoice.invoice_dt  1.00
Customer.cust_id     <->  SalesOrder.customer_id   1.00
Contact.cust_id      <->  SalesInvoice.customer_id 1.00
```

These are **proposals**, not merges. The legacy and canonical columns remain
separate candidates.

## 7. Definitions and conflicts

Definitions are grouped by `term_key`:

- Unicode folded, punctuation collapsed;
- leading articles removed (`an active customer` → `active customer`);
- plurals folded (`customer`/`customers`).

Two definitions with the same key and different text become a `disagreement`.
Atlas has one material conflict:

```text
Active customer:
  Sales Operations — an order in the last 12 months
  Support         — an open support ticket
```

The conflict stays open until a named reviewer rules. Possible rulings include
A governs, B governs, scope partition, supersede, or defer. The losing definition
is never deleted.

## 8. Domains: how the workbench decides where a table belongs

Domain inference requires **at least two independent signal classes**:

1. **Path** — the source lives under `domains/<token>/`;
2. **Declaration** — the file contains a line `Domain: <name>`;
3. **Table membership** — the table's source path token or table prefix agrees.

For Atlas:

```text
domains/crm/schema.sql         path= crm
domains/crm/notes.md           path= crm + declaration "Domain: CRM"
crm.customer                   table membership -> CRM
```

Result: nine inferred domains, with real table membership:

```text
Marketing 5 | HR 5 | Finance 4 | CRM 4 | Support 3
Product 3  | ERP 3 | Warehouse 2 | Shared 1
```

A domain is a **scope claim**, not a folder. It is marked inferred and requires
ratification. One signal alone is not enough.

The current Atlas domains are functional domains (CRM, HR, Finance, etc.). The
business-unit dimension exists in the data (`business_unit_id`) but scoped
domains such as `HR@CAL-RET` are not yet modeled; that is the next domain
feature.

## 9. Data profiling: what the rows add

`lb profile --source-db atlas.db` reads the SQLite data read-only and records,
for every table/column:

- row count, null count, distinct count;
- min and max;
- sample values;
- candidate key (distinct = rows, no nulls);
- low-cardinality value set.

Atlas: **193 columns, 52 candidate keys, 59 low-cardinality value sets**.

The profiler adds candidates:

```text
Customer data key (cust_id)
Ticket.status_cd values (new, open, pending, resolved, closed)
```

The profile is evidence about the data, not a schema truth. A column can be
unique in a sample and not be a key in production.

## 10. Dictionary grounding

Terms come from definitions and class labels. `lb lexicon` tries the public
dictionary first:

- exact lemma, POS `NOUN`;
- candidate senses ranked by definition-token overlap with the public gloss and
  microgloss;
- multiword terms need a higher overlap than single words;
- if a sense passes, the public `entry_id` and `canonical_id` are snapshotted;
- if no sense passes, a **private** entry is minted in the organization namespace;
- if there is no definition at all, the term becomes a **ghost**.

Atlas result:

```text
39 terms | 12 public | 12 private | 15 ghost
```

Examples:

```text
Customer        en.customer.who_pays.noun.wordnet
Invoice         en.invoice.bill_commercial.noun.wiktionary
Warehouse       en.warehouse.physical_stocking_location.noun.atlas
Active customer en.active_customer.least_one_order.noun.atlas
```

A public link is a proposal, not an enterprise definition. `Inventory` is a
useful warning: the selected public sense was `shop_that_has`, which is close to
"merchandise a shop has" but not the enterprise "quantity on hand." The link is
marked proposed and can be rejected.

## 11. Order of operations

```text
ingest         register and hash sources
discover       parse DDL/docs/email/code, build candidates, conflicts, domains
profile        read rows, derive candidate keys and value sets
lexicon        link terms to public/private entries, create ghosts
report         register, coverage, gaps
export         SKOS / RDFS / OWL / RDF/XML / SHACL / Cypher / SQLite / JSON-LD / N-Triples / CSV / XLSX
validate       SHACL conformance
```

A second `discover` rebuilds candidates and clears derived profile data; the
lexicon tables persist, so the dictionary coverage survives the re-run. Profile
again after discover if you need the data-derived candidates.

## 12. What the logic does not do

- It does not resolve instances or merge records across systems.
- It does not align a requirement to a candidate (SOAM); that is a separate
  decision layer.
- It does not infer a full class hierarchy from table names.
- It does not treat a public dictionary gloss as an enterprise definition.
- It does not claim a candidate is true because it is well-formed.

The output is a governed proposal set: every row citable, every conflict open,
every gap named.
