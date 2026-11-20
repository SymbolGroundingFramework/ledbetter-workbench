# Ridgeline Civil Group — company overview

Ridgeline Civil Group is a fictional, vertically integrated U.S. infrastructure
contractor and construction-materials producer. It builds public and private
transportation, water, federal, tunneling, and energy projects, and it produces
aggregates, asphalt, and recycled materials for its own jobs and external
customers.

## Reportable segments

The company reports two segments:

- **Construction** — project-based civil work: highways, bridges, rail, water
  and wastewater, federal facilities, tunneling, and utility-scale solar.
- **Materials** — aggregates, asphalt concrete, liquid asphalt, and recycled
  materials, produced at quarries, plants, depots, and recycling yards.

The segments share customers, equipment, employees, and a single ERP business
unit dimension, but they do not share a profit-and-loss statement below the
segment line.

## Operating model

- Construction units are project-centric. Revenue is recognized over time using
  costs incurred relative to total estimated costs.
- Materials units are facility-centric. Production, inventory, and external
  sales are tracked separately from internal transfers to construction.
- Specialty units (tunneling, water services, solar) share the project and
  equipment dimensions but own operational tables for their craft.
- A project can involve several operating units, especially joint ventures. The
  lead unit owns the contract; the others participate through a project share.

## Systems landscape

- **ERP and job cost:** JD Edwards-style modules for address book, job cost,
  inventory, procurement, and financials, plus custom extensions.
- **Project controls:** scheduling (Primavera-style), cost engineering, change
  management, RFIs, submittals, risk, and lessons learned.
- **Field:** daily reports, equipment utilization, and safety observations.
- **Materials:** plant production, batch tickets, quality tests, inventory, and
  scale sales.
- **Documents:** a SharePoint-style document library with policy pages, unit
  charters, and project closeout notes.

## Data reality

The company grew by acquisition. Several regional materials businesses still
run their own extracts and use their own column names. The canonical schema and
the legacy extracts coexist; a migration is planned but not complete.
