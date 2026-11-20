-- Warehouse and inventory.
CREATE SCHEMA IF NOT EXISTS warehouse;

-- warehouse: A physical stocking location.
CREATE TABLE warehouse.warehouse (
    warehouse_id     INTEGER PRIMARY KEY,
    warehouse_cd     VARCHAR(20) NOT NULL UNIQUE,
    warehouse_nm     VARCHAR(120) NOT NULL,
    city             VARCHAR(80),
    region           VARCHAR(40),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE
);

-- inventory: Quantity on hand for one product at one warehouse.
CREATE TABLE warehouse.inventory (
    inventory_id     INTEGER PRIMARY KEY,
    warehouse_id     INTEGER NOT NULL REFERENCES warehouse.warehouse(warehouse_id),
    product_id       INTEGER NOT NULL,
    qty_on_hand      NUMERIC(14,2) NOT NULL,
    reorder_point    NUMERIC(14,2),
    last_count_dt    DATE,
    UNIQUE (warehouse_id, product_id)
);
