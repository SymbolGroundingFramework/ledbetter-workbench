# Case study: from 191,323 rows to a governed ontology

**Calhoun Industrial Group** is a fictional, multi-unit industrial company. It has
six operating units, eight functional systems, thirty tables, and a naming
problem that any real enterprise would recognize.

This is the end-to-end record of running the Ledbetter Workbench against it.

## The cast

| System | Domain | What it owns |
|---|---|---|
| CRM | CRM | customer, contact, lead, opportunity |
| ERP | ERP | sales_order, order_line, sales_invoice |
| Product master | Product | product_category, product, supplier |
| Warehouse | Warehouse | warehouse, inventory |
| HRIS | HR | department, position, employee, payroll_run, time_off |
| Marketing | Marketing | campaign, segment, campaign_member, email_event, web_visit |
| Service desk | Support | sla_policy, ticket, interaction |
| Finance | Finance | cost_center, gl_entry, ap_invoice, ar_invoice |

The shared core has one `business_unit` dimension. The units are CAL-IND,
CAL-RET, CAL-SVC, CAL-LOG, CAL-ENE, and CAL-DIG.

The same customer is called `cust_nm` in CRM, `customer_name` in ERP,
`client_name` in marketing, and `account_name` in support. The same invoice date
is `invoice_dt` in ERP, `invoicedt` in AP, and `inv_dt` in AR. The same quantity
is `qty` on an order line and `qty_on_hand` in inventory.

None of that is unusual. That is the point.

## The corpus

`corpus/atlas/` contains:

- a SQLite database with **191,323 rows** across **30 tables**;
- nine PostgreSQL-style schema files, one per domain plus shared;
- fourteen documents, including company overview, customer/marketing, finance,
  HR/warehouse/product, and domain notes;
- three email threads: customer naming, active customer, invoice dates;
- a Jira-style ticket export;
- Python, Java, and C# code excerpts;
- a glossary, sample CSVs, and a deterministic generator.

The generator seeds `random(42)`, so the rows are reproducible.

## First pass: ingest and discover

```text
36 files registered
30 tables | 530 candidates | 26 definitions | 1 conflict | 23 gaps
provenance PASS (530/530 cited)
```

The 530 candidates break down as:

```text
30 classes
193 properties
18 relations
88 constraints
59 value sets
142 definition candidates
```

Every candidate carries a source, a locator, and a quote. Nothing is admitted
without a citation.

## What the machine saw

### CRM

`crm.customer` becomes `Customer`; `cust_id` is the primary key; `cust_nm` is a
property; `business_unit_id` is an FK to the shared unit. `contact`, `lead`, and
`opportunity` become classes with their own keys and relations.

### ERP

`sales_order`, `order_line`, and `sales_invoice` become classes. The order-to-line
relation is a junction-to-detail relation; the invoice-to-order relation is a
reference. `invoice_dt` is a property with a date name that does not match its
AP and AR siblings.

### Product, warehouse, HR, marketing, support, finance

The product master yields `ProductCategory`, `Product`, and `Supplier`. Warehouse
yields `Warehouse` and `Inventory` with a composite unique key. HR yields
`Department`, `Position`, `Employee`, `PayrollRun`, and `TimeOff`. Marketing
yields campaigns, segments, members, email events, and web visits. Support
yields SLA, ticket, and interaction. Finance yields cost centers, GL entries, AP,
and AR.

## Domains

The workbench inferred **nine domains**, each with real table membership:

| Domain | Tables | Basis |
|---|---:|---|
| Marketing | 5 | path, declaration, table |
| HR | 5 | path, declaration, table |
| Finance | 4 | path, declaration, table |
| CRM | 4 | path, declaration, table |
| Support | 3 | path, declaration, table |
| Product | 3 | path, declaration, table |
| ERP | 3 | path, declaration, table |
| Warehouse | 2 | path, declaration, table |
| Shared | 1 | path, declaration, table |

A domain is accepted only when at least two independent signal classes agree:
the source path under `domains/<name>/`, a `Domain:` declaration, and table
membership through the same path. One signal alone is not enough.

This is a **functional** domain map. The business-unit dimension is in the data,
but scoped domains such as `HR@CAL-RET` are not modeled yet. That is the next
domain feature, not a claim this run makes.

## Naming drift

The identifier matcher found **30 candidate pairs** at threshold 0.65. The
clearest examples:

```text
ApInvoice.invoicedt  <->  ArInvoice.inv_dt          1.00
ApInvoice.invoicedt  <->  SalesInvoice.invoice_dt   1.00
ArInvoice.inv_dt     <->  SalesInvoice.invoice_dt   1.00
Customer.cust_id     <->  SalesOrder.customer_id    1.00
Contact.cust_id      <->  SalesInvoice.customer_id  1.00
```

These are proposals. The register still contains both `cust_nm` and
`customer_name`; neither is renamed. That is deliberate: a wrong merge is worse
than a visible variant.

## One conflict

The prose layer found one material disagreement:

```text
Active customer
  Sales Operations: a customer with an order in the last 12 months
  Support:         a customer with an open support ticket
```

It stays open. The workbench can rule A governs, B governs, split by scope,
supersede, or defer. It does not average the definitions.

The customer-name variants are not a conflict because they are different terms
with the same meaning; they are similarity proposals, not competing definitions.

## Data profile

`lb profile --source-db corpus/atlas/atlas.db` read the rows read-only:

