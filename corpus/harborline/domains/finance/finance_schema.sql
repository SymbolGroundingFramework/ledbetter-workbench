-- Finance domain tables, exported separately from the core schema.
CREATE TABLE finance_invoice (
    invoice_id   INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL,
    amount       DECIMAL(12,2) NOT NULL,
    posted_at    TIMESTAMP NOT NULL
);
