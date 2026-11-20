# Materials operations guide

The Materials segment produces and sells aggregates, asphalt concrete, liquid
asphalt, recycled material, and specialty sand. Plants serve internal projects
and external customers from the same inventory.

## Facility

- **Definition:** A quarry, asphalt plant, sand-and-gravel pit, depot, or recycling yard that produces or stores material.
  Holder: Materials Operations · 2025-03-18

## Product line

- **Definition:** A family of saleable material with a common specification and unit of measure.
  Holder: Materials Commercial · 2025-03-18

## Aggregate deposit

- **Definition:** A permitted reserve of aggregate at a site, with remaining tonnage and an expiry date.
  Holder: Materials Engineering · 2025-03-22

## Quality test

- **Definition:** A measured result against a specification limit for a production batch.
  Holder: Materials Quality · 2025-03-18

## Internal transfer

- **Definition:** A sale from a materials facility to a construction project in the same enterprise.
  Holder: Materials Commercial · 2025-03-25

## Production

A mix design is approved for a facility. A production batch consumes that design
and produces a quantity of product. A batch without a mix design is a batch with
no approved recipe; it is held, not sold.

Quality tests attach to batches, not to products in general. A passing test on
one batch does not license the next batch.

## Inventory and sales

Inventory is tracked by facility and product. Average cost is recalculated when
production or purchases change the pool.

An internal transfer is a sale for the materials unit and a cost for the project.
It is not external revenue; consolidated reporting eliminates it.

## External sales

Sales orders carry a customer, a delivery facility, and one or more product
lines. A sales order line may point at an internal project; that pointer is a
convention, not a foreign key across schemas.

## Month-end

1. Reconcile production tons to scale tickets.
2. Count inventory at active facilities.
3. Review failed quality tests and disposition held batches.
4. Eliminate internal transfers for consolidated reporting.
5. Publish external tons and average selling price by product line.