```text
30 tables | 193 columns
52 candidate keys
59 low-cardinality value sets
```

It added **52 key candidates** and **41 new value-set candidates**. Examples:

```text
Customer data key (cust_id)
Ticket.status_cd values (new, open, pending, resolved, closed)
Campaign.channel_cd values (email, paid_search, social, event, webinar)
```

Some candidate keys are noisy: a lookup table with six rows can make every
column look unique. The profile is evidence, not a schema truth.

## Dictionary grounding

After the first pass, the lexicon layer took the 39 material terms and tried the
public dictionary:

```text
39 terms | 12 public | 12 private | 15 ghost
```

Examples:

```text
Customer          en.customer.who_pays.noun.wordnet
Invoice           en.invoice.bill_commercial.noun.wiktionary
Warehouse         en.warehouse.physical_stocking_location.noun.atlas
Active customer   en.active_customer.least_one_order.noun.atlas
Product category  en.product_category.merchandising_reporting_products.noun.atlas
```

The private namespace is `atlas`. A private entry exists only when there is a
local definition. A term with no definition — `ApInvoice`, `Ticket`, `Lead` — is
a **ghost**, not an invented sense.

The public matches are not all good. `Inventory` linked to the WordNet sense
`shop_that_has`, which is closer to "merchandise a shop has" than to "quantity on
hand." The link is marked `proposed`; a reviewer can reject it. That is why
public grounding is a second opinion, not an authority.

## Second pass

Running `discover` again rebuilds the candidates and clears profile-derived rows.
The lexicon tables persist. The second run is therefore:

```text
discover   -> 530 candidates again
profile    -> 52 keys, 41 value sets again
lexicon    -> 12 public / 12 private / 15 ghost
```

The interesting result is not that the counts repeat. It is that the register
can be rebuilt while the **dictionary grounding and the conflict history**
survive. The graph is a projection; the claims and their links are the record.

## Exports

```text
skos.ttl                13.7 KB
rdfs.ttl                46.4 KB
ontology-candidate.ttl  50.5 KB
ontology-accepted.ttl    0.6 KB
ontology-candidate.rdf  90.9 KB
ontology-accepted.rdf    1.8 KB
graph.nt               134.5 KB
shapes.ttl              10.3 KB
graph.cypher             5.3 KB
ontology.db             94.2 KB
jsonld.json             10.7 KB
review.csv              41.0 KB
review.xlsx             19.4 KB
loss-report.md           2.3 KB
```

SHACL validation: **conforms: yes**.

The loss report states what the projections drop: SKOS hierarchy, OWL
constraints, instance data, and the unresolved inventory-sense question.

## What worked

1. **DDL is still the highest-yield lane.** Thirty tables produced the full class
   and property backbone with keys, FKs, checks, and value sets.
2. **Domain path membership matters.** The first run had domains with zero
   tables. Using the source path fixed it without inventing a new taxonomy.
3. **Prose produces the disagreements.** The active-customer conflict comes from
   documents and email, not DDL.
4. **Data profiling adds keys and values.** The schema says what may exist; the
   rows show what is unique and repeated.
5. **Public/private dictionary grounding is useful when it abstains.** Twelve
   public links, twelve private entries, fifteen ghosts is a more honest result
   than mapping all 39 terms to something.

## What failed or stayed open

1. **Java and C# are not parsed.** They become explicit gaps, not invented code
   models.
2. **Jira tickets are a catalog gap.** The ticket content is visible to a human,
   not extracted into claims.
3. **The glossary is not auto-imported.** It requires `lb glossary`, by design.
4. **Multiple definitions under one heading** produce false conflicts. The
   corpus uses one term per heading; the parser should eventually read bold term
   labels and glossary tables.
5. **Public dictionary senses can be wrong.** `Inventory` is the proof. The link
   is a proposal, and the tool should keep it that way.
6. **Business-unit scoping is not implemented.** Domains are functional; a unit
   like CAL-RET does not yet have `HR@CAL-RET`.
7. **No instance or entity resolution.** The workbench maps terms and types —
   it does propose that two *names* mean one concept (`cust_nm`/`customer_name`,
   cross-system labels, dictionary senses), as reviewed proposals. What it does
   not do is decide that two *customer rows* are one customer.

## What this case study proves

It proves that a mixed corpus can be turned into a **traceable proposal set**:

- 530 claims, each with a source and a quote;
- one conflict kept open instead of averaged;
- nine domains with membership and a declared basis;
- 52 data-derived candidate keys and 41 value sets;
- 39 dictionary-linked terms with public, private, and ghost outcomes;
- exports that validate and a loss report that says what was dropped.

It does not prove the ontology is true. It proves the ontology is inspectable,
and that the places where it is incomplete are named rather than hidden.

That is the standard the Workbench should be held to.

## Reproduce

```powershell
.\jobs\atlas_job.ps1
```

The job recreates `runs\atlas_case\` from the corpus:

- `SUMMARY.md` and `metrics.json` — result card and counts;
- `out\profile.md` — data-derived keys and value sets;
- `out\lexicon.md` — public/private/ghost term links;
- `out\similarity.md` — spelling-variant proposals;
- `out\register.yaml` — the full candidate register;
- `dist\` — every export format and the SHACL conformance report.

To browse the same register:

```powershell
.\dist\lb\lb.exe --db runs\atlas_case\studio.db serve
```

Then open `http://127.0.0.1:8765`.
