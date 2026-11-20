# Field naming standards

Acquired systems use their own spellings. The canonical names are used in
reporting; the legacy spellings remain in the extracts until retirement.

| Legacy | Canonical | Meaning |
|---|---|---|
| `custid` | `customer_id` | customer identifier |
| `cust_nm` | `customer_name` | customer legal name |
| `customer` | `customer_name` | customer legal name |
| `invoicedt` | `invoice_date` | invoice issue date |
| `inv_dt` | `invoice_date` | invoice issue date |
| `job_no` | `project_number` | project identifier |
| `job_nm` | `project_name` | project name |
| `contract_amt` | `contract_value` | original contract amount |
| `cc_cd` | `cost_code` | project cost code |
| `co_no` | `change_order_number` | change order identifier |
| `co_amt` | `change_order_amount` | change order value |
| `qty` | `quantity` | quantity |
| `ext_amt` | `extended_amount` | line extended amount |
| `tot_amt` | `total_amount` | invoice total |
| `vend_no` | `vendor_number` | vendor identifier |
| `equip_no` | `asset_number` | equipment identifier |
| `well_no` | `well_number` | well identifier |
| `depth_ft` | `depth_feet` | well depth |
| `well_typ` | `well_type` | well type |

## Rules

1. Do not rename a legacy column in place; map it.
2. Do not create a second canonical column with the same meaning.
3. When two legacy spellings disagree, the business definition decides, not the
   column similarity score.
4. A mapping is a claim with a source and a reviewer; it is not a find-and-replace.
5. Retire a legacy spelling only after every report and extract has moved.
