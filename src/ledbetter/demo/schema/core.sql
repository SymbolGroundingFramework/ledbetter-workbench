-- Demo schema: a tiny customer/order model.
CREATE TABLE customer (
    customer_id    INTEGER PRIMARY KEY,
    customer_name  VARCHAR(120) NOT NULL,
    status         VARCHAR(20) NOT NULL CHECK (status IN ('prospect', 'active', 'churned'))
);

CREATE TABLE sales_order (
    order_id       INTEGER PRIMARY KEY,
    customer_id    INTEGER NOT NULL REFERENCES customer(customer_id),
    order_date     DATE NOT NULL,
    amount         NUMERIC(12,2) NOT NULL
);

CREATE TABLE product (
    product_id     INTEGER PRIMARY KEY,
    sku            VARCHAR(30) NOT NULL UNIQUE,
    product_name   VARCHAR(120) NOT NULL,
    unit_price     NUMERIC(10,2) NOT NULL
);
