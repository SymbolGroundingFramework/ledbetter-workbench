-- Product master and supply base.
CREATE SCHEMA IF NOT EXISTS product;

-- product_category: A merchandising and reporting category.
CREATE TABLE product.product_category (
    category_id      INTEGER PRIMARY KEY,
    category_nm      VARCHAR(120) NOT NULL,
    parent_category_id INTEGER REFERENCES product.product_category(category_id),
    segment          VARCHAR(30)
);

-- product: A saleable item with a stock keeping unit.
CREATE TABLE product.product (
    product_id       INTEGER PRIMARY KEY,
    sku              VARCHAR(40) NOT NULL UNIQUE,
    prod_nm          VARCHAR(200) NOT NULL,
    category_id      INTEGER REFERENCES product.product_category(category_id),
    unit_price       NUMERIC(12,4) NOT NULL,
    uom              VARCHAR(10) NOT NULL DEFAULT 'EA',
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    launched_dt      DATE
);

-- supplier: A vendor that supplies products or components.
CREATE TABLE product.supplier (
    supplier_id      INTEGER PRIMARY KEY,
    supplier_nm      VARCHAR(200) NOT NULL,
    supplier_type    VARCHAR(30) CHECK (supplier_type IN ('manufacturer', 'distributor', 'service', 'logistics')),
    country_cd       VARCHAR(3),
    is_approved      BOOLEAN NOT NULL DEFAULT FALSE
);
