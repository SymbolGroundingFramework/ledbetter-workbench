-- ERP order-to-cash: orders, lines, sales invoices.
CREATE SCHEMA IF NOT EXISTS erp;

-- sales_order: A customer order accepted by the ERP.
CREATE TABLE erp.sales_order (
    order_id         INTEGER PRIMARY KEY,
    customer_id      INTEGER NOT NULL,
    order_dt         DATE NOT NULL,
    status_cd        VARCHAR(20) NOT NULL CHECK (status_cd IN ('open', 'allocated', 'shipped', 'invoiced', 'cancelled')),
    warehouse_id     INTEGER,
    total_amt        NUMERIC(14,2) NOT NULL,
    currency_cd      VARCHAR(3) NOT NULL DEFAULT 'USD'
);

-- order_line: One product line on a sales order.
CREATE TABLE erp.order_line (
    line_id          INTEGER PRIMARY KEY,
    order_id         INTEGER NOT NULL REFERENCES erp.sales_order(order_id),
    product_id       INTEGER NOT NULL,
    qty              NUMERIC(12,2) NOT NULL,
    unit_price       NUMERIC(12,4) NOT NULL,
    ext_amt          NUMERIC(14,2) NOT NULL,
    discount_pct     NUMERIC(5,2) NOT NULL DEFAULT 0
);

-- sales_invoice: The billing document issued for a shipped order.
CREATE TABLE erp.sales_invoice (
    invoice_id       INTEGER PRIMARY KEY,
    customer_id      INTEGER NOT NULL,
    order_id         INTEGER REFERENCES erp.sales_order(order_id),
    invoice_dt       DATE NOT NULL,
    due_dt           DATE,
    invoice_amt      NUMERIC(14,2) NOT NULL,
    tax_amt          NUMERIC(14,2) NOT NULL DEFAULT 0,
    status_cd        VARCHAR(20) CHECK (status_cd IN ('draft', 'posted', 'paid', 'void'))
);
