# CRM domain

Domain: CRM

The CRM system owns customer accounts, contacts, leads, and opportunities. It
uses `cust_id` and `cust_nm`; the ERP uses `customer_id` and `customer_name`.

## Rules CRM enforces

- A lead must be qualified before it can become an opportunity.
- An opportunity may only be marked won when it has at least one contact.
- Customer places Order; Contact isContactFor Customer; Opportunity
  belongsTo Customer.
