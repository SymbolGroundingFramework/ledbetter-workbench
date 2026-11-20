# Lessons learned — 2025 closeout review

Synthetic retrospective notes from the project controls and materials teams.

## Active-project reporting

Finance and Operations still disagree on what "active" means. The WIP report
uses the Finance definition; the field dashboard uses the Operations definition.
Both are correct in their scope, and the monthly executive pack must name which
one it used.

## Retainage

Billing treats retainage as a billing-line deduction; Finance treats it as
contract funds withheld until acceptance. The two numbers differ at month-end
because one is calculated before approval and one after. Reconcile at the
project level, not the invoice level.

## Legacy extracts

The legacy billing extract still carries `cust_nm`, `customer`, and
`customer_name` on the same row. The migration mapped all three to one canonical
customer name; reports that count distinct columns overstate the customer count.

## Materials quality

A failed gradation test does not automatically reject a batch. The disposition
is a decision with a reason, and the next batch is not assumed failed. Quality
holds the batch; operations does not ship it until the disposition is recorded.

## Federal flow-down

Two subcontracts were executed without the required flow-down clause. The work
was complete before the gap was found. Add the clause check to the subcontract
template and to the closeout checklist.

## Tunneling

TBM run chainage and segment chainage are different measures. A segment can be
installed outside the current run's start and end because the run is reported
after the drive. Do not use one to validate the other without a stated rule.
