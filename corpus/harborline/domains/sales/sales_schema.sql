-- Sales domain tables.
CREATE TABLE sales_lead (
    lead_id      INTEGER PRIMARY KEY,
    company_name VARCHAR(200) NOT NULL,
    lead_status  VARCHAR(20) NOT NULL CHECK (lead_status IN ('new', 'qualified', 'converted', 'lost'))
);
