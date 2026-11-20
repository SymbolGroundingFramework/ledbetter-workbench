# Ridgeline Civil Group — synthetic document and schema corpus

A fabricated, vertically integrated U.S. infrastructure contractor and
construction-materials producer. Every company, unit, name, number, and
definition is synthetic.

**Purpose:** exercise the Workbench on a realistic enterprise: two reportable
segments, nine operating units, project-centric construction costing, materials
production and inventory, specialty tunneling and water services, federal
contracting, joint ventures, legacy naming drift, and a document library with
deliberate disagreements.

## Company shape

- **Construction** — highways, bridges, rail, water/wastewater, federal,
  tunneling, and utility-scale solar.
- **Materials** — aggregates, asphalt concrete, liquid asphalt, recycled
  material, and specialty sand, sold internally and externally.

## What this corpus contains

### Schemas — 54 tables

| File | Contents |
|---|---|
| `schema/core.sql` | business units, employees, customers, vendors, equipment |
| `schema/construction.sql` | projects, contracts, change orders, cost codes and transactions, progress billing, subcontracts, schedule, status history, RFIs, submittals, risks, lessons, daily reports, equipment utilization |
| `schema/materials.sql` | facilities, products, mix designs, inventory, production batches, quality tests, sales orders and lines, aggregate deposits |
| `schema/specialty.sql` | wells, well tests, tunnel segments, TBM runs, solar arrays |
| `schema/federal.sql` | federal contracts, FAR clauses, bonding |
| `schema/legacy_variants.sql` | acquisition-era tables with `custid`, `cust_nm`, `customer`, `customer_name`, `invoicedt`, `inv_dt`, `job_no`, `contract_amt`, `cc_cd`, `qty`, `ext_amt` |

### Documents

| File | Contents |
|---|---|
| `documents/company_overview.md` | segments, operating model, systems landscape, data reality |
| `documents/business_units.md` | unit table and management commentary |
| `documents/unit_charters.md` | one charter per operating unit |
| `documents/ontology_notes.md` | definitions and deliberate disagreements |
| `documents/data_governance_policy.md` | stewards, owners, ratification, scope partitions, conflict handling |
| `documents/project_controls_handbook.md` | life cycle, cost, billing, schedule, risk, lessons, closeout |
| `documents/materials_operations_guide.md` | facilities, production, quality, inventory, internal transfers |
| `documents/federal_contracting_guide.md` | awards, FAR clauses, bonding, set-asides, Pacific work |
| `documents/field_naming_standards.md` | legacy-to-canonical mapping table and rules |
| `documents/legacy_field_glossary.md` | definitions for the legacy spellings |
| `documents/lessons_learned_2025.md` | retrospective notes on active projects, retainage, quality, flow-down |
| `RED_TEAM_REPORT.md` | observed failures, fixes, and remaining gaps from the hostile bundle |

### Other sources

- `hostile/oracle_work_orders.sql` — Oracle `VARCHAR2`/`NUMBER`, named FK, unique index.
- `hostile/sqlserver_invoices.sql` — bracketed identifiers and `GO` batches.
- `hostile/close_work_order.sql` — stored procedure with no table extraction.
- `hostile/InvoiceService.java`, `hostile/InvoiceService.cs` — code in languages the parser does not model.
- `hostile/dbt/legacy_models.yml` — dbt models and tests over legacy names.
- `edge/empty.sql`, `edge/broken.yml`, `edge/binary.bin`, `edge/bom_customer.sql`, `edge/glossary_table.md` — malformed, binary, BOM, and markdown-table inputs.

- `email/active_project_thread.mbox` — Finance vs Operations definitions.
- `email/business_unit_thread.mbox` — operating unit vs legal entity.
- `email/legacy_naming_thread.mbox` — `cust_nm`/`customer_name`, `invoicedt`/`inv_dt`.
- `glossaries/baseline_glossary.csv` — approved terms plus legacy aliases.
- `code/schedule_service.py` — schedule activity and critical-path logic.
- `tickets/RISK-1042.json` — WIP and business-unit reporting issues.
- `samples/production_sample.csv` — batch and quality rows.
- `domains/` — five unit scopes with `Domain:` declarations.

## Business units

| Code | Unit | Segment | Scope |
|---|---|---|---|
| RIDGE | Ridgeline Construction | Construction | Core transportation and water projects |
| TUNNEL | Ridgeline Tunneling | Specialty | Large-diameter bored tunnels and shafts |
| FEDERAL | Ridgeline Federal | Construction | Military and federal civil work |
| WATER | Ridgeline Water Services | Specialty | Wells, collector wells, rehabilitation |
| NORTHGATE | Northgate Asphalt | Materials | Liquid asphalt and emulsions |
| RIVERBEND | Riverbend Materials | Materials | River limestone, asphalt, barge distribution |
| DELTA | Delta Stone & Gravel | Materials | Mid-South aggregates and paving |
| PACIFIC | Ridgeline Pacific | Construction | Federal and infrastructure work on Guam |
| NORTHSOUND | North Sound Aggregates | Materials | Vancouver Island aggregates and barge operations |

## Deliberate disagreements

1. **Active project** — Finance: contract value > 0 and status not closed.
   Operations: field activity in the last 90 days. Both are real; neither wins.
2. **Retainage** — Finance treats it as contract funds withheld until acceptance;
   Billing treats it as a billing-line deduction released at punch list.
3. **Business unit vs legal entity** — Sales uses them as synonyms; Corporate
   Finance insists a business unit is an operating unit and a legal entity is a
   contracting party.
4. **Project** — Project Controls and Estimating use different boundaries for
   what counts as the project record.

## Naming imperfections

The legacy extract deliberately uses several spellings for one object:

- `custid`, `cust_nm`, `customer`, `customer_name`, `cust_key`
- `invoicedt`, `inv_dt`, `invoice_date`
- `job_no`, `project_number`; `job_nm`, `project_name`
- `contract_amt`, `contract_value`; `cc_cd`, `cost_code`
- `qty`, `quantity`; `ext_amt`, `extended_amount`; `tot_amt`, `total_amount`
- `vend_no`, `vendor_number`; `equip_no`, `asset_number`; `well_no`, `well_number`

A correct run should **propose** these matches, not merge them. The canonical
column and the legacy column remain separate candidates.

## Expected extraction

54 tables become classes with key/FK/constraint candidates; 54 definitions
become claims with holders and dates; the disagreements stay open; five unit
domains are inferred; federal, tunnel, materials, legacy, Oracle, SQL Server,
and dbt inputs survive one register.
