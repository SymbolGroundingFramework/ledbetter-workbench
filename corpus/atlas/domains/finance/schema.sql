-- Finance: cost centers, general ledger, AP and AR invoices.
CREATE SCHEMA IF NOT EXISTS finance;

-- cost_center: A financial responsibility center.
CREATE TABLE finance.cost_center (
    cost_center_id   INTEGER PRIMARY KEY,
    cost_center_cd   VARCHAR(20) NOT NULL UNIQUE,
    cost_center_nm   VARCHAR(120) NOT NULL,
    business_unit_id INTEGER,
    manager_id       INTEGER
);

-- gl_entry: One posted general-ledger line.
CREATE TABLE finance.gl_entry (
    gl_id            INTEGER PRIMARY KEY,
    cost_center_id   INTEGER REFERENCES finance.cost_center(cost_center_id),
    account_cd       VARCHAR(20) NOT NULL,
    posting_dt       DATE NOT NULL,
    amount           NUMERIC(14,2) NOT NULL,
    debit_credit     VARCHAR(6) NOT NULL CHECK (debit_credit IN ('debit', 'credit')),
    source_doc       VARCHAR(60)
);

-- ap_invoice: A supplier invoice awaiting payment.
CREATE TABLE finance.ap_invoice (
    ap_invoice_id    INTEGER PRIMARY KEY,
    supplier_id      INTEGER,
    invoice_no       VARCHAR(40) NOT NULL,
    invoicedt        DATE NOT NULL,
    due_dt           DATE,
    amount           NUMERIC(14,2) NOT NULL,
    status_cd        VARCHAR(20) CHECK (status_cd IN ('received', 'approved', 'paid', 'disputed'))
);

-- ar_invoice: A customer invoice in the receivables ledger.
CREATE TABLE finance.ar_invoice (
    ar_invoice_id    INTEGER PRIMARY KEY,
    customer_id      INTEGER,
    invoice_no       VARCHAR(40) NOT NULL,
    inv_dt           DATE NOT NULL,
    due_dt           DATE,
    amount           NUMERIC(14,2) NOT NULL,
    paid             BOOLEAN NOT NULL DEFAULT FALSE
);
