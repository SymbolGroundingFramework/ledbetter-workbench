# Calhoun Industrial Group â€” company overview

Calhoun Industrial Group is a fictional, multi-unit industrial company with six
operating units and eight functional systems. Every name and value in this
corpus is synthetic.

## Business units

| Code | Unit | Segment |
|---|---|---|
| CAL-IND | Atlas Industrial | Manufacturing |
| CAL-RET | Atlas Retail | Retail |
| CAL-SVC | Atlas Services | Services |
| CAL-LOG | Atlas Logistics | Logistics |
| CAL-ENE | Atlas Energy | Energy |
| CAL-DIG | Atlas Digital | Digital |

Each unit runs its own sales, finance, HR, marketing, support, and warehouse
operations, but shares a group customer and product master. The same customer
can appear as `cust_nm` in CRM, `customer_name` in ERP, `client_name` in
marketing, and `account_name` in support.

## Systems

| System | Owns |
|---|---|
| CRM | customers, contacts, leads, opportunities |
| ERP | sales orders, order lines, sales invoices |
| Product | categories, products, suppliers |
| Warehouse | warehouses, inventory |
| HR | departments, positions, employees, payroll, time off |
| Marketing | campaigns, segments, campaign members, email events, web visits |
| Support | SLA policies, tickets, interactions |
| Finance | cost centers, GL, AP invoices, AR invoices |

## Data reality

The systems grew independently. Dates are `created_dt`, `order_dt`,
`invoice_dt`, `invoicedt`, and `inv_dt`; quantities are `qty` and `qty_on_hand`;
customer names are `cust_nm`, `customer_name`, `client_name`, and
`account_name`. The ontology must reconcile these without erasing them.
