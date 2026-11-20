# Multi-unit corpus: Vantora Infrastructure Group

A corpus richer than Atlas: six sister business units, each with its own IT
department and a local operations department, its own schema, and local
vocabulary. The corpus is built; the generator is
`corpus/vantora/tools/generate_vantora.py`.

## Group shape

| Unit | What it does | Built departments |
|---|---|---|
| **Boreworks** | Tunnels and shafts | IT, Operations |
| **RailWorks** | Rail construction and maintenance | IT, Maintenance |
| **HighwayWorks** | Highways and roadways | IT, Estimating |
| **InterchangeWorks** | Intersections and signals | IT, Design |
| **SpanWorks** | Bridges for road and rail | IT, Inspection |
| **HaulWorks** | Materials logistics, trucking, shipping | IT, Dispatch |

The ontology sketches below list other departments that a real unit would have;
the corpus builds two per unit so the scope behavior is testable without
generating a hundred files.

## Scope layout

```text
corpus/vantora/
  corpus.yaml
  systems/
    boreworks/
      scope.yaml
      departments/
        it/
          scope.yaml + schema.sql + documents + email + tickets
        operations/
          scope.yaml + schema.sql + documents + email + tickets
    railworks/
      scope.yaml
      departments/
        it/
        maintenance/
    ...
```

Each scope declares:

```yaml
kind: business_unit
name: Boreworks
system: boreworks
parent: vantora
domains: [Estimating, Operations, Safety]
owner: ...
description: ...
```

A department scope adds `kind: department` and `parent: boreworks`.

## Local ontology variants

The same real-world concept gets different names by unit and department:

| Concept | Variants |
|---|---|
| customer | `customer`, `cust_nm`, `client_name`, `business_name`, `account_name` |
| project | `project`, `job`, `contract`, `program`, `works_order` |
| cost code | `cost_code`, `cc_cd`, `budget_code`, `phase_code` |
| material | `aggregate`, `gravel`, `stone`, `product` |
| equipment | `equipment`, `asset`, `fleet`, `rig`, `plant` |
| supplier | `vendor`, `supplier`, `subcontractor`, `hauler` |
| employee | `employee`, `emp_nm`, `worker`, `crew_member` |

These are **aliases and cross-scope links**, not automatic merges.

## Unit-level ontology sketches

**Boreworks**

- Tunnel, TBM, Ring, Segment, Chainage, Drive, Shaft, Ground Condition, Alignment
- Estimating: bore diameter, ground class, production rate
- Operations: drive, shift, ring build, TBM utilization
- Safety: confined space, gas reading, emergency egress

**RailWorks**

- Track, Segment, Tie, Ballast, Switch, Crossing, Signal, Right-of-Way
- Maintenance: possession, work window, defect, tamping
- Operations: train movement, speed restriction
- Procurement: rail, ties, ballast, turnout

**HighwayWorks**

- Highway, Lane, Milepost, Pavement, Shoulder, Drainage, Guardrail
- Estimating: quantity, unit price, bid item
- Field: crew, paving, compaction, daily report
- Finance: pay item, progress billing, retainage

**InterchangeWorks**

- Intersection, Signal, Phase, Approach, Turn Lane, Pedestrian Crossing
- Design: geometry, sight distance, signal timing
- Construction: phasing, traffic control, detour
- Traffic: volume, turning movement, level of service

**SpanWorks**

- Bridge, Span, Pier, Abutment, Deck, Girder, Bearing, Expansion Joint
- Structures: load rating, inspection, scour
- Rail: bridge tie, walkway, clearance
- Inspection: element condition, National Bridge Inventory rating

**HaulWorks**

- Load, Truck, Driver, Dispatch, Route, Scale Ticket, BOL, Yard
- Dispatch: load, assignment, ETA
- Fleet: truck, trailer, maintenance
- Billing: freight charge, fuel surcharge, detention

## What companies actually need beyond mapping

1. **Cross-department links inside one unit.** Finance “customer” vs Estimating
   “client” vs Operations “account.”
2. **Cross-unit links.** The same customer, project, supplier, or material.
3. **Shared reference data.** Cost codes, chart of accounts, units, material
   classes, equipment classes.
4. **Identity and crosswalks.** Deterministic keys first, aliases second,
   entity resolution later.
5. **Intercompany transactions.** A HaulWorks load for a HighwayWorks project is
   internal revenue for one unit and cost for another.
6. **Scope and authority.** Each unit/department owns its definitions; enterprise
   standards are adopted, not assumed.
7. **Access control.** A department should not see every unit’s data.
8. **Lineage.** Source → candidate → accepted term → export → graph.
9. **Versioning and change.** A term change should have a date, owner, and
   affected reports.
10. **AI context.** The graph needs resolved entities, not only type labels.

## Required scope behavior

- `Boreworks/IT` and `Boreworks/Operations` are separate scopes.
- `Boreworks/IT:Customer` and `RailWorks/Maintenance:Customer` are separate
  candidates.
- `closeMatch` proposals are recorded; nothing is merged.
- A term can belong to a department and a functional domain.
- A shared group term can be referenced by both units without becoming local.

## Built and measured

The generator wrote six units and twelve department scopes. A test run on
2026-11-10 produced:

```text
files      69
tables     24
classes    24
conflicts  21
links      81
```

Every department's `Customer` is a separate candidate; the Systems page proposes
links rather than merging. `IT` defines Customer as “a tenant record in the
integration platform”; the local department defines it as a buyer/owner. That
conflict is intentional and appears inside each unit, not only between units.

Run:

```powershell
lb ingest corpus/vantora
lb discover --out out/vantora
lb systems --out out/vantora
```

The generator is `corpus/vantora/tools/generate_vantora.py`; the corpus README
is `corpus/vantora/README.md`.

Each department gets two or three tables, one document, one email thread, and
one ticket. That is enough to exercise namespace separation, department links,
sister-unit links, and the review queue.
