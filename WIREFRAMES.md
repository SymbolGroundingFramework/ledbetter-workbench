# LEDBETTER WORKBENCH — Studio wireframes
### v2 · 1440×900 target · the Studio half of the Workbench · eight rendered screens + CLI

> **Status: historical wireframes (2026-11-06).** The shipped interface is not these mockups; run the app and read the in-app docs at `/docs`. Current capability: [CAPABILITIES.md](CAPABILITIES.md).


Conventions: `[ ]` button · `( )` badge · `▸` selected · `│` pane edge · `…` truncation.
The customer supplies the files; there is no Collector. The Studio reads a folder or ZIP and runs Discover, Model, and Govern.
The shell is fixed: 232 px sidebar, 56 px topbar, 30 px statusbar. Content scrolls only inside panes.

**Design status:** seven GUI screens are specified in `SPEC.md` §12; this document wireframes six. The v2 PNG set in `screens/v2/` renders all seven plus **Bulk Review** (eight PNGs); the original five-screen set remains in `screens/v1/` for history.

---

## 0. The shell (every screen)

```text
┌────────────────────────┬──────────────────────────────────────────────────────────────────────┐
│ ◈ Ledbetter            │  Sources / Acme Retail            [search…………………] [Run pipeline]  DO │
│ Acme Retail · workspace│──────────────────────────────────────────────────────────────────────│
│                        │                                                                      │
│ ▸ Sources          6   │   <screen content>                                                   │
│   Candidates     214   │                                                                      │
│   Conflicts       31   │                                                                      │
│   Review queue    57   │                                                                      │
│   Alignment            │                                                                      │
│   Export               │                                                                      │
│   Reports              │                                                                      │
│                        │                                                                      │
│ ┌────────────────────┐ │                                                                      │
│ │ Profile            │ │                                                                      │
│ │ BFO/CCO subset     │ │                                                                      │
│ │ v2.0 · 2026-10-14  │ │                                                                      │
│ └────────────────────┘ │                                                                      │
│ ● local-only · no telemetry                                                                    │
├────────────────────────┴──────────────────────────────────────────────────────────────────────┤
│ 6 artifacts · 2,918 spans · 214 candidates · 31 conflicts · run 12s · local-only              │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. Sources — what came in, and did we read it

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ Sources                                                                                      │
│ 6 artifacts registered · 2,918 spans · last run 12s ago                                      │
│                                                                                              │
│ ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐                                 │
│ │ ARTIFACTS  │ │ SPANS      │ │ CANDIDATES │ │ CONFLICTS  │                                 │
│ │ 6          │ │ 2,918      │ │ 214        │ │ 31         │                                 │
│ │ 3 classes  │ │ 1 failed   │ │ 57 to review│ │ 4 blocking │                                 │
│ └────────────┘ └────────────┘ └────────────┘ └────────────┘                                 │
│                                                                                              │
│ ┌──────────────────────────────────────────────────────────────┐ ┌─────────────────────────┐ │
│ │  Drop DDL, dbt YAML, .docx, .mbox, .vtt …                    │ │ COVERAGE                │ │
│ │  [Browse files]   or paste a connection string               │ │ Classes    42/56  ███░  │ │
│ └──────────────────────────────────────────────────────────────┘ │ Properties 117/140 ████ │ │
│                                                                  │ Relations   63/80  ███░ │ │
│ ┌──────────────────────────────────────────────────────────────┐ │ Constraints 29/40  ██░░ │ │
│ │ REGISTERED ARTIFACTS                     hashed at ingest    │ │                         │ │
│ │ Name                         Kind      Hash      Spans  Cand │ │ UNRESOLVED        14    │ │
│ │ crm_schema.sql               DDL       8f3a2c1d  1,204   38  │ │  no sense  6            │ │
│ │ warehouse_information_schema Catalog   2b91e0aa    612   27  │ │  no parent 5            │ │
│ │ dbt_project.yml              dbt       77c4d1e9    188   19  │ │  bad role  3            │ │
│ │ data_platform_strategy.docx  Document  9a02f6b3    431   22  │ │                         │ │
│ │ emails_2021_2025.mbox        Email     c1d8e4f2    402   61  │ │ PROFILE                 │ │
│ │ legacy_etl.sql               ETL       5e7b9a10     81   47  │ │ BFO/CCO subset v2.0     │ │
│ └──────────────────────────────────────────────────────────────┘ └─────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Conflict Explorer — the definition civil war, made visible

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ Conflict Explorer                                                                            │
│ active customer       (DISPUTED)    3 definitions · 4 source classes · 2 dashboards affected │
│ The Studio will not merge them. A chosen definition becomes a claim with a holder and a date.│
│                                                                                              │
│ ┌──────────────────────────────────────────────────────────┐ ┌────────────────────────────┐ │
│ │ DDL COMMENT            crm_schema.sql:212    2023-04-18  │ │ SENSE MATCH                │ │
│ │ D. Okafor · Finance Data Steward                         │ │ "active customer"          │ │
│ │ "A customer with at least one order in the trailing      │ │ (AMBER) no canonical sense │ │
│ │  12 months."                                             │ │ [Tether to Synapedia…]     │ │
│ ├──────────────────────────────────────────────────────────┤ ├────────────────────────────┤ │
│ │ WHITE PAPER            strategy.docx:88      2024-11-02  │ │ CANDIDATES                 │ │
│ │ Platform Architecture                                    │ │ Customer    class   CORROB │ │
│ │ "Any account with a signed contract, regardless of       │ │ Account     class   ACCEPT │ │
│ │  order activity."                                        │ │ Prospect    class   CANDID │ │
│ ├──────────────────────────────────────────────────────────┤ │ active_customer prop DISPUT│ │
│ │ EMAIL                  thread 4471           2025-06-11  │ ├────────────────────────────┤ │
│ │ M. Chen · RevOps                                         │ │ IMPACT                     │ │
│ │ "Anyone who has logged in within 90 days; finance uses   │ │ 2 dashboards               │ │
│ │  a different rule."                                      │ │ 1 metric                   │ │
│ └──────────────────────────────────────────────────────────┘ │ 1 contract                 │ │
│                                                              └────────────────────────────┘ │
│ 2023 ──────●───────────────●──────────────●──────────────▶ 2025                             │
│              DDL           white paper    email                                              │
│                                                                                              │
│ [ Keep both (record disagreement) ]   [ Adjudicate… ]   [ Defer ]                           │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

> **Sync 2026-11-06:** the header carries a diagnosis label (*same concept, three scopes - not three domains*); every definition card carries a **scope chip** (D11); and **Adjudicate…** expands to the six-ruling menu the Studio renders:
>
> ```text
> ADJUDICATE - SIX RULINGS, NEVER A MERGE
>  1  A governs          the chosen claim becomes the ruling - actor, date, scope recorded
>  2  B governs          same record, other side
>  3  Split              different senses -> separate types, related to a core
>  4  Supersede          later ruling wins; the loser keeps valid-until
>  5  Scope-partition    both valid - each definition gets its domains (D11)
>  6  Defer / escalate   dossier to the decider of record
> ```

## 3. Review Queue — candidate ⇄ evidence ⇄ counter-definition

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ Review Queue                            57 open · filter: kind=class · sort: standing       │
│                                                                                              │
│ ┌─────────────────────┐ ┌──────────────────────────────────────────────────────────────────┐ │
│ │ Customer      CORROB│ │ Customer                                      class · CORROBORATED│ │
│ │ Prospect      CANDID│ │ A party that has entered into at least one order or contract.    │ │
│ │ Account       ACCEPT│ │                                                                  │ │
│ │ active_customer DISP│ │ EVIDENCE   12 spans · 4 source classes                           │ │
│ │ WorkOrder     CANDID│ │ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌───────────┐│ │
│ │ customer_tier CORROB│ │ │ crm.sql:212  │ │ strategy:88  │ │ email:4471   │ │ dbt:12    ││ │
│ │                     │ │ │ DDL comment  │ │ white paper  │ │ decision     │ │ model     ││ │
│ │ ── filters ──       │ │ └──────────────┘ └──────────────┘ └──────────────┘ └───────────┘│ │
│ │ [ ] candidate       │ │                                                                  │ │
│ │ [x] corroborated    │ │ STANDING   ● candidate ──● corroborated ──○ accepted              │ │
│ │ [ ] accepted        │ │            schema+email+doc agree        needs named ratifier   │ │
│ │ [ ] disputed        │ │                                                                  │ │
│ │                     │ │ RELATIONS (validated against the closed fifteen roles)            │ │
│ │                     │ │  Customer  AGENT        Order        ✓ legal                     │ │
│ │                     │ │  Customer  PATIENT      Campaign     ✓ legal                     │ │
│ │                     │ │  Customer  BENEFICIARY  Discount     ✓ legal                     │ │
│ │                     │ │  Customer  related_to   Order        ✗ invalid role → gap item   │ │
│ │                     │ │                                                                  │ │
│ │                     │ │ [ Accept ]  [ Reject ]  [ Edit ]  [ Defer ]                     │ │
│ └─────────────────────┘ └──────────────────────────────────────────────────────────────────┘ │
│                                                              ┌────────────────────────────┐ │
│                                                              │ WHY CORROBORATED?          │ │
│                                                              │ schema · document · email  │ │
│                                                              │ · ETL = 4 source classes   │ │
│                                                              │ Steward: D. Okafor         │ │
│                                                              │ answered 7 definition Qs   │ │
│                                                              │ Synapedia: en.customer…    │ │
│                                                              └────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

> **Sync 2026-11-06:** the review detail carries a **bulk-review bar** - *filter to accept-by-rule (57 open -> 12 in one action); each accept writes actor + rationale; undo is a compensating event* (gap register #1). A dedicated **Bulk Review** screen (`07_bulk_review.png`) carries the full triage flow.

## 4. Alignment — the profile is a projection target, not a home

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ Alignment                          Profile: BFO/CCO subset v2.0 · OWL-RL · 2026-10-14       │
│                                                                                              │
│ ┌──────────────────────────────────────────────────────────┐ ┌────────────────────────────┐ │
│ │ CANDIDATE            TARGET                        MATCH │ │ CONTRACT                   │ │
│ │ Customer             cco:Customer                 close │ │ preserves  class membership│ │
│ │ Account              cco:Account                  exact │ │ loses      standing, time  │ │
│ │ Prospect             —                            —     │ │ restorable via ledger      │ │
│ │ active_customer      cco:ActiveCustomer           cand. │ │ unresolved 14              │ │
│ │ WorkOrder            cco:WorkOrder                close │ │                            │ │
│ │ customer_tier        —                            —     │ │ [ Export Alignment Pack ]  │ │
│ └──────────────────────────────────────────────────────────┘ └────────────────────────────┘ │
│                                                                                              │
│  Match strength: exact · close · broader · narrower · related · candidate · rejected         │
│  A candidate mapping is not an asserted mapping. Assertion requires a reviewer and evidence. │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Export & Conformance — what leaves, and what it costs

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ Export & Conformance                         Projection run #38 · 2026-11-05 18:42 · local  │
│                                                                                              │
│ ┌──────────────────────────────────┐ ┌────────────────────────────────────────────────────┐ │
│ │ FORMATS                          │ │ COVERAGE                                           │ │
│ │ [x] SKOS Turtle                  │ │ Classes    42/56   75%  ███████░░░                │ │
│ │ [x] OWL Turtle (accepted)        │ │ Properties 117/140 84%  ████████░░                │ │
│ │ [x] SHACL shapes                 │ │ Relations   63/80  79%  ████████░░                │ │
│ │ [x] JSON-LD                      │ │ Constraints 29/40  73%  ███████░░░                │ │
│ │ [x] Cypher DDL + seed            │ ├────────────────────────────────────────────────────┤ │
│ │ [x] SQLite ontology.db           │ │ SHACL   2 violations                               │ │
│ │ [ ] JSON Schema                   │ │  Customer: missing identifier                      │ │
│ │ [ ] Mermaid ER                    │ │  Order.currency: not in ISO-4217 list              │ │
│ │ [x] Alignment Pack YAML           │ ├────────────────────────────────────────────────────┤ │
│ │ [x] Query pack (SPARQL + Cypher)  │ │ GAP REPORT  14 unresolved                          │ │
│ │                                   │ │  prospect: no canonical sense                      │ │
│ │ Profile: BFO/CCO subset v2.0      │ │  active_customer: blocking conflict                │ │
│ │ [ Change ]                        │ │  customer_tier: enum values undocumented            │ │
│ └──────────────────────────────────┘ ├────────────────────────────────────────────────────┤ │
│                                      │ DECLARED LOSS                                      │ │
│                                      │ SKOS drops standing, time, provenance (214 claims) │ │
│                                      │ OWL drops instance standing                        │ │
│                                      │ Cypher drops role grammar unless reified           │ │
│                                      └────────────────────────────────────────────────────┘ │
│                                                                                              │
│ DUAL QUERY                                                                                   │
│ ┌───────────────────────────────────────────┐ ┌────────────────────────────────────────────┐ │
│ │ -- SQL over the UMS ledger                │ │ -- SPARQL over the aligned graph           │ │
│ │ SELECT term, definition, holder, standing │ │ SELECT ?class ?parent WHERE {              │ │
│ │ FROM definition_claim                     │ │   ?class rdfs:subClassOf ?parent .         │ │
│ │ WHERE term = 'active customer'            │ │   FILTER(?parent = cco:Customer)           │ │
│ │   AND standing IN ('asserted','decided'); │ │ }                                          │ │
│ │ -- 2 rows in force, 1 superseded          │ │ -- 3 classes, 1 unresolved                 │ │
│ └───────────────────────────────────────────┘ └────────────────────────────────────────────┘ │
│                                                                                              │
│ [ Export ]   [ Validate ]   [ Write GapReport ]                                              │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

> **Sync 2026-11-06:** FORMATS gains **`[x] XLSX review pack`** (business review, CSV twin) - matching DECISIONS D2 and the white paper export table; JSON Schema stays unchecked.

## 6. Executive Brief — every sentence cited

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│  THE STATE OF YOUR ONTOLOGY — ACME RETAIL                                                    │
│  Generated from 6 artifacts · 2,918 spans · 214 candidates · every sentence cited            │
│  Standing: specified. No number in this brief is measured until the export is run.            │
│                                                                                              │
│  WHAT WE FOUND                                                                               │
│  Acme Retail's systems encode three different customers. The CRM schema defines an active    │
│  customer by order recency [crm_schema.sql:212]. The platform strategy defines it by         │
│  contract [strategy.docx:88]. RevOps defines it by login [email:4471]. All three are in       │
│  force; none was withdrawn.                                                                  │
│                                                                                              │
│  THREE DEFINITIONS OF ACTIVE CUSTOMER                                                        │
│  ┌────────────────────┬──────────────────────────────┬──────────────────┬────────────────┐  │
│  │ Definition         │ Holder                       │ Date             │ Status         │  │
│  ├────────────────────┼──────────────────────────────┼──────────────────┼────────────────┤  │
│  │ order in 12 months │ D. Okafor, Finance           │ 2023-04-18       │ disputed       │  │
│  │ signed contract    │ Platform Architecture        │ 2024-11-02       │ disputed       │  │
│  │ login in 90 days   │ M. Chen, RevOps              │ 2025-06-11       │ reported       │  │
│  └────────────────────┴──────────────────────────────┴──────────────────┴────────────────┘  │
│                                                                                              │
│  WHAT WE COULD NOT DETERMINE                                                                 │
│  14 candidates have no canonical sense, no parent, or no evidence. They are listed in the    │
│  GapReport. They are not guessed.                                                            │
│                                                                                              │
│  WHAT THIS COSTS YOU                                                                         │
│  Two dashboards and one contract depend on a definition that has no single owner.            │
│                                                                                              │
│  RECOMMENDED DECISIONS                                                                       │
│  1. Adjudicate active customer; record the decision as a claim with a holder and a date.     │
│  2. Assign a steward for Customer; the evidence suggests D. Okafor.                          │
│  3. Resolve or accept the prospect gap; it blocks 3 downstream mappings.                     │
│                                                                                              │
│  [ Open GapReport ]   [ Open Alignment Pack ]   [ Export PDF ]                               │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. CLI session — the same pipeline, scriptable

```text
$ lb init --workspace ./acme --profile bfo-cco-subset@2.0
workspace  ./acme
profile    BFO/CCO subset v2.0 (OWL-RL, 2026-10-14)
store      ./acme/ledbetter.db  (UMS ledger, ls_ tables)

