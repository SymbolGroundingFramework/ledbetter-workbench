-- Acme Retail sample corpus — deliberately small, with a reference table,
-- a junction, a status enum, and a self-referencing category hierarchy.

CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    cust_name     VARCHAR(120) NOT NULL,
    status        VARCHAR(20) NOT NULL CHECK (status IN ('active', 'inactive', 'prospect')),
    segment       VARCHAR(40),
    created_at    TIMESTAMP NOT NULL
);

CREATE TABLE category (
    category_id   INTEGER PRIMARY KEY,
    category_name VARCHAR(80) NOT NULL,
    parent_id     INTEGER REFERENCES category(category_id)
);

CREATE TABLE product (
    product_id    INTEGER PRIMARY KEY,
    product_name  VARCHAR(160) NOT NULL,
    category_id   INTEGER REFERENCES category(category_id),
    list_price    DECIMAL(12,2) NOT NULL
);

CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL REFERENCES customer(customer_id),
    order_total   DECIMAL(12,2) NOT NULL,
    status        VARCHAR(20) NOT NULL CHECK (status IN ('open', 'shipped', 'cancelled')),
    ordered_at    TIMESTAMP NOT NULL
);

CREATE TABLE order_line (
    order_id      INTEGER NOT NULL REFERENCES orders(order_id),
    line_no       INTEGER NOT NULL,
    product_id    INTEGER NOT NULL REFERENCES product(product_id),
    quantity      INTEGER NOT NULL,
    unit_price    DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE product_category (
    product_id    INTEGER NOT NULL REFERENCES product(product_id),
    category_id   INTEGER NOT NULL REFERENCES category(category_id),
    PRIMARY KEY (product_id, category_id)
);

-- A denormalized copy, for grain/lineage tests.
CREATE TABLE order_customer_snapshot (
    order_id      INTEGER PRIMARY KEY REFERENCES orders(order_id),
    cust_name     VARCHAR(120) NOT NULL,
    captured_at   TIMESTAMP NOT NULL
);
