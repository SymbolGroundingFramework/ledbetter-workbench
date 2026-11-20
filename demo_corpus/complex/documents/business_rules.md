# Business rules

These rules govern how the Atlas group runs. They are stated by the data
governance team and are intended to hold across every business unit unless a
unit documents an exception.

## Customers and orders

- A customer may place many orders, but every order is placed by exactly one
  customer.
- An order must contain at least one order line before it can be confirmed.
- An order may only move to the status `shipped` once its invoice has been
  settled by a verified payment, unless the customer holds an active credit
  account.
- A customer whose confirmed orders total more than 10000 in the past twelve
  months is classified as a key account.

## People

- Every employee reports to exactly one manager. A manager may not report to
  themselves, directly or indirectly.
- An employee must have a work email address before they can be assigned to a
  support rotation.
- A contractor is never classified as an employee, even when they appear in the
  same payroll run.

## Finance

- An invoice must be settled by at least one payment before it can be closed.
- A credit note may not exceed the value of the invoice it corrects.
- The end date of any employment contract, if present, must be later than its
  start date.

## Relationships the business uses

- Customer places Order.
- Order contains Order Line.
- Employee reportsTo Manager.
- Invoice isSettledBy Payment.
- Shipment isRoutedThrough Warehouse.
