# Harborline ontology notes

Owner: Data Architecture · Last updated: 2025-09-12 · Space: DATA / ontology

This page is the working definition of record for the commercial and
operational terms used in reporting. Where teams disagree, both definitions
stay on the page with a holder and a date.

## Customer

- **Definition:** A party with a commercial agreement with Harborline.  
  Holder: Data Architecture · 2025-09-12

A prospect becomes a customer when the contract is signed. Billing status is
not part of the definition.

## Booking

- **Definition:** A customer request that reserves capacity before a shipment exists.  
  Holder: Data Architecture · 2025-09-12

A booking may be cancelled before any shipment is created. Booking status and
shipment status are separate lifecycles and must not be joined as if they were
one.

## Shipment

- **Definition:** A commercial movement of goods from origin to final destination under one booking.  
  Holder: Data Architecture · 2025-09-12

One booking can produce more than one shipment when the customer splits a
consignment across departure dates.

## Consignment

- **Definition:** Goods tendered under a single house bill of lading.  
  Holder: Data Architecture · 2025-09-12

One shipment can carry several consignments from different shippers. Do not
use "shipment" and "consignment" interchangeably in reports.

## Leg

- **Definition:** One carrier movement between two points within a shipment.  
  Holder: Data Architecture · 2025-09-12

A shipment has one or more legs; a leg has exactly one carrier.

## Lane

- **Definition:** A repeated origin-destination pair with a planned transit time.  
  Holder: Network Planning · 2025-08-20

## Exception

- **Definition:** An unplanned event requiring an operations decision.  
  Holder: Operations · 2025-09-02

## Dwell time

- **Operations definition:** The time between terminal gate-in and gate-out.  
  Holder: T. Nguyen · Operations · 2025-04-01
- **BI definition:** The time between arrival at berth and departure.  
  Holder: J. Ruiz · Business Intelligence · 2025-04-02

OPS-142 tracks the reconciliation. Until it closes, dashboards say which
definition they use.

## Active customer

- **Finance definition:** An account with at least one invoice posted in the trailing 12 months.  
  Holder: D. Okafor · Finance Data Steward · 2024-03-04
- **Sales definition:** An account that has created a booking in the last 90 days.  
  Holder: M. Chen · Sales Operations · 2024-03-06

These are different populations, not two estimates of the same one. The
semantic layer scopes Finance's definition to revenue reporting and Sales'
definition to pipeline reporting.
