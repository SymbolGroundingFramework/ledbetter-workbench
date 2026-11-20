-- Materials segment: plants, products, production, inventory, external sales.
CREATE SCHEMA IF NOT EXISTS materials;

-- facility: A quarry, asphalt plant, depot, or recycling yard.
CREATE TABLE materials.facility (
    facility_id         SERIAL PRIMARY KEY,
    business_unit_id    INTEGER NOT NULL REFERENCES core.business_unit(business_unit_id),
    facility_code       VARCHAR(20) NOT NULL UNIQUE,
    name                VARCHAR(200) NOT NULL,
    facility_type       VARCHAR(30) NOT NULL CHECK (facility_type IN ('quarry', 'asphalt_plant', 'sand_gravel', 'depot', 'recycling_yard')),
    location            VARCHAR(200),
    annual_capacity_tons NUMERIC(12,2)
);

-- product: A saleable aggregate, asphalt, or recycled material.
CREATE TABLE materials.product (
    product_id          SERIAL PRIMARY KEY,
    product_code        VARCHAR(30) NOT NULL UNIQUE,
    description         VARCHAR(200) NOT NULL,
    product_line        VARCHAR(30) NOT NULL CHECK (product_line IN ('aggregate', 'asphalt_concrete', 'liquid_asphalt', 'recycled', 'specialty_sand')),
    unit_of_measure     VARCHAR(10) NOT NULL DEFAULT 'TON' CHECK (unit_of_measure IN ('TON', 'CY', 'GAL', 'LB')),
    is_active           BOOLEAN NOT NULL DEFAULT TRUE
);

-- mix_design: An approved recipe of aggregate, binder, and additives.
CREATE TABLE materials.mix_design (
    mix_design_id       SERIAL PRIMARY KEY,
    facility_id         INTEGER NOT NULL REFERENCES materials.facility(facility_id),
    mix_code            VARCHAR(30) NOT NULL,
    description         VARCHAR(200),
    asphalt_binder_pct  NUMERIC(5,2),
    design_method       VARCHAR(30),
    approved_at         DATE,
    UNIQUE (facility_id, mix_code)
);

-- inventory: Quantity and average cost on hand at a facility.
CREATE TABLE materials.inventory (
    inventory_id        SERIAL PRIMARY KEY,
    facility_id         INTEGER NOT NULL REFERENCES materials.facility(facility_id),
    product_id          INTEGER NOT NULL REFERENCES materials.product(product_id),
    quantity_on_hand    NUMERIC(14,2) NOT NULL,
    average_cost        NUMERIC(12,4),
    last_counted_at     TIMESTAMPTZ,
    UNIQUE (facility_id, product_id)
);

-- production_batch: One production run of a mix design at a plant.
CREATE TABLE materials.production_batch (
    batch_id            BIGSERIAL PRIMARY KEY,
    facility_id         INTEGER NOT NULL REFERENCES materials.facility(facility_id),
    mix_design_id       INTEGER REFERENCES materials.mix_design(mix_design_id),
    product_id          INTEGER NOT NULL REFERENCES materials.product(product_id),
    production_date     DATE NOT NULL,
    quantity_tons       NUMERIC(14,2) NOT NULL,
    batch_ticket        VARCHAR(40)
);

-- quality_test: A test result against a specification limit for a batch.
CREATE TABLE materials.quality_test (
    test_id             BIGSERIAL PRIMARY KEY,
    batch_id            BIGINT NOT NULL REFERENCES materials.production_batch(batch_id),
    test_type           VARCHAR(30) NOT NULL CHECK (test_type IN ('gradation', 'asphalt_content', 'compaction', 'strength', 'temperature')),
    result_value        NUMERIC(12,4),
    specification_limit VARCHAR(80),
    passed              BOOLEAN,
    tested_at           TIMESTAMPTZ NOT NULL
);

-- sales_order: A customer order for materials, external or internal.
CREATE TABLE materials.sales_order (
    sales_order_id      SERIAL PRIMARY KEY,
    business_unit_id    INTEGER NOT NULL REFERENCES core.business_unit(business_unit_id),
    customer_id         INTEGER REFERENCES core.customer(customer_id),
    order_number        VARCHAR(30) NOT NULL UNIQUE,
    order_date          DATE NOT NULL,
    delivery_facility_id INTEGER REFERENCES materials.facility(facility_id),
    status              VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'fulfilled', 'invoiced', 'cancelled')),
    is_internal_transfer BOOLEAN NOT NULL DEFAULT FALSE
);

-- sales_order_line: One product line on a materials sales order.
CREATE TABLE materials.sales_order_line (
    line_id             BIGSERIAL PRIMARY KEY,
    sales_order_id      INTEGER NOT NULL REFERENCES materials.sales_order(sales_order_id),
    product_id          INTEGER NOT NULL REFERENCES materials.product(product_id),
    quantity            NUMERIC(14,2) NOT NULL,
    unit_price          NUMERIC(12,4) NOT NULL,
    project_id          INTEGER -- internal transfer destination; cross-schema by convention
);

-- aggregate_deposit: A permitted reserve of aggregate at a site.
CREATE TABLE materials.aggregate_deposit (
    deposit_id          SERIAL PRIMARY KEY,
    facility_id         INTEGER NOT NULL REFERENCES materials.facility(facility_id),
    material_type       VARCHAR(40) NOT NULL,
    permitted_tons      NUMERIC(14,2),
    remaining_tons      NUMERIC(14,2),
    permit_expires      DATE
);
