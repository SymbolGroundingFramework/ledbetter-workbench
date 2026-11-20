# Calhoun Industrial Group â€” end-to-end test corpus

A fictional, multi-unit industrial company. Every name, value, and document is
synthetic.

## Purpose

Exercise the Workbench on a realistic enterprise with **eight systems**, **eight
functional domains**, one shared business-unit dimension, ~191,000 rows, and
deliberate cross-system naming drift.

## Systems and domains

| Domain | System | Tables |
|---|---|---|
| Shared | core | business_unit |
| CRM | CRM | customer, contact, lead, opportunity |
| Marketing | marketing automation | campaign, segment, campaign_member, email_event, web_visit |
| ERP | order-to-cash | sales_order, order_line, sales_invoice |
| Product | product master | product_category, product, supplier |
| Warehouse | WMS | warehouse, inventory |
| HR | HRIS | department, position, employee, payroll_run, time_off |
| Support | service desk | sla_policy, ticket, interaction |
| Finance | GL/AP/AR | cost_center, gl_entry, ap_invoice, ar_invoice |

## Deliberate naming drift

| Concept | Physical spellings |
|---|---|
| customer identifier | `cust_id`, `customer_id`, `client_key`, `acct_id` |
| customer name | `cust_nm`, `customer_name`, `client_name`, `account_name` |
| invoice date | `invoice_dt`, `invoicedt`, `inv_dt` |
| quantity | `qty`, `qty_on_hand` |
| product name | `prod_nm` (and `product_id` as the key elsewhere) |

## Deliberate disagreements

1. **Active customer** â€” Sales: an order in the last 12 months. Support: an open
   ticket. Both are kept, with scope.
2. **Customer name** â€” four physical spellings; one concept, four systems.
3. **Invoice date** â€” ERP, AP, and AR spell it three ways; one meaning.

## Layout

```text
atlas.db                    SQLite data, ~191k rows
atlas_ddl.sql               flattened DDL
domains/<name>/schema.sql   PostgreSQL-style DDL
domains/<name>/notes.md     domain declaration
documents/                  definitions and policy
emails/                     customer naming, active customer, invoice dates
tickets/ATLAS-2025.json     Jira-style export
code/                       Python, Java, C# excerpts
glossaries/                 enterprise glossary
samples/                    exported sample rows
tools/generate_atlas.py     deterministic generator
```

## Expected extraction

30 tables become classes; keys, FKs, checks, and value sets become candidates;
documents contribute definitions and three open disagreements; code and tickets
contribute naming evidence; domains are inferred from the declared domain
folders and table membership.
