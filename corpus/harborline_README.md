# Harborline Freight — synthetic corpus

A fabricated freight-forwarding company used to exercise the Workbench on
multiple source classes at once. Everything here is invented; any resemblance
to a real carrier is accidental.

**Purpose:** a corpus that is *mostly consistent* — the same terms recur across
DDL, dbt, Confluence-style documents, email, code, tickets, and a baseline
glossary — with **three deliberate disagreements** so conflict detection has
something real to find.

## Canonical terms (the intended truths)

| Term | Canonical definition |
|---|---|
| Customer | A party with a commercial agreement with Harborline. |
| Booking | A customer request that reserves capacity before a shipment exists. |
| Shipment | A commercial movement of goods from origin to final destination under one booking. |
| Consignment | Goods tendered under a single house bill of lading. |
| Leg | One carrier movement between two points within a shipment. |
| Lane | A repeated origin-destination pair with a planned transit time. |
| Dwell time | The time between terminal gate-in and gate-out. (Operations) |
| Exception | An unplanned event requiring an operations decision. |

## Deliberate disagreements (do not "fix" these)

1. **Active customer** — Finance: an account with at least one invoice posted in
   the trailing 12 months. Sales: an account that has created a booking in the
   last 90 days. Both are real; neither wins. The thread treats them as
   scoped definitions, not a merge.
2. **Dwell time** — Operations measures gate-in to gate-out; BI measures
   arrival at berth to departure. Ticket OPS-142 says BI will change.
3. **Shipment vs consignment** — a 2025 reporting email conflates them for the
   weekly report. The documents and DDL keep them distinct.

## Folders

```text
harborline/
  schema/       DDL (9 tables, PK/FK/CHECK, inline comments)
  dbt/          dbt schema.yml (dim/fct models)
  documents/    Confluence-style ontology notes and runbook
  domains/      Finance · Sales · Operations · Support (notes + table each)
  email/        .mbox threads + two .eml messages
  tickets/      Jira-style export (JSON)
  code/         Python booking service
  glossaries/   baseline glossary CSV
  samples/      optional shipment sample
  manifest.yaml optional corpus declaration
```

## What should be extracted

- tables → classes; columns → properties; FKs → relations; CHECKs → value sets
- definitions → `definition_claim` rows with holder and date
- same term across holders → `disagreement` rows, kept open
- holders who define terms → `steward_candidate` rows
- glossary → matched / conflicting / new / missing report

## Expected run (regression baseline)

`lb ingest corpus/harborline` then `lb discover` yields **21 sources · 17 tables ·
195 candidates · 26 definitions · 3 conflicts · 9 gaps**; the baseline glossary
reconciles as **9 matched · 0 conflicting · 1 new · 6 missing**. These numbers
are asserted by `tests/test_corpus_harborline.py`.