$ lb ingest ./schemas ./docs ./mail --kind auto
registered 6 artifacts · 2,918 spans · 3 failed reads (listed)
  crm_schema.sql                  DDL       8f3a2c1d  1,204 spans
  warehouse_information_schema.json Catalog  2b91e0aa    612 spans
  dbt_project.yml                 dbt       77c4d1e9    188 spans
  data_platform_strategy.docx     Document  9a02f6b3    431 spans
  emails_2021_2025.mbox           Email     c1d8e4f2    402 spans
  legacy_etl.sql                  ETL       5e7b9a10     81 spans

$ lb extract --all
classes 42 · properties 117 · relations 63 · constraints 29
definitions 88 · decisions 31 · questions 22 · stewards 4
conflicts 31 (4 blocking) · unresolved 14

$ lb conflicts list --open
term               severity   holders                     dates
active customer    blocking   Okafor / Platform / Chen    2023 / 2024 / 2025
customer tier      material   RevOps / Finance            2022 / 2024
prospect           material   Sales / Platform             2021 / 2023

$ lb review --queue out/review.yaml --actor d.okafor
3 accepted · 1 rejected · 1 deferred · 1 kept-both

$ lb export --formats skos,owl,shacl,cypher,sqlite --out dist/
wrote  dist/skos.ttl  dist/ontology-accepted.ttl  dist/shapes.ttl
wrote  dist/graph.cypher  dist/ontology.db
loss   SKOS drops standing/time/provenance (214 claims)
gate   PASS (loss report non-empty)

$ lb ci --fail-on unresolved,unowned,drift
FAIL  unresolved 14 > threshold 0
FAIL  drift: customer.status renamed to customer.state (run 38 → 39)
exit 2
```
